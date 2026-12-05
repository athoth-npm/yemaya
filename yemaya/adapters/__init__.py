## @file __init__.py
#  @brief Registre et fabrique des passerelles de stack pour Yemaya.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from .base import StackAdapter
from .c_make import CMakeAdapter
from .js_pure import JSPureAdapter
from .nodejs import NodeJSAdapter
from .python_proj import PythonProjectAdapter

ADAPTERS: dict[str, type[StackAdapter]] = {
    "c-make": CMakeAdapter,
    "js-node": JSPureAdapter,
    "js-npm": NodeJSAdapter,
    "python-stdlib": PythonProjectAdapter,
}

## @var ADAPTER_ALIASES
#  @brief Noms historiques (avant l'harmonisation <lang>-<driver>) -> noms courants.
#  Les toml existants continuent de fonctionner sans migration.
ADAPTER_ALIASES: dict[str, str] = {
    "c_make": "c-make",
    "js_pure": "js-node",
    "nodejs": "js-npm",
    "node-npm": "js-npm",
    "python": "python-stdlib",
}


## @brief Normalise un identifiant de passerelle (legacy inclus) vers le nom courant.
#  @param key Identifiant brut (toml, CLI, …).
#  @return Nom courant de passerelle (format <lang>-<driver>).
def normalize_adapter(key: object) -> str:
    name = str(key or "c-make").strip().lower()
    if name in ADAPTER_ALIASES:
        return ADAPTER_ALIASES[name]
    # Variante underscore des noms courants (ex. "js_node") -> tiret.
    dashed = name.replace("_", "-")
    return ADAPTER_ALIASES.get(dashed, dashed)


## @brief Instancie la passerelle correspondant à la configuration du projet.
#  @param project_cfg Configuration du projet.
#  @return Instance de StackAdapter.
def get_adapter(project_cfg: dict) -> StackAdapter:
    adapter_key = normalize_adapter(project_cfg.get("adapter") or project_cfg.get("stack"))
    adapter_cls = ADAPTERS.get(adapter_key)
    if adapter_cls is None:
        raise ValueError(f"Passerelle inconnue : {adapter_key}")
    return adapter_cls()


__all__ = [
    "StackAdapter",
    "CMakeAdapter",
    "JSPureAdapter",
    "NodeJSAdapter",
    "PythonProjectAdapter",
    "ADAPTERS",
    "ADAPTER_ALIASES",
    "normalize_adapter",
    "get_adapter",
]
