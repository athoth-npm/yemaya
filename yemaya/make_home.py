## @file make_home.py
#  @brief Localisation du maitre de build C/C++ (Make/) — référencé, jamais embarqué.
#  @details Make/ est un outil standalone que l'utilisateur place où il veut (repo
#           git Make, compilable sans yemaya). yemaya le RÉFÉRENCE à l'exécution,
#           dans cet ordre :
#             1. YEMAYA_MAKE_HOME — chemin explicite vers le dossier Make/ ;
#             2. MAKE_CMD — si Make/setup est déjà sourcé (le chemin
#                <Make>/Makefile figure dans la variable de session) ;
#             3. sinon None (check affiche « A VERIFIER », build inopérant).
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import os
import re
from pathlib import Path


## @brief Reconvertit un chemin en forme MSYS (/u/...) en forme Windows (U:/...).
#  @details No-op sous Linux et sur les chemins deja valides pour la plateforme.
#  @param s Chemin brut (variable d'environnement, MAKE_CMD, ...).
#  @return Path interpretable par la plateforme.
def _coerce(s: str) -> Path:
    if os.name == "nt":
        m = re.fullmatch(r"/([A-Za-z])/(.*)", s)
        if m:
            return Path(m.group(1).upper() + ":/" + m.group(2).replace("/", "\\"))
    return Path(s)


## @brief Cherche le dossier Make/ du maitre de build C/C++.
#  @details Ordre de résolution : YEMAYA_MAKE_HOME, puis MAKE_CMD (setup déjà sourcé).
#  @return Path vers le dossier Make/ (contient Makefile), ou None si absent.
def find_make_home() -> Path | None:
    home = os.environ.get("YEMAYA_MAKE_HOME", "").strip()
    if home:
        p = _coerce(home).expanduser()
        if (p / "Makefile").is_file():
            return p
    # MAKE_CMD = "@make --no-print-directory -f <Make>/Makefile \"TARGET_DEPS=$^\""
    m = re.search(r"-f\s+(\S+/)Makefile", os.environ.get("MAKE_CMD", ""))
    if m:
        p = _coerce(m.group(1))
        if (p / "Makefile").is_file():
            return p
    return None


## @brief Message d'aide lisible quand le maitre Make/ est introuvable.
#  @return Chaîne d'aide (variable à définir, origine du repo Make).
def make_home_hint() -> str:
    return (
        "maitre de build C/C++ (Make/) introuvable : defini la variable "
        "d'environnement YEMAYA_MAKE_HOME vers ton dossier Make/ (repo git Make), "
        "ou source Make/setup avant d'invoquer yemaya."
    )


__all__ = ["find_make_home", "make_home_hint"]
