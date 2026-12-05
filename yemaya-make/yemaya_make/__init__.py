## @file __init__.py
#  @brief Paquet yemaya-make : le maitre de build C/C++ (Make/) de yemaya.
#  @details Le maitre (Makefile, setup, setup.bat, include/declare.h) est embarque
#           dans ce paquet ; yemaya le recupere dans chaque scratch de build.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from pathlib import Path

## @var _MAKE_DIR
#  @brief Répertoire du maitre (Makefile, setup, setup.bat, include/).
_MAKE_DIR = Path(__file__).resolve().parent / "Make"


## @brief Chemin du répertoire Make/ du maitre de build C/C++.
#  @return Path vers le Make/ embarqué (contient Makefile, setup, include/).
def make_root() -> Path:
    if not (_MAKE_DIR / "Makefile").is_file():
        raise RuntimeError(
            "yemaya-make est installé mais Make/Makefile est introuvable : "
            f"{_MAKE_DIR}. Réinstallez le paquet (pip install --force-reinstall yemaya-make)."
        )
    return _MAKE_DIR


__all__ = ["make_root"]
