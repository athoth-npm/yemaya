## @file i18n.py
#  @brief Detection de la langue systeme et messages utilisateur traduits pour Yemaya.
#  @details francais quand le locale de l'OS est francais, anglais sinon (repli).
#           Surcharge par la variable d'environnement YEMAYA_LANG (fr|en).
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import os


## @var _MESSAGES
#  @brief Messages bilingues : cle -> (francais, anglais).
_MESSAGES: dict[str, tuple[str, str]] = {
    "resultat": ("RESULTAT", "RESULT"),
    "green": ("VERT", "GREEN"),
    "red": ("ROUGE", "RED"),
}


## @brief Detecte la langue d'affichage.
#  @details Priorite : YEMAYA_LANG (fr|en), puis locale POSIX (LC_ALL > LC_MESSAGES >
#           LANG), puis registre Windows (HKCU Control Panel International LocaleName).
#           Repli : "en".
#  @return "fr" ou "en".
def detect_lang() -> str:
    forced = os.environ.get("YEMAYA_LANG", "").strip().lower()
    if forced in ("fr", "en"):
        return forced
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        loc = os.environ.get(var, "").strip()
        if loc:
            return "fr" if loc[:2].lower() == "fr" else "en"
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as key:
                locale_name, _ = winreg.QueryValueEx(key, "LocaleName")
            return "fr" if str(locale_name)[:2].lower() == "fr" else "en"
        except OSError:
            pass
    return "en"


## @var LANG
#  @brief Langue en vigueur pour le processus (detectee a l'import).
LANG: str = detect_lang()


## @brief Retourne le message traduit pour la langue courante.
#  @param key Cle de message (voir _MESSAGES).
#  @return Chaîne traduite (francais si LANG == "fr", anglais sinon).
def t(key: str) -> str:
    french, english = _MESSAGES[key]
    return french if LANG == "fr" else english


__all__ = ["detect_lang", "t", "LANG"]
