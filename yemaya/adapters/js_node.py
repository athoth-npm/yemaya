## @file js_node.py
#  @brief Passerelle pour les projets JavaScript pur (sans dépendance obligatoire à Make/ ou package.json).
#  @details Vérifie la syntaxe via `node --check`, exécute les scripts de test configurés
#           et collecte les fichiers JavaScript (.js, .mjs, .cjs) ainsi que AGENTS.md.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from pathlib import Path
import subprocess

from .base import StackAdapter


## @class JSNodeAdapter
#  @brief Adaptateur de build et de test pour scripts et modules JavaScript pur.
class JSNodeAdapter(StackAdapter):
    ## @var adapter_name
    #  @brief Nom de la passerelle JavaScript pur.
    adapter_name: str = "js-node"

    ## @brief Résout le répertoire du projet.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire racine (workspace ou scratch).
    #  @return Chemin du répertoire projet.
    def _project_dir(self, project_cfg: dict, workdir: Path) -> Path:
        rel = project_cfg.get("path", project_cfg.get("name", ""))
        candidate = workdir / rel if rel else workdir
        return candidate if candidate.exists() else workdir

    ## @brief Vérifie la disponibilité de l'interpréteur Node.js.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail.
    #  @return Dictionnaire d'état {"ready": bool, "runtime": str}.
    def prepare_env(self, project_cfg: dict, workdir: Path) -> dict:
        proc = subprocess.run(["node", "--version"], capture_output=True, text=True)
        return {
            "ready": proc.returncode == 0,
            "runtime": (proc.stdout or "").strip(),
        }

    ## @brief Vérifie la syntaxe de tous les fichiers JavaScript du projet via `node --check`.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail.
    #  @return Dictionnaire {"ok": bool, "returncode": int, "log": str}.
    def build(self, project_cfg: dict, workdir: Path) -> dict:
        proj_dir = self._project_dir(project_cfg, workdir)
        js_files = sorted(
            p for p in proj_dir.rglob("*")
            if p.is_file()
            and p.suffix in (".js", ".mjs", ".cjs")
            and "node_modules" not in p.parts
        )
        logs: list[str] = []
        for js_file in js_files:
            proc = subprocess.run(
                ["node", "--check", str(js_file)],
                cwd=str(proj_dir),
                capture_output=True,
                text=True,
                errors="replace",
            )
            out = (proc.stdout or "") + (proc.stderr or "")
            if out.strip():
                logs.append(f"$ node --check {js_file.relative_to(proj_dir)}\n{out}")
            if proc.returncode != 0:
                return {
                    "ok": False,
                    "returncode": proc.returncode,
                    "log": "\n".join(logs),
                }
        return {"ok": True, "returncode": 0, "log": "\n".join(logs) or "syntax check ok"}

    ## @brief Exécute les scripts de test JavaScript configurés.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail.
    #  @param scope Liste optionnelle de fichiers de test à exécuter.
    #  @return Rapport normalisé {"results": list[dict], "summary": dict, "fails": list[dict], "log": str}.
    def run_tests(
        self,
        project_cfg: dict,
        workdir: Path,
        scope: list[str] | None = None,
    ) -> dict:
        build_res = self.build(project_cfg, workdir)
        logs: list[str] = [build_res["log"]]
        if not build_res["ok"]:
            fail_entry = {
                "suite": "syntax",
                "case": "node_check",
                "status": "fail",
                "msg": build_res["log"].strip() or "syntax error",
                "file": "",
                "line": 0,
            }
            return {
                "results": [fail_entry],
                "summary": {"total": 1, "passed": 0, "failed": 1},
                "fails": [fail_entry],
                "log": "\n".join(logs),
            }

        proj_dir = self._project_dir(project_cfg, workdir)
        test_files = scope if scope else project_cfg.get("test", {}).get("suites", [])
        results: list[dict] = []

        for test_rel in test_files:
            test_path = proj_dir / test_rel
            proc = subprocess.run(
                ["node", str(test_path)],
                cwd=str(proj_dir),
                capture_output=True,
                text=True,
                errors="replace",
            )
            out = (proc.stdout or "") + (proc.stderr or "")
            logs.append(f"$ node {test_rel}\n{out}")
            passed = proc.returncode == 0
            results.append({
                "suite": "js-node",
                "case": test_rel,
                "status": "pass" if passed else "fail",
                "msg": "ok" if passed else (out.strip() or f"exit code {proc.returncode}"),
                "file": test_rel,
                "line": 0,
            })

        fails = [r for r in results if r["status"] != "pass"]
        return {
            "results": results,
            "summary": {
                "total": len(results),
                "passed": len(results) - len(fails),
                "failed": len(fails),
            },
            "fails": fails,
            "log": "\n".join(logs),
        }

    ## @brief Collecte les fichiers JS et AGENTS.md du projet.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail.
    #  @param issue Constat optionnel ciblé en priorité.
    #  @param scope_files Liste optionnelle de fichiers à inclure.
    #  @return Dictionnaire {chemin_relatif: contenu_texte}.
    def collect_context(
        self,
        project_cfg: dict,
        workdir: Path,
        issue: dict | None = None,
        scope_files: list[str] | None = None,
    ) -> dict[str, str]:
        proj_dir = self._project_dir(project_cfg, workdir)
        collected: dict[str, str] = {}

        def _add(rel_path: str) -> None:
            if not rel_path or rel_path in collected:
                return
            full = proj_dir / rel_path
            if full.is_file():
                collected[rel_path] = full.read_text(encoding="utf-8", errors="replace")

        _add("AGENTS.md")
        if issue and issue.get("file"):
            _add(str(issue["file"]))

        if scope_files:
            for rel in scope_files:
                _add(rel)
        else:
            for entry in sorted(proj_dir.rglob("*")):
                if entry.is_file() and "node_modules" not in entry.parts and entry.suffix in (".js", ".mjs", ".cjs"):
                    _add(entry.relative_to(proj_dir).as_posix())

        return collected
