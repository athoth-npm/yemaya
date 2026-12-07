## @file config.py
#  @brief Chargement et résolution des configurations globale et projet pour Yemaya.
#  @details Isole l'espace de configuration Yemaya (par défaut <home>/.yemaya —
#           $HOME/.yemaya sous Linux, %USERPROFILE%\.yemaya sous Windows — ou YEMAYA_HOME)
#           tout en restant compatible avec les fichiers TOML existants.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import os
from pathlib import Path
import tomllib
from typing import Any

from .adapters import normalize_adapter


## @brief Retourne le répertoire racine de configuration et d'état de Yemaya.
#  @return Chemin du répertoire racine Yemaya.
def get_yemaya_home() -> Path:
    env_home = os.environ.get("YEMAYA_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser().resolve()
    return (Path.home() / ".yemaya").resolve()


## @var RAISON
#  @brief Chemin racine de référence pour la configuration, les projets et les cycles.
RAISON: Path = get_yemaya_home()


## @brief Charge un fichier TOML si présent, sinon retourne un dictionnaire vide.
#  @param path Chemin du fichier TOML.
#  @return Dictionnaire issu du parsing TOML.
def _load_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("rb") as handle:
        data = tomllib.load(handle)
    return data if isinstance(data, dict) else {}


## @brief Charge la configuration globale de Yemaya avec valeurs par défaut sûres.
#  @return Dictionnaire de configuration globale.
def load_global() -> dict[str, Any]:
    home = get_yemaya_home()
    raw = _load_toml(home / "config.toml")
    default_ws = str(raw.get("workspace") or (Path.home() / "share" / "Projects" / "work"))
    llm_raw = raw.get("llm", {}) if isinstance(raw.get("llm"), dict) else {}
    remote_raw = raw.get("remote", {}) if isinstance(raw.get("remote"), dict) else {}
    scratch_raw = raw.get("scratch", {}) if isinstance(raw.get("scratch"), dict) else {}
    make_raw = raw.get("make", {}) if isinstance(raw.get("make"), dict) else {}

    return {
        "workspace": default_ws,
        "build_on": str(raw.get("build_on") or "local"),
        "llm": {
            "base_url": str(llm_raw.get("base_url") or "http://127.0.0.1:11434/v1"),
            # vide = auto-decouvert via /models (plus robuste qu'un nom hardcode)
            "model": str(llm_raw.get("model") or ""),
            "key": str(llm_raw.get("key") or ""),
            "timeout": int(llm_raw.get("timeout") or 300),
        },
        "remote": {
            "host": str(remote_raw.get("host") or ""),
            "scratch": str(remote_raw.get("scratch") or "/tmp/yemaya_scratch"),
        },
        # Par defaut, le scratch va dans le temp systeme (disque local) : un scratch
        # sous YEMAYA_HOME casse si celle-ci est sur un share reseau (gcc ne peut pas
        # y creer les .o). `[scratch] root` dans config.toml pour surcharger.
        "scratch": {
            "root": str(scratch_raw.get("root") or ""),
        },
        # Emplacement du maitre de build C/C++ (repo Make, standalone). Pose une fois
        # (install.sh / install.bat du repo Make, ou a la main) ; l'env YEMAYA_MAKE_HOME
        # le surcharge par session. Vide = Make/ non localise (voir make_home).
        "make_home": str(make_raw.get("home") or ""),
    }


## @brief Charge la configuration d'un projet donné (projets/<name>.toml).
#  @param project_name Identifiant du projet.
#  @return Dictionnaire de configuration du projet normalisé.
def load_project(project_name: str) -> dict[str, Any]:
    home = get_yemaya_home()
    proj_file = home / "projets" / f"{project_name}.toml"
    raw = _load_toml(proj_file)

    build_raw = raw.get("build", {}) if isinstance(raw.get("build"), dict) else {}
    test_raw = raw.get("test", {}) if isinstance(raw.get("test"), dict) else {}
    agents_raw = raw.get("agents", {}) if isinstance(raw.get("agents"), dict) else {}
    node_raw = raw.get("node", {}) if isinstance(raw.get("node"), dict) else {}
    python_raw = raw.get("python", {}) if isinstance(raw.get("python"), dict) else {}

    adapter_name = normalize_adapter(raw.get("adapter") or raw.get("stack"))

    return {
        "name": str(raw.get("name") or project_name),
        "path": str(raw.get("path") or project_name),
        "adapter": adapter_name,
        "stack": adapter_name,
        "shared": bool(raw.get("shared", False)),
        "svn_url": str(raw.get("svn_url") or ""),
        "build": {
            "mode": str(build_raw.get("mode") or "debug"),
            "bits": int(build_raw.get("bits") or 64),
            "steps": list(build_raw.get("steps") or []),
            "test_binaries": list(build_raw.get("test_binaries") or []),
            "test_bindir": str(build_raw.get("test_bindir") or ""),
        },
        "test": {
            "suites": list(test_raw.get("suites") or []),
        },
        "node": dict(node_raw),
        "python": dict(python_raw),
        "agents": {
            "max_retries": int(agents_raw.get("max_retries") or 2),
        },
    }
