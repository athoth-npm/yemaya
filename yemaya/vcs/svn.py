## @file svn.py
#  @brief Adaptateur Subversion (SVN) pour l'application de patchs et le commit.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from pathlib import Path
import subprocess
import tempfile
from typing import Any

from .base import VcsAdapter


## @class SvnAdapter
#  @brief Implémentation VCS basée sur la commande `svn` et `patch`.
class SvnAdapter(VcsAdapter):
    ## @var vcs_name
    #  @brief Identifiant de l'adaptateur SVN.
    vcs_name: str = "svn"

    ## @brief Applique un patch unifié sur la copie de travail SVN.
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
                ["patch", "-p1", "-i", tmp_patch.name],
                cwd=str(proj_dir),
                capture_output=True,
                text=True,
                errors="replace",
            )
            if proc.returncode != 0:
                raise RuntimeError(f"svn patch failed: {proc.stderr or proc.stdout}")

    ## @brief Effectue un `svn commit` sur la copie de travail du projet.
    #  @param global_cfg Configuration globale.
    #  @param project_cfg Configuration du projet.
    #  @param commit_msg Message de commit SVN.
    def commit(
        self,
        global_cfg: dict[str, Any],
        project_cfg: dict[str, Any],
        commit_msg: str,
    ) -> None:
        proj_dir: Path = self.resolve_project_dir(global_cfg, project_cfg)
        proc = subprocess.run(
            ["svn", "commit", "-m", commit_msg],
            cwd=str(proj_dir),
            capture_output=True,
            text=True,
            errors="replace",
        )
        if proc.returncode != 0:
            raise RuntimeError(f"svn commit failed: {proc.stderr or proc.stdout}")
