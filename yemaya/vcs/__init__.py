## @file __init__.py
#  @brief Registre et fabrique des adaptateurs VCS pour Yemaya (SVN par défaut, Git supporté).
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from typing import Any

from .base import VcsAdapter
from .git import GitAdapter
from .svn import SvnAdapter


## @class NoVcsAdapter
#  @brief Adaptateur sans commit automatique (applique uniquement le patch localement).
class NoVcsAdapter(VcsAdapter):
    ## @var vcs_name
    #  @brief Identifiant du mode sans commit VCS.
    vcs_name: str = "none"

    ## @brief Applique le patch localement sans opération VCS.
    #  @param global_cfg Configuration globale.
    #  @param project_cfg Configuration du projet.
    #  @param diff_text Contenu du patch unifié.
    def apply_patch(
        self,
        global_cfg: dict[str, Any],
        project_cfg: dict[str, Any],
        diff_text: str,
    ) -> None:
        SvnAdapter().apply_patch(global_cfg, project_cfg, diff_text)

    ## @brief Ne réalise aucun commit.
    #  @param global_cfg Configuration globale.
    #  @param project_cfg Configuration du projet.
    #  @param commit_msg Message ignoré.
    def commit(
        self,
        global_cfg: dict[str, Any],
        project_cfg: dict[str, Any],
        commit_msg: str,
    ) -> None:
        return None


VCS_ADAPTERS: dict[str, type[VcsAdapter]] = {
    "svn": SvnAdapter,
    "git": GitAdapter,
    "none": NoVcsAdapter,
}


## @brief Retourne l'adaptateur VCS configuré pour le projet ("svn" par défaut).
#  @param project_cfg Configuration du projet.
#  @return Instance de VcsAdapter.
def get_vcs(project_cfg: dict[str, Any]) -> VcsAdapter:
    vcs_key = str(project_cfg.get("vcs") or "svn").strip().lower()
    adapter_cls = VCS_ADAPTERS.get(vcs_key)
    if adapter_cls is None:
        raise ValueError(f"Adaptateur VCS inconnu : {vcs_key}")
    return adapter_cls()


## @brief Fonction utilitaire conservée pour compatibilité avec `svn.apply_and_commit`.
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param diff_text Contenu du patch unifié.
#  @param commit_msg Message de commit.
def apply_and_commit(
    global_cfg: dict[str, Any],
    project_cfg: dict[str, Any],
    diff_text: str,
    commit_msg: str,
) -> None:
    get_vcs(project_cfg).apply_and_commit(global_cfg, project_cfg, diff_text, commit_msg)


__all__ = [
    "VcsAdapter",
    "SvnAdapter",
    "GitAdapter",
    "NoVcsAdapter",
    "VCS_ADAPTERS",
    "get_vcs",
    "apply_and_commit",
]
