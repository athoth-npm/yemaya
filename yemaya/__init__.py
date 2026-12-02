## @file __main__.py
#  @brief Point d'entrée CLI principal pour l'exécution du package Yemaya (`python -m yemaya` ou `yemaya`).
#  @details Délègue l'exécution à l'orchestrateur principal du package.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from . import orchestrator


## @brief Point d'entrée de la ligne de commande Yemaya.
#  @return Code de sortie entier du processus.
def main() -> int:
    result = orchestrator.main()
    return int(result) if isinstance(result, int) else 0


if __name__ == "__main__":
    raise SystemExit(main())
