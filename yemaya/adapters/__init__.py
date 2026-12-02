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
    "c_make": CMakeAdapter,
    "js_pure": JSPureAdapter,
    "nodejs": NodeJSAdapter,
    "python": PythonProjectAdapter,
}


## @brief Instancie la passerelle correspondant à la configuration du projet.
#  @param project_cfg Configuration du projet.
#  @return Instance de StackAdapter.
def get_adapter(project_cfg: dict) -> StackAdapter:
    adapter_key = project_cfg.get("adapter") or project_cfg.get("stack") or "c_make"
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
    "get_adapter",
]
