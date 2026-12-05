## @file python_proj.py
#  @brief Passerelle pour les projets Python (compilation bytecode, tests pytest/unittest et collecte).
#  @details Exécute les vérifications de compilation Python, lance la suite de tests configurée
#           et collecte les fichiers .py, pyproject.toml et AGENTS.md.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

from .base import StackAdapter


## @class PythonProjectAdapter
#  @brief Adaptateur de build et de test pour les projets Python.
class PythonProjectAdapter(StackAdapter):
    ## @var adapter_name
    #  @brief Nom de la passerelle Python.
    adapter_name: str = "python-stdlib"

    ## @brief Résout le répertoire du projet.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire racine (workspace ou scratch).
    #  @return Chemin du répertoire projet.
    def _project_dir(self, project_cfg: dict, workdir: Path) -> Path:
        rel = project_cfg.get("path", project_cfg.get("name", ""))
        candidate = workdir / rel if rel else workdir
        return candidate if candidate.exists() else workdir

    ## @brief Retourne l'exécutable Python cible.
    #  @param project_cfg Configuration du projet.
    #  @return Chemin ou commande Python.
    def _python_exe(self, project_cfg: dict) -> str:
        return project_cfg.get("python", {}).get("executable") or sys.executable

    ## @brief Vérifie la disponibilité de l'interpréteur Python.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail.
    #  @return Dictionnaire d'état {"ready": bool, "python": str}.
    def prepare_env(self, project_cfg: dict, workdir: Path) -> dict:
        py_exe = self._python_exe(project_cfg)
        proc = subprocess.run([py_exe, "--version"], capture_output=True, text=True)
        return {
            "ready": proc.returncode == 0,
            "python": (proc.stdout or proc.stderr or "").strip(),
        }

    ## @brief Vérifie la syntaxe et la compilation des fichiers Python du projet.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail.
    #  @return Dictionnaire {"ok": bool, "returncode": int, "log": str}.
    def build(self, project_cfg: dict, workdir: Path) -> dict:
        proj_dir = self._project_dir(project_cfg, workdir)
        py_exe = self._python_exe(project_cfg)
        custom_cmd = project_cfg.get("python", {}).get("build_cmd")

        if custom_cmd:
            # {python} est substitue par l'executable reel : `python` n'est pas
            # toujours sur le PATH (stub Microsoft Store sous Windows, python3 sous
            # Linux). Le toml reste portable grace au placeholder.
            custom_cmd = custom_cmd.replace("{python}", py_exe)
            proc = subprocess.run(
                custom_cmd,
                shell=True,
                cwd=str(proj_dir),
                capture_output=True,
                text=True,
                errors="replace",
            )
        else:
            proc = subprocess.run(
                [py_exe, "-m", "compileall", "-q", "."],
                cwd=str(proj_dir),
                capture_output=True,
                text=True,
                errors="replace",
            )

        out = (proc.stdout or "") + (proc.stderr or "")
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "log": out or "python syntax check ok",
        }

    ## @brief Exécute les tests Python (pytest par défaut ou commande configurée).
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail.
    #  @param scope Liste optionnelle de fichiers/cibles de test.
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
                "suite": "python",
                "case": "compileall",
                "status": "fail",
                "msg": build_res["log"].strip() or "python compile failed",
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
        py_exe = self._python_exe(project_cfg)
        py_cfg = project_cfg.get("python", {})
        test_cmd = py_cfg.get("test_cmd")

        if test_cmd:
            # {python} -> executable reel (portable Windows/Linux, voir build()).
            full_cmd = test_cmd.replace("{python}", py_exe) + (" " + " ".join(scope) if scope else "")
            proc = subprocess.run(
                full_cmd,
                shell=True,
                cwd=str(proj_dir),
                capture_output=True,
                text=True,
                errors="replace",
            )
        else:
            targets = scope or project_cfg.get("test", {}).get("suites", [])
            cmd = [py_exe, "-m", "pytest", "-q", *targets]
            proc = subprocess.run(
                cmd,
                cwd=str(proj_dir),
                capture_output=True,
                text=True,
                errors="replace",
            )

        out = (proc.stdout or "") + (proc.stderr or "")
        logs.append(out)
        passed = proc.returncode == 0
        entry = {
            "suite": "python",
            "case": "pytest",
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

    ## @brief Collecte les fichiers Python, pyproject.toml et AGENTS.md du projet.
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
        ignored_dirs = {".git", "__pycache__", ".venv", "venv", "build", "dist", ".pytest_cache"}

        def _add(rel_path: str) -> None:
            if not rel_path or rel_path in collected:
                return
            full = proj_dir / rel_path
            if full.is_file():
                collected[rel_path] = full.read_text(encoding="utf-8", errors="replace")

        _add("AGENTS.md")
        _add("pyproject.toml")
        if issue and issue.get("file"):
            _add(str(issue["file"]))

        if scope_files:
            for rel in scope_files:
                _add(rel)
        else:
            for entry in sorted(proj_dir.rglob("*.py")):
                if entry.is_file() and not (set(entry.parts) & ignored_dirs):
                    _add(entry.relative_to(proj_dir).as_posix())

        return collected
