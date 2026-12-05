## @file base.py
#  @brief Définition de l'interface commune des passerelles de build et de test pour Yemaya.
#  @details Chaque adaptateur de stack (C/C++ via Make/, JavaScript pur, Node.js, Python)
#           implémente ce contrat afin d'isoler l'orchestrateur et les agents des
#           spécificités techniques de chaque environnement.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


## @class StackAdapter
#  @brief Classe de base abstraite représentant une passerelle vers un système de build/test.
class StackAdapter(ABC):
    ## @var adapter_name
    #  @brief Identifiant court de la passerelle (format <lang>-<driver>, ex. "c-make", "js-node").
    adapter_name: str = "base"

    ## @brief Prépare ou vérifie l'environnement d'exécution pour le projet.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail (workspace ou répertoire scratch).
    #  @return Dictionnaire d'état d'environnement (ex. {"ready": True, "env": {...}}).
    @abstractmethod
    def prepare_env(self, project_cfg: dict, workdir: Path) -> dict:
        raise NotImplementedError

    ## @brief Compile ou vérifie le code source du projet.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail où s'effectue la compilation.
    #  @return Dictionnaire contenant {"ok": bool, "returncode": int, "log": str}.
    @abstractmethod
    def build(self, project_cfg: dict, workdir: Path) -> dict:
        raise NotImplementedError

    ## @brief Exécute les tests (ciblés ou complets) et normalise les résultats.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire de travail où s'exécutent les tests.
    #  @param scope Périmètre optionnel (liste de fichiers/suites ou cibles).
    #  @return Dictionnaire normalisé {"results": list[dict], "summary": dict, "fails": list[dict], "log": str}.
    @abstractmethod
    def run_tests(
        self,
        project_cfg: dict,
        workdir: Path,
        scope: list[str] | None = None,
    ) -> dict:
        raise NotImplementedError

    ## @brief Collecte les fichiers pertinents pour les agents de revue et de codage.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire racine du projet ou du scratch.
    #  @param issue Constat optionnel ciblé en priorité.
    #  @param scope_files Liste optionnelle de fichiers restreignant la collecte.
    #  @return Dictionnaire {chemin_relatif: contenu_texte}.
    @abstractmethod
    def collect_context(
        self,
        project_cfg: dict,
        workdir: Path,
        issue: dict | None = None,
        scope_files: list[str] | None = None,
    ) -> dict[str, str]:
        raise NotImplementedError
