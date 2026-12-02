## @file tester.py
#  @brief Agent testeur pour Yemaya.
#  @details Exécute la compilation et les tests (ciblés ou complets) sur un environnement
#           scratch via la passerelle de la stack (ou un runner fourni), détecte les
#           nouveaux warnings par rapport à la baseline et retourne un rapport structuré.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from typing import Any, Callable

from .. import rapport
from ..adapters import get_adapter


## @brief Calcule les warnings nouveaux apparus par rapport à une baseline.
#  @param current_warns Liste des warnings actuels.
#  @param baseline_warns Liste des warnings de référence.
#  @return Liste des nouveaux warnings.
def _compute_new_warnings(
    current_warns: list[dict[str, Any]],
    baseline_warns: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    if not baseline_warns:
        return list(current_warns)

    baseline_keys = {
        (
            str(w.get("file", "")),
            int(w.get("line", 0) or 0),
            str(w.get("msg", "")).strip(),
        )
        for w in baseline_warns
    }

    new_items: list[dict[str, Any]] = []
    for warn in current_warns:
        key = (
            str(warn.get("file", "")),
            int(warn.get("line", 0) or 0),
            str(warn.get("msg", "")).strip(),
        )
        if key not in baseline_keys:
            new_items.append(warn)
    return new_items


## @brief Exécute la validation de build et de tests sur un environnement scratch.
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param scratch_env Répertoire ou objet scratch préparé pour l'essai.
#  @param issue Constat ciblé optionnel (pour orienter le périmètre de test).
#  @param baseline_warns Warnings de référence relevés avant le patch.
#  @param runner Fonction optionnelle (global_cfg, project_cfg, scratch_env) -> tuple.
#  @return Dictionnaire {"green": bool, "results": list[dict], "summary": dict, "fails": list[dict], "new_warns": list[dict], "log": str}.
def run_tests(
    global_cfg: dict[str, Any],
    project_cfg: dict[str, Any],
    scratch_env: Any,
    *,
    issue: dict[str, Any] | None = None,
    baseline_warns: list[dict[str, Any]] | None = None,
    runner: Callable[..., tuple[Any, ...]] | None = None,
) -> dict[str, Any]:
    if runner is not None:
        log, results, green, _details, summary, fails = runner(global_cfg, project_cfg, scratch_env)
        current_warns = rapport.parse_warnings(log)
        new_warns = _compute_new_warnings(current_warns, baseline_warns)
        return {
            "green": bool(green),
            "results": results,
            "summary": summary,
            "fails": fails,
            "new_warns": new_warns,
            "log": log,
        }

    adapter = get_adapter(project_cfg)
    workdir = scratch_env.root if hasattr(scratch_env, "root") else scratch_env
    target_test = issue.get("target_test") if isinstance(issue, dict) and issue.get("target_test") else None
    scope = [str(target_test)] if target_test else None

    test_res = adapter.run_tests(project_cfg, workdir, scope=scope)
    log = str(test_res.get("log", ""))
    results = list(test_res.get("results", []))
    summary = dict(test_res.get("summary", {}))
    fails = list(test_res.get("fails", []))

    current_warns = rapport.parse_warnings(log)
    new_warns = _compute_new_warnings(current_warns, baseline_warns)
    tests_green = rapport.is_green(results, summary) and not fails
    green = bool(tests_green and not new_warns)

    return {
        "green": green,
        "results": results,
        "summary": summary,
        "fails": fails,
        "new_warns": new_warns,
        "log": log,
    }
