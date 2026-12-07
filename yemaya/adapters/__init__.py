## @file __init__.py
#  @brief Registre et fabrique des passerelles de stack pour Yemaya.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from .base import StackAdapter
from .c_make import CMakeAdapter
from .c_master import CMasterAdapter
from .js_node import JSNodeAdapter
from .js_npm import JSNpmAdapter
from .python_stdlib import PythonStdlibAdapter

ADAPTERS: dict[str, type[StackAdapter]] = {
    "c-master": CMasterAdapter,
    "c-make": CMakeAdapter,
    "js-node": JSNodeAdapter,
    "js-npm": JSNpmAdapter,
    "python-stdlib": PythonStdlibAdapter,
}

## @var ADAPTER_ALIASES
#  @brief Noms historiques (avant l'harmonisation <lang>-<driver>) -> noms courants.
#  Les toml existants continuent de fonctionner sans migration.
ADAPTER_ALIASES: dict[str, str] = {
    "c_make": "c-master",
    "js_pure": "js-node",
    "nodejs": "js-npm",
    "node-npm": "js-npm",
    "python": "python-stdlib",
}


## @brief Normalise un identifiant de passerelle (legacy inclus) vers le nom courant.
#  @param key Identifiant brut (toml, CLI, …).
#  @return Nom courant de passerelle (format <lang>-<driver>).
def normalize_adapter(key: object) -> str:
    name = str(key or "c-master").strip().lower()
    if name in ADAPTER_ALIASES:
        return ADAPTER_ALIASES[name]
    # Variante underscore des noms courants (ex. "js_node") -> tiret.
    dashed = name.replace("_", "-")
    return ADAPTER_ALIASES.get(dashed, dashed)


## @var ADAPTERS_GROUP
#  @brief Groupe d'entry points par lequel les composants enregistrent des passerelles.
ADAPTERS_GROUP = "yemaya.adapters"

_discovered: list | None = None


## @brief Charge les passerelles externes enregistrées par les composants.
#  @details Chaque entry point du groupe `yemaya.adapters` charge une CLASSE de
#           StackAdapter (ou une instance). Les noms de passerelle des composants
#           ne doivent pas entrer en collision avec les passerelles intégrées
#           (en cas de collision, l'intégrée gagne). Resultat mis en cache.
#  @return Liste des instances de StackAdapter externes (vide si aucun composant).
def discover_adapters() -> list:
    global _discovered
    if _discovered is not None:
        return _discovered
    found: list = []
    try:
        from importlib.metadata import entry_points
        eps = entry_points().select(group=ADAPTERS_GROUP)
    except Exception:
        eps = []
    for ep in sorted(eps, key=lambda e: e.name):
        try:
            obj = ep.load()
        except Exception as exc:
            print("[yemaya] passerelle externe '%s' indisponible : %s" % (ep.name, exc))
            continue
        if isinstance(obj, type):
            obj = obj()
        found.append(obj)
    _discovered = found
    return found


## @brief Noms des passerelles disponibles (intégrées + composants), triés.
#  @return Liste des noms de passerelle.
def available_adapters() -> list[str]:
    names = list(ADAPTERS)
    for adapter in discover_adapters():
        name = str(getattr(adapter, "adapter_name", ""))
        if name and name not in names:
            names.append(name)
    return sorted(names)


## @brief Instancie la passerelle correspondant à la configuration du projet.
#  @param project_cfg Configuration du projet.
#  @return Instance de StackAdapter.
def get_adapter(project_cfg: dict) -> StackAdapter:
    adapter_key = normalize_adapter(project_cfg.get("adapter") or project_cfg.get("stack"))
    adapter_cls = ADAPTERS.get(adapter_key)
    if adapter_cls is None:
        # Passerelle externe (composant) ?
        for adapter in discover_adapters():
            if str(getattr(adapter, "adapter_name", "")) == adapter_key:
                return adapter
        raise ValueError(
            "Passerelle inconnue : %s (disponibles : %s)"
            % (adapter_key, ", ".join(available_adapters()))
        )
    return adapter_cls()


__all__ = [
    "StackAdapter",
    "CMakeAdapter",
    "CMasterAdapter",
    "JSNodeAdapter",
    "JSNpmAdapter",
    "PythonStdlibAdapter",
    "ADAPTERS",
    "ADAPTER_ALIASES",
    "ADAPTERS_GROUP",
    "normalize_adapter",
    "get_adapter",
    "discover_adapters",
    "available_adapters",
]
