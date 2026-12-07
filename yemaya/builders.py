## @file builders.py
#  @brief Pont de build et de test reliant Yemaya aux adaptateurs de stack (c-make, js-node, js-npm, python-stdlib).
#  @details Fournit des fonctions utilitaires simples pour préparer l'environnement,
#           compiler/vérifier un projet et exécuter sa suite de tests via la passerelle configurée.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import rapport
from . import scratch
from .adapters import get_adapter


## @brief Résout le répertoire de travail effectif (ScratchEnv, Path ou workspace projet).
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param workdir Objet ScratchEnv, Path ou None.
#  @return Chemin du répertoire racine d'exécution.
def _resolve_workdir(
    global_cfg: dict[str, Any],
    project_cfg: dict[str, Any],
    workdir: Any = None,
) -> Path:
    if workdir is None:
        return Path(global_cfg["workspace"])
    if hasattr(workdir, "root"):
        return Path(workdir.root)
    return Path(workdir)


## @brief Prépare l'environnement de build/test selon l'adaptateur du projet.
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param workdir Répertoire ou environnement scratch optionnel.
#  @return État d'environnement retourné par l'adaptateur.
def prepare_env(
    global_cfg: dict[str, Any],
    project_cfg: dict[str, Any],
    workdir: Any = None,
) -> dict[str, Any]:
    adapter = get_adapter(project_cfg)
    root = _resolve_workdir(global_cfg, project_cfg, workdir)
    return adapter.prepare_env(project_cfg, root)


## @brief Exécute l'étape de build ou de vérification syntaxique du projet.
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param workdir Répertoire ou environnement scratch optionnel.
#  @return Dictionnaire {"ok": bool, "returncode": int, "log": str}.
def build(
    global_cfg: dict[str, Any],
    project_cfg: dict[str, Any],
    workdir: Any = None,
) -> dict[str, Any]:
    adapter = get_adapter(project_cfg)
    root = _resolve_workdir(global_cfg, project_cfg, workdir)
    return adapter.build(project_cfg, root)


## @brief Exécute la suite de tests et retourne le tuple historique (log, results, green, details, summary, fails).
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param workdir Répertoire ou environnement scratch optionnel.
#  @param scope Périmètre optionnel de tests.
#  @return Tuple (log, results, green, details, summary, fails).
def run_tests(
    global_cfg: dict[str, Any],
    project_cfg: dict[str, Any],
    workdir: Any = None,
    scope: list[str] | None = None,
) -> tuple[str, list[dict[str, Any]], bool, list[dict[str, Any]], dict[str, int], list[dict[str, Any]]]:
    adapter = get_adapter(project_cfg)
    root = _resolve_workdir(global_cfg, project_cfg, workdir)
    out = adapter.run_tests(project_cfg, root, scope=scope)

    log = str(out.get("log", ""))
    raw_results = list(out.get("results", []))
    details, summary, fails = rapport.parse_tests(raw_results)
    # "empty" (adaptateur) : aucun cas de test collecté = pas de preuve de test,
    # on ne déclare jamais le vert.
    green = rapport.is_green(details, summary) and not fails and not out.get("empty", False)
    return log, raw_results, green, details, summary, fails

## @brief Compile puis exécute la suite de tests sur un environnement scratch.
#  @details Pont bas-niveau partagé par build-test (base) et run (composant agents) :
#           transfert SSH si build_on = linux, puis déléguation à l'adaptateur.
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param scratch_env Instance de scratch isolé.
#  @return Tuple (log, results, green, details, summary, fails).
def build_and_test(
    global_cfg: dict[str, Any],
    project_cfg: dict[str, Any],
    scratch_env,
) -> tuple[str, list[dict[str, Any]], bool, list[dict[str, Any]], dict[str, int], list[dict[str, Any]]]:
    if global_cfg["build_on"] == "linux":
        scratch.transfer_scratch(global_cfg, scratch_env.root)
    return run_tests(global_cfg, project_cfg, scratch_env)
