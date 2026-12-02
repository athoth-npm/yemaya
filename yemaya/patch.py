## @file patch.py
#  @brief Analyse et application sécurisée de patchs unifiés (unified diff).
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


## @class PatchError
#  @brief Exception levée lorsqu'un patch unifié est invalide ou inapplicable.
class PatchError(RuntimeError):
    pass


## @dataclass
#  @brief Représente un bloc (hunk) d'un patch unifié.
@dataclass
class _Hunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    lines: list[str]


## @brief Normalise un chemin de fichier issu d'un en-tête de diff (a/... ou b/...).
#  @param raw_path Chemin brut extrait de --- ou +++.
#  @return Chemin relatif nettoyé ou None si /dev/null.
def _clean_diff_path(raw_path: str) -> str | None:
    token = raw_path.strip().split("\t", 1)[0].strip()
    if token in ("/dev/null", "dev/null"):
        return None
    if token.startswith("a/") or token.startswith("b/"):
        token = token[2:]
    return token


## @brief Parse un patch unifié en dictionnaire {rel_path: list[_Hunk]}.
#  @param diff_text Texte du patch unifié.
#  @return Dictionnaire des hunks par fichier.
def _parse_unified_diff(diff_text: str) -> dict[str, list[_Hunk]]:
    files: dict[str, list[_Hunk]] = {}
    current_file: str | None = None
    hunk_re = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

    lines = diff_text.splitlines()
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if line.startswith("--- "):
            _ = _clean_diff_path(line[4:])
            if idx + 1 < len(lines) and lines[idx + 1].startswith("+++ "):
                current_file = _clean_diff_path(lines[idx + 1][4:])
                if current_file and current_file not in files:
                    files[current_file] = []
                idx += 2
                continue
        match = hunk_re.match(line)
        if match and current_file is not None:
            old_start = int(match.group(1))
            old_count = int(match.group(2) or "1")
            new_start = int(match.group(3))
            new_count = int(match.group(4) or "1")
            hunk_lines: list[str] = []
            idx += 1
            while idx < len(lines):
                hline = lines[idx]
                if hline.startswith("@@ ") or hline.startswith("--- ") or hline.startswith("diff --git "):
                    break
                if hline.startswith((" ", "+", "-")):
                    hunk_lines.append(hline)
                elif hline.startswith("\\ No newline at end of file"):
                    pass
                else:
                    break
                idx += 1
            files[current_file].append(
                _Hunk(
                    old_start=old_start,
                    old_count=old_count,
                    new_start=new_start,
                    new_count=new_count,
                    lines=hunk_lines,
                )
            )
            continue
        idx += 1

    return {k: v for k, v in files.items() if v}


## @brief Retourne la liste ordonnée des chemins de fichiers touchés par un patch.
#  @param diff_text Patch unifié.
#  @return Liste des chemins relatifs modifiés.
def touches(diff_text: str) -> list[str]:
    parsed = _parse_unified_diff(diff_text)
    return list(parsed.keys())


## @brief Applique un patch unifié sur un répertoire cible de manière atomique.
#  @param target_dir Répertoire racine du projet dans le scratch.
#  @param diff_text Patch unifié à appliquer.
def apply(target_dir: Path, diff_text: str) -> None:
    parsed = _parse_unified_diff(diff_text)
    if not parsed:
        raise PatchError("empty or malformed unified diff")

    resolved_root = target_dir.resolve()
    staged: dict[Path, str] = {}

    for rel_path, hunks in parsed.items():
        target_file = (resolved_root / rel_path).resolve()
        if resolved_root not in target_file.parents and target_file != resolved_root:
            raise PatchError(f"path escapes target directory: {rel_path}")

        if target_file.is_file():
            orig_lines = target_file.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
            had_trailing_nl = orig_lines[-1].endswith("\n") if orig_lines else True
            plain_lines = [ln[:-1] if ln.endswith("\n") else ln for ln in orig_lines]
        else:
            plain_lines = []
            had_trailing_nl = True

        out_lines: list[str] = []
        cursor = 0

        for hunk in hunks:
            expected_idx = max(0, hunk.old_start - 1)
            if expected_idx < cursor or expected_idx > len(plain_lines):
                raise PatchError(f"hunk out of bounds in {rel_path} at line {hunk.old_start}")

            out_lines.extend(plain_lines[cursor:expected_idx])
            src_idx = expected_idx

            for hline in hunk.lines:
                kind = hline[0]
                content = hline[1:]
                if kind == " ":
                    if src_idx >= len(plain_lines) or plain_lines[src_idx] != content:
                        raise PatchError(f"context mismatch in {rel_path} around line {src_idx + 1}")
                    out_lines.append(plain_lines[src_idx])
                    src_idx += 1
                elif kind == "-":
                    if src_idx >= len(plain_lines) or plain_lines[src_idx] != content:
                        raise PatchError(f"removal mismatch in {rel_path} around line {src_idx + 1}")
                    src_idx += 1
                elif kind == "+":
                    out_lines.append(content)

            cursor = src_idx

        out_lines.extend(plain_lines[cursor:])
        rendered = "\n".join(out_lines) + ("\n" if out_lines and had_trailing_nl else "")
        staged[target_file] = rendered

    for file_path, content in staged.items():
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
