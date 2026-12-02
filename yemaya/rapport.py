## @file rapport.py
#  @brief Analyse et normalisation des résultats de tests et warnings de compilation/analyse.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import re
from typing import Any


## @brief Transforme une liste brute de résultats en (details, summary, fails).
#  @param results Liste de résultats normalisés.
#  @return Tuple (details, summary, fails).
def parse_tests(results: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int], list[dict[str, Any]]]:
    details = list(results or [])
    fails = [item for item in details if item.get("status") not in ("pass", "ok", "skip")]
    summary = {
        "total": len(details),
        "passed": len(details) - len(fails),
        "failed": len(fails),
    }
    return details, summary, fails


## @brief Indique si l'exécution des tests est au vert.
#  @param results Liste des résultats de tests.
#  @param summary Résumé chiffré optionnel.
#  @return True si aucun échec n'est présent.
def is_green(results: list[dict[str, Any]], summary: dict[str, int] | None = None) -> bool:
    if summary is not None and int(summary.get("failed", 0)) > 0:
        return False
    return all(item.get("status") in ("pass", "ok", "skip") for item in (results or []))


## @brief Extrait les warnings de compilation ou d'analyse statique depuis un journal brut.
#  @param log_text Journal texte complet.
#  @return Liste de dictionnaires {"file": str, "line": int, "msg": str}.
def parse_warnings(log_text: str) -> list[dict[str, Any]]:
    warnings: list[dict[str, Any]] = []
    seen: set[tuple[str, int, str]] = set()
    pattern = re.compile(r"^([^\s:]+):(\d+):\d+:\s*warning:\s*(.+)$", re.MULTILINE)

    for match in pattern.finditer(log_text or ""):
        file_path = match.group(1).strip()
        line_num = int(match.group(2))
        msg = match.group(3).strip()
        key = (file_path, line_num, msg)
        if key not in seen:
            seen.add(key)
            warnings.append({"file": file_path, "line": line_num, "msg": msg})

    return warnings
