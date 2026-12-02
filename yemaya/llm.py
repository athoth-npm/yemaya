## @file llm.py
#  @brief Client HTTP léger compatible API OpenAI / Ollama pour les agents Yemaya.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import json
import urllib.error
import urllib.request


## @class LLM
#  @brief Client de complétion de chat pour les appels d'agents.
class LLM:
    ## @brief Initialise le client LLM.
    #  @param base_url URL de base de l'API (ex. http://127.0.0.1:11434/v1).
    #  @param model Identifiant optionnel du modèle.
    #  @param api_key Clé d'authentification optionnelle.
    #  @param timeout Délai maximal d'attente en secondes.
    def __init__(
        self,
        base_url: str,
        model: str | None = None,
        api_key: str | None = None,
        timeout: int = 120,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or ""
        self.timeout = timeout
        self.model = model or self._discover_model()

    ## @brief Interroge /models pour déduire le premier modèle disponible si non précisé.
    #  @return Nom du modèle découvert.
    def _discover_model(self) -> str:
        url = f"{self.base_url}/models"
        req = urllib.request.Request(url, method="GET")
        if self.api_key:
            req.add_header("Authorization", f"Bearer {self.api_key}")
        with urllib.request.urlopen(req, timeout=min(self.timeout, 15)) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
        items = payload.get("data") or payload.get("models") or []
        if items and isinstance(items[0], dict):
            return str(items[0].get("id") or items[0].get("name") or "default")
        return "default"

    ## @brief Envoie un couple (system, user) et retourne le texte de réponse.
    #  @param system Prompt système.
    #  @param user Prompt utilisateur.
    #  @param temperature Température d'échantillonnage.
    #  @return Contenu textuel retourné par le modèle.
    def complete(self, system: str, user: str, temperature: float = 0.1) -> str:
        endpoint = f"{self.base_url}/chat/completions"
        body = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        raw_data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(endpoint, data=raw_data, method="POST")
        req.add_header("Content-Type", "application/json")
        if self.api_key:
            req.add_header("Authorization", f"Bearer {self.api_key}")

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"LLM HTTP error {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"LLM connection failed: {exc.reason}") from exc

        choices = payload.get("choices") or []
        if not choices:
            raise RuntimeError("LLM returned no choices")
        message = choices[0].get("message") or {}
        return str(message.get("content") or "")
