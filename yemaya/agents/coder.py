## @file coder.py
#  @brief Agent codeur pour Yemaya.
#  @details Génère un patch unifié minimal et ciblé pour corriger un constat donné,
#           ou retourne un signal GATE:<motif> si la modification dépasse le périmètre
#           autorisé ou les contraintes définies dans AGENTS.md.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import json
import re
from typing import Any


## @brief Nettoie la sortie du LLM pour extraire un patch unifié ou une directive GATE:.
#  @param raw_text Réponse brute du modèle.
#  @return Patch unifié prêt à être appliqué ou chaîne commençant par GATE:.
def _sanitize_patch_output(raw_text: str) -> str:
    text = raw_text.strip()
    if text.startswith("GATE:"):
        return text.splitlines()[0].strip()

    for line in text.splitlines():
        if line.strip().startswith("GATE:"):
            return line.strip()

    fenced = re.search(r"```(?:diff|patch)?\s*([\s\S]*?)```", text)
    if fenced:
        return fenced.group(1).strip() + "\n"

    return text + ("\n" if text and not text.endswith("\n") else "")


## @brief Construit le contexte de code pour le prompt de l'agent codeur.
#  @param files Dictionnaire {chemin_relatif: contenu}.
#  @param issue Constat ciblé.
#  @param max_chars Budget maximal de caractères.
#  @return Chaîne formatée des fichiers pertinents.
def _format_coder_context(
    files: dict[str, str],
    issue: dict[str, Any],
    max_chars: int = 24000,
) -> str:
    ordered_keys: list[str] = []
    target_file = str(issue.get("file") or "")
    if target_file in files:
        ordered_keys.append(target_file)
    for key in files:
        if key not in ordered_keys:
            ordered_keys.append(key)

    chunks: list[str] = []
    used = 0
    for key in ordered_keys:
        content = files[key]
        header = f"=== {key} ===\n"
        remaining = max_chars - used - len(header)
        if remaining <= 200:
            break
        snippet = content[:remaining]
        if len(content) > remaining:
            snippet += "\n... [truncated] ...\n"
        block = header + snippet + "\n"
        chunks.append(block)
        used += len(block)
    return "\n".join(chunks)


## @brief Génère un patch unifié ou une demande de garde-fou pour un constat donné.
#  @param global_cfg Configuration globale.
#  @param issue Dictionnaire décrivant le constat à corriger.
#  @param files Dictionnaire {chemin_relatif: contenu} disponible pour l'édition.
#  @param feedback Retour d'erreur éventuel d'une tentative précédente (patch ou test).
#  @param agents_md Contenu éventuel de AGENTS.md.
#  @return Patch unifié (format diff -u) ou directive GATE:<motif>.
def fix(
    global_cfg: dict[str, Any],
    issue: dict[str, Any],
    files: dict[str, str],
    feedback: str | None = None,
    *,
    agents_md: str = "",
) -> str:
    system_prompt = (
        "You are a precise software engineer agent in the Yemaya multi-agent pipeline.\n"
        "Produce a minimal, clean unified diff (standard `--- a/...` / `+++ b/...` patch) "
        "that resolves the target issue while respecting AGENTS.md and existing style.\n"
        "Keep changes strictly scoped to the issue.\n"
        "If resolving the issue requires changing public interfaces, build scripts, "
        "or protected files outside safe scope, respond ONLY with:\n"
        "GATE: <concise reason>\n"
        "Do not include explanatory prose outside a diff block or GATE: line."
    )

    user_parts = [
        "TARGET ISSUE:\n" + json.dumps(issue, ensure_ascii=False, indent=2),
    ]
    if agents_md:
        user_parts.append("PROJECT RULES (AGENTS.md):\n" + agents_md[:5000])
    if feedback:
        user_parts.append("PREVIOUS ATTEMPT FEEDBACK:\n" + feedback[:4000])
    user_parts.append("REPOSITORY FILES:\n" + _format_coder_context(files, issue))

    from .. import llm as llm_mod

    llm_cfg = global_cfg.get("llm", {})
    client = llm_mod.LLM(
        llm_cfg.get("base_url", ""),
        llm_cfg.get("model"),
        llm_cfg.get("key"),
        timeout=llm_cfg.get("timeout", 300),
    )
    raw_reply = client.complete(
        system=system_prompt,
        user="\n\n".join(user_parts),
    )
    return _sanitize_patch_output(raw_reply)
