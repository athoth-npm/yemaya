## @file review.py
#  @brief Agent de revue statique et dynamique pour Yemaya.
#  @details Analyse les fichiers du projet, les échecs de tests, les warnings de build,
#           le fichier AGENTS.md et l'objectif courant afin de produire une liste
#           structurée de constats actionnables avec un identifiant de fait stable.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import json
import re
from typing import Any

from ..adapters import normalize_adapter


## @brief Extrait un tableau JSON de constats depuis la réponse brute du LLM.
#  @param raw_text Texte retourné par le modèle.
#  @return Liste de dictionnaires représentant des constats.
def _parse_issues_json(raw_text: str) -> list[dict[str, Any]]:
    cleaned = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(\[[\s\S]*?\])\s*```", cleaned)
    candidate = fenced.group(1) if fenced else cleaned

    if not candidate.lstrip().startswith("["):
        start = candidate.find("[")
        end = candidate.rfind("]")
        if start != -1 and end != -1 and end > start:
            candidate = candidate[start : end + 1]

    try:
        data = json.loads(candidate)
    except json.JSONDecodeError:
        return []

    if not isinstance(data, list):
        return []

    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            continue
        fact = str(item.get("fact") or item.get("id") or f"issue_{idx}").strip()
        severity = str(item.get("severity") or "major").strip().lower()
        title = str(item.get("title") or item.get("description") or fact).strip()
        description = str(item.get("description") or title).strip()
        file_path = str(item.get("file") or "").strip()
        line_val = item.get("line", 0)
        try:
            line_num = int(line_val)
        except (TypeError, ValueError):
            line_num = 0
        target_test = str(item.get("target_test") or "").strip()

        normalized.append({
            "id": str(item.get("id") or f"REV-{idx:03d}"),
            "severity": severity,
            "file": file_path,
            "line": line_num,
            "fact": fact,
            "title": title,
            "description": description,
            "target_test": target_test,
        })
    return normalized


## @brief Construit des constats de repli à partir des échecs de tests et nouveaux warnings.
#  @param fails Liste des échecs de tests normalisés.
#  @param warns Liste des warnings de compilation/analyse.
#  @param handled_facts Ensemble des faits déjà traités avec succès.
#  @return Liste de constats de repli.
def _fallback_issues(
    fails: list[dict[str, Any]],
    warns: list[dict[str, Any]],
    handled_facts: set[str],
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for idx, fail in enumerate(fails, start=1):
        suite = str(fail.get("suite") or "suite")
        case = str(fail.get("case") or "case")
        msg = str(fail.get("msg") or "test failure")
        file_path = str(fail.get("file") or "")
        line_num = int(fail.get("line") or 0)
        fact = f"test_fail:{suite}:{case}:{file_path}:{line_num}"
        if fact in handled_facts:
            continue
        issues.append({
            "id": f"FAIL-{idx:03d}",
            "severity": "critical",
            "file": file_path,
            "line": line_num,
            "fact": fact,
            "title": f"Test failure in {suite}/{case}",
            "description": msg,
            "target_test": file_path,
        })

    if not issues:
        for idx, warn in enumerate(warns, start=1):
            file_path = str(warn.get("file") or "")
            line_num = int(warn.get("line") or 0)
            msg = str(warn.get("msg") or "compiler warning")
            fact = f"warn:{file_path}:{line_num}:{msg[:60]}"
            if fact in handled_facts:
                continue
            issues.append({
                "id": f"WARN-{idx:03d}",
                "severity": "major",
                "file": file_path,
                "line": line_num,
                "fact": fact,
                "title": f"Warning in {file_path}:{line_num}",
                "description": msg,
                "target_test": "",
            })

    return issues


## @brief Formate le contexte des fichiers pour le prompt de revue.
#  @param files Dictionnaire {chemin_relatif: contenu}.
#  @param max_chars Budget maximal de caractères à inclure.
#  @return Chaîne formatée prête pour le LLM.
def _format_files_context(files: dict[str, str], max_chars: int = 24000) -> str:
    chunks: list[str] = []
    used = 0
    for rel_path, content in files.items():
        header = f"--- FILE: {rel_path} ---\n"
        remaining = max_chars - used - len(header)
        if remaining <= 200:
            chunks.append(f"... [{len(files) - len(chunks)} additional file(s) truncated] ...")
            break
        snippet = content[:remaining]
        if len(content) > remaining:
            snippet += "\n... [truncated] ..."
        block = header + snippet + "\n"
        chunks.append(block)
        used += len(block)
    return "\n".join(chunks)


## @brief Exécute l'agent de revue sur le projet et l'objectif courant.
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param files Dictionnaire {chemin_relatif: contenu} collecté par la passerelle.
#  @param fails Échecs de tests constatés lors de la baseline.
#  @param warns Warnings relevés lors de la compilation/analyse.
#  @param goal Dictionnaire décrivant l'objectif courant.
#  @param handled_facts Ensemble des identifiants de faits déjà traités.
#  @param agents_md Contenu éventuel de AGENTS.md.
#  @return Liste de constats ordonnés par priorité.
def review(
    global_cfg: dict[str, Any],
    project_cfg: dict[str, Any],
    *,
    files: dict[str, str],
    fails: list[dict[str, Any]] | None = None,
    warns: list[dict[str, Any]] | None = None,
    goal: dict[str, Any] | None = None,
    handled_facts: set[str] | None = None,
    agents_md: str = "",
) -> list[dict[str, Any]]:
    fail_list = fails or []
    warn_list = warns or []
    goal_obj = goal or {"type": "zero_critical_bugs", "severities": ["critical"]}
    seen_facts = handled_facts or set()

    system_prompt = (
        "You are a senior code and test reviewer in the Yemaya multi-agent pipeline.\n"
        "Analyze the provided project files, test failures, build warnings, AGENTS.md instructions, "
        "and current goal.\n"
        "Return ONLY a valid JSON array of issue objects. Each object must contain:\n"
        '  "id": short string (e.g. "REV-001"),\n'
        '  "severity": "critical" | "major" | "minor",\n'
        '  "file": relative file path,\n'
        '  "line": integer line number (0 if unknown),\n'
        '  "fact": stable canonical identifier for the root cause (e.g. "null_ptr:parser.c:42"),\n'
        '  "title": concise summary,\n'
        '  "description": concrete explanation and expected fix,\n'
        '  "target_test": optional test file or test case to verify the fix.\n'
        "Do not repeat issues whose 'fact' is already in already_handled_facts unless unresolved.\n"
        "Return [] if the goal is satisfied and no relevant issue remains."
    )

    user_payload = {
        "project": project_cfg.get("name", ""),
        "adapter": normalize_adapter(project_cfg.get("adapter") or project_cfg.get("stack")),
        "goal": goal_obj,
        "already_handled_facts": sorted(seen_facts),
        "failures": fail_list,
        "warnings": warn_list,
        "agents_md": agents_md[:6000],
        "files_excerpt": _format_files_context(files),
    }

    try:
        from .. import llm as llm_mod

        llm_cfg = global_cfg.get("llm", {})
        client = llm_mod.LLM(
            llm_cfg.get("base_url", ""),
            llm_cfg.get("model"),
            llm_cfg.get("key"),
            timeout=llm_cfg.get("timeout", 300),
        )
        raw_reply = client.complete(
            system=system_prompt,
            user=json.dumps(user_payload, ensure_ascii=False),
        )
        parsed = _parse_issues_json(raw_reply)
        if parsed:
            return parsed
    except Exception:
        pass

    return _fallback_issues(fail_list, warn_list, seen_facts)
