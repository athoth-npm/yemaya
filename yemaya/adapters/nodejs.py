## @file nodejs.py
#  @brief Passerelle pour les projets Node.js pilotés par package.json et gestionnaire de paquets.
#  @details Exécute les commandes de build et de test configurées (npm / pnpm / yarn),
#           et collecte les sources JS/TS, package.json et AGENTS.md.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import json
from pathlib import Path
import subprocess

from .base import StackAdapter


## @class NodeJSAdapter
#  @brief Adaptateur de build et de test pour les projets Node.js.
class NodeJSAdapter(StackAdapter):
    ## @var adapter_name
    #  @brief Nom de la passerelle Node.js.
    adapter_name: str = "node-npm"

    ## @brief Résout le répertoire du projet.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire racine (workspace ou scratch).
    #  @return Chemin du répertoire projet.
    def _project_dir(self, project_cfg: dict, workdir: Path) -> Path:
        rel = project_cfg.get("path", project_cfg.get("name", ""))
        candidate = workdir / rel if rel else workdir
        return candidate if candidate.exists() else workdir

    ## @brief Retourne le gestionnaire de paquets configuré ("npm", "pnpm", "yarn").
    #  @param project_cfg Configuration du projet.
    #  @return Nom de l'exécutable du gestionnaire.
    def _pkg_manager(self, project_cfg: dict) -> str:
        return project_cfg.get("node", {}).get("pkg_manager", "npm")

    ## @brief Vérifie la présence du runtime Node.js et du gestionnaire de paquets.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail.
    #  @return Dictionnaire d'état {"ready": bool, "pkg_manager": str}.
    def prepare_env(self, project_cfg: dict, workdir: Path) -> dict:
        pm = self._pkg_manager(project_cfg)
        proc = subprocess.run([pm, "--version"], capture_output=True, text=True)
        return {
            "ready": proc.returncode == 0,
            "pkg_manager": pm,
        }

    ## @brief Exécute la commande de build Node.js configurée (par défaut `npm run build` si script présent).
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail.
    #  @return Dictionnaire {"ok": bool, "returncode": int, "log": str}.
    def build(self, project_cfg: dict, workdir: Path) -> dict:
        proj_dir = self._project_dir(project_cfg, workdir)
        node_cfg = project_cfg.get("node", {})
        custom_cmd = node_cfg.get("build_cmd")

        if custom_cmd:
            proc = subprocess.run(
                custom_cmd,
                shell=True,
                cwd=str(proj_dir),
                capture_output=True,
                text=True,
                errors="replace",
            )
            out = (proc.stdout or "") + (proc.stderr or "")
            return {"ok": proc.returncode == 0, "returncode": proc.returncode, "log": out}

        pkg_json = proj_dir / "package.json"
        if pkg_json.is_file():
            data = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace"))
            if "build" in data.get("scripts", {}):
                pm = self._pkg_manager(project_cfg)
                proc = subprocess.run(
                    [pm, "run", "build"],
                    cwd=str(proj_dir),
                    capture_output=True,
                    text=True,
                    errors="replace",
                )
                out = (proc.stdout or "") + (proc.stderr or "")
                return {"ok": proc.returncode == 0, "returncode": proc.returncode, "log": out}

        return {"ok": True, "returncode": 0, "log": "no build step configured"}

    ## @brief Exécute les tests Node.js configurés et retourne un rapport normalisé.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail.
    #  @param scope Périmètre optionnel passé en argument aux tests.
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
                "suite": "node-npm",
                "case": "build",
                "status": "fail",
                "msg": build_res["log"].strip() or "build failed",
                "file": "package.json",
                "line": 0,
            }
            return {
                "results": [fail_entry],
                "summary": {"total": 1, "passed": 0, "failed": 1},
                "fails": [fail_entry],
                "log": "\n".join(logs),
            }

        proj_dir = self._project_dir(project_cfg, workdir)
        node_cfg = project_cfg.get("node", {})
        test_cmd = node_cfg.get("test_cmd")

        if test_cmd:
            cmd_str = test_cmd + (" " + " ".join(scope) if scope else "")
            proc = subprocess.run(
                cmd_str,
                shell=True,
                cwd=str(proj_dir),
                capture_output=True,
                text=True,
                errors="replace",
            )
        else:
            pm = self._pkg_manager(project_cfg)
            cmd_list = [pm, "test"]
            if scope:
                cmd_list.extend(["--", *scope])
            proc = subprocess.run(
                cmd_list,
                cwd=str(proj_dir),
                capture_output=True,
                text=True,
                errors="replace",
            )

        out = (proc.stdout or "") + (proc.stderr or "")
        logs.append(out)
        passed = proc.returncode == 0
        entry = {
            "suite": "node-npm",
            "case": "test_suite",
            "status": "pass" if passed else "fail",
            "msg": "ok" if passed else (out.strip()[-500:] or f"exit code {proc.returncode}"),
            "file": "",
            "line": 0,
        }
        fails = [] if passed else [entry]
        return {
            "results": [entry],
            "summary": {"total": 1, "passed": 1 if passed else 0, "failed": len(fails)},
            "fails": fails,
            "log": "\n".join(logs),
        }

    ## @brief Collecte les fichiers JS/TS/JSON et AGENTS.md d'un projet Node.js.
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
        ignored_dirs = {"node_modules", ".git", "dist", "build", "coverage"}

        def _add(rel_path: str) -> None:
            if not rel_path or rel_path in collected:
                return
            full = proj_dir / rel_path
            if full.is_file():
                collected[rel_path] = full.read_text(encoding="utf-8", errors="replace")

        _add("AGENTS.md")
        _add("package.json")
        if issue and issue.get("file"):
            _add(str(issue["file"]))

        if scope_files:
            for rel in scope_files:
                _add(rel)
        else:
            for entry in sorted(proj_dir.rglob("*")):
                if entry.is_file() and not (set(entry.parts) & ignored_dirs):
                    if entry.suffix in (".js", ".mjs", ".cjs", ".ts", ".tsx", ".json"):
                        if entry.name != "package-lock.json":
                            _add(entry.relative_to(proj_dir).as_posix())

        return collected
