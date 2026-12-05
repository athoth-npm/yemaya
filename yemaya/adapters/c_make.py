## @file c_make.py
#  @brief Adaptateur C/C++ generique : le projet porte son propre Makefile (pas de maitre Yemaya).
#  @details La regle generale C/C++ : un compilateur (GCC) + make suffisent. Chaque etape de
#           build execute `make <cible>` dans son repertoire ; les binaires de test sont cherches
#           dans test_bindir a leur propre nom (sans convention de suffixe du maitre).
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import shlex
import shutil
from pathlib import Path
from typing import Any

from .c_master import CMasterAdapter


## @class CMakeAdapter
#  @brief Adaptateur pour projets C/C++ generiques avec leur propre Makefile.
class CMakeAdapter(CMasterAdapter):
    ## @var adapter_name
    #  @brief Nom de la passerelle C/C++ generique (format <lang>-<driver>).
    adapter_name: str = "c-make"

    ## @brief Construit la commande bash d'une etape : `make <cible>` dans son repertoire.
    #  @details Pas de `source Make/setup`, pas de `export OS=`, pas de variables de la fabrique :
    #           le projet est autonome (son propre Makefile, sa propre organisation de sortie).
    #  @param root Racine du workspace ou du scratch.
    #  @param project_cfg Configuration du projet.
    #  @param cwd Repertoire de travail de l'etape.
    #  @param target Cible make de l'etape (vide = cible par defaut).
    #  @return Chaine de commande bash complete.
    def _posix_step_cmd(self, root: Path, project_cfg: dict, cwd: Path, target: str) -> str:
        cwd_posix = self._posix_path(cwd)
        parts = [f"cd {shlex.quote(cwd_posix)}"]
        parts.append(("make " + shlex.quote(target)).strip())
        return " && ".join(parts)

    ## @brief Verifie la presence de make (ou d'un shell POSIX) — pas de maitre a exiger.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Repertoire racine du workspace.
    #  @return Dictionnaire d'etat {"ready": bool, "make_dir": str, "env": dict}.
    def prepare_env(self, project_cfg: dict, workdir: Path) -> dict:
        env = self._build_env(project_cfg)
        has_make = self._posix_shell() is not None or shutil.which("make") is not None
        return {"ready": bool(has_make), "make_dir": "", "env": env}
