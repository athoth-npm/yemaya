## @file base.py
#  @brief Définition de l'interface commune des adaptateurs de gestion de versions (VCS) pour Yemaya.
#  @details Découple l'orchestrateur des commandes spécifiques à un dépôt (SVN, Git, ou mode sans commit)
#           tout en conservant une API uniforme pour appliquer un patch et valider les changements.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


## @class VcsAdapter
#  @brief Classe de base abstraite représentant un adaptateur VCS (SVN, Git, etc.).
class VcsAdapter(ABC):
    ## @var vcs_name
    #  @brief Identifiant court du système de versions ("svn", "git", "none").
    vcs_name: str = "base"

    ## @brief Résout le répertoire de travail du projet dans le workspace.
    #  @param global_cfg Configuration globale.
    #  @param project_cfg Configuration du projet.
    #  @return Chemin complet du répertoire du projet.
    def resolve_project_dir(self, global_cfg: dict[str, Any], project_cfg: dict[str, Any]) -> Path:
        workspace = Path(global_cfg["workspace"])
        rel_path = project_cfg.get("path", project_cfg["name"])
        return workspace / rel_path

    ## @brief Applique un patch unifié sur la copie de travail du projet.
    #  @param global_cfg Configuration globale.
    #  @param project_cfg Configuration du projet.
    #  @param diff_text Contenu du patch unifié.
    @abstractmethod
    def apply_patch(
        self,
        global_cfg: dict[str, Any],
        project_cfg: dict[str, Any],
        diff_text: str,
    ) -> None:
        raise NotImplementedError

    ## @brief Valide les changements locaux dans le dépôt cible.
    #  @param global_cfg Configuration globale.
    #  @param project_cfg Configuration du projet.
    #  @param commit_msg Message de commit.
    @abstractmethod
    def commit(
        self,
        global_cfg: dict[str, Any],
        project_cfg: dict[str, Any],
        commit_msg: str,
    ) -> None:
        raise NotImplementedError

    ## @brief Applique un patch puis valide le commit dans le dépôt cible.
    #  @param global_cfg Configuration globale.
    #  @param project_cfg Configuration du projet.
    #  @param diff_text Contenu du patch unifié.
    #  @param commit_msg Message de commit.
    def apply_and_commit(
        self,
        global_cfg: dict[str, Any],
        project_cfg: dict[str, Any],
        diff_text: str,
        commit_msg: str,
    ) -> None:
        self.apply_patch(global_cfg, project_cfg, diff_text)
        self.commit(global_cfg, project_cfg, commit_msg)
