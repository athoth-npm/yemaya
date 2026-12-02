## @file gates.py
#  @brief Garde-fous (gates) évaluant les fichiers modifiés et le contenu d'un patch.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from pathlib import PurePosixPath


## @brief Classe un patch selon les règles de garde-fou humain.
#  @param touched_files Liste des chemins relatifs touchés par le patch.
#  @param diff_text Contenu du patch unifié.
#  @param shared True si le projet est partagé / transversal.
#  @return Liste des motifs de garde-fou déclenchés (vide si aucun).
def classer(touched_files: list[str], diff_text: str, *, shared: bool = False) -> list[str]:
    reasons: list[str] = []
    protected_basenames = {
        "Makefile",
        "MANIFEST",
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "pyproject.toml",
        "AGENTS.md",
    }

    for rel in touched_files:
        norm = rel.replace("\\", "/")
        base = PurePosixPath(norm).name
        if base in protected_basenames:
            reasons.append(f"protected file modified: {norm}")
        if norm.startswith("include/") or "/include/" in norm:
            reasons.append(f"public header modified: {norm}")

    if shared and len(touched_files) > 2:
        reasons.append(f"shared project multi-file patch ({len(touched_files)} files)")

    if "unsafe" in diff_text.lower() or "system(" in diff_text:
        reasons.append("sensitive construct detected in diff")

    return reasons
