## @file commands.py
#  @brief Découverte des commandes de composants (entry points du groupe `yemaya.commands`).
#  @details yemaya est une base : les composants (ex. yemaya-agents pour la commande
#           `run`) s'enregistrent via des entry points. Chaque entry point charge un
#           module respectant le protocole : name, help, OPTIONS, add_args(parser),
#           wizard(args, explicit_fields, full_wizard) [optionnel],
#           execute(args, ctx) avec ctx = {"global_cfg", "project_cfg"}.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

COMMANDS_GROUP = "yemaya.commands"


## @brief Charge les commandes externes enregistrées, triées par nom.
#  @return Liste des modules de commande chargés (vide si aucun composant).
def discover() -> list:
    found: list = []
    try:
        from importlib.metadata import entry_points
        eps = entry_points().select(group=COMMANDS_GROUP)
    except Exception:
        return found
    for ep in sorted(eps, key=lambda e: e.name):
        try:
            found.append(ep.load())
        except Exception as exc:
            print("[yemaya] commande externe '%s' indisponible : %s" % (ep.name, exc))
    return found
