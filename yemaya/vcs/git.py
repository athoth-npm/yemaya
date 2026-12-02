## @file git.py
#  @brief Adaptateur Git pour l'application de patchs (`git apply`), l'indexation et le commit.
#  @details Gère l'application de patch sur le dépôt Git, l'indexation (`git add -A`),
#           les variables d'identité auteur optionnelles et la remise à zéro de l'index en cas d'échec.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
from typing import Any

from .base import VcsAdapter


## @class GitAdapter
#  @brief Implémentation VCS basée sur `git apply`, `git add` et `git commit`.
class GitAdapter(VcsAdapter):
    ## @var vcs_name
    #  @brief Identifiant de l'adaptateur Git.
    vcs_name: str = "git"

    ## @brief Construit l'environnement Git en injectant l'auteur si configuré.
    #  @param project_cfg Configuration du projet.
    #  @return Dictionnaire d'environnement pour les sous-processus Git.
    def _git_env(self, project_cfg: dict[str, Any]) -> dict[str, str]:
        env = dict(os.environ)
        git_cfg = project_cfg.get("git", {}) if isinstance(project_cfg.get("git"), dict) else {}
        author_name = str(git_cfg.get("author_name") or "").strip()
        author_email = str(git_cfg.get("author_email") or "").strip()
        if author_name:
            env["GIT_AUTHOR_NAME"] = author_name
            env["GIT_COMMITTER_NAME"] = author_name
        if author_email:
            env["GIT_AUTHOR_EMAIL"] = author_email
            env["GIT_COMMITTER_EMAIL"] = author_email
        return env

    ## @brief Applique un patch unifié via `git apply`.
    #  @param global_cfg Configuration globale.
    #  @param project_cfg Configuration du projet.
    #  @param diff_text Contenu du patch unifié.
    def apply_patch(
        self,
        global_cfg: dict[str, Any],
        project_cfg: dict[str, Any],
        diff_text: str,
    ) -> None:
        proj_dir: Path = self.resolve_project_dir(global_cfg, project_cfg)
        if not proj_dir.is_dir():
            raise RuntimeError(f"project directory not found: {proj_dir}")

        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".patch", delete=True) as tmp_patch:
            tmp_patch.write(diff_text)
            tmp_patch.flush()

            proc = subprocess.run(
                ["git", "apply", "--index", tmp_patch.name],
                cwd=str(proj_dir),
                env=self._git_env(project_cfg),
                capture_output=True,
                text=True,
                errors="replace",
            )
            if proc.returncode != 0:
                # Repli sans --index si le fichier est nouveau ou non suivi
                fallback = subprocess.run(
                    ["git", "apply", tmp_patch.name],
                    cwd=str(proj_dir),
                    env=self._git_env(project_cfg),
                    capture_output=True,
                    text=True,
                    errors="replace",
                )
                if fallback.returncode != 0:
                    raise RuntimeError(f"git apply failed: {fallback.stderr or fallback.stdout}")

    ## @brief Indexe les modifications et exécute `git commit -m`.
    #  @param global_cfg Configuration globale.
    #  @param project_cfg Configuration du projet.
    #  @param commit_msg Message de commit Git.
    def commit(
        self,
        global_cfg: dict[str, Any],
        project_cfg: dict[str, Any],
        commit_msg: str,
    ) -> None:
        proj_dir: Path = self.resolve_project_dir(global_cfg, project_cfg)
        env = self._git_env(project_cfg)

        add_proc = subprocess.run(
            ["git", "add", "-A"],
            cwd=str(proj_dir),
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
        )
        if add_proc.returncode != 0:
            raise RuntimeError(f"git add failed: {add_proc.stderr or add_proc.stdout}")

        commit_proc = subprocess.run(
            ["git", "commit", "-m", commit_msg],
            cwd=str(proj_dir),
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
        )
        if commit_proc.returncode != 0:
            subprocess.run(["git", "reset"], cwd=str(proj_dir), capture_output=True, text=True)
            raise RuntimeError(f"git commit failed: {commit_proc.stderr or commit_proc.stdout}")
