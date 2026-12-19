"""Accès OPTIONNEL à un LLM (API Anthropic). Sans clé, FahameyAI fonctionne en mode local complet.

Variables d'environnement : ANTHROPIC_API_KEY, FAHAMEY_MODEL (défaut : claude-sonnet-5-5).
Le LLM sert à : (1) lire des photos manuscrites (vision), (2) reformuler l'explication à partir des
passages du cours, (3) générer de nouveaux exercices (toujours validés par exécution), (4) servir de
point de comparaison few-shot pour l'évaluation.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re

MODEL = os.environ.get("FAHAMEY_MODEL", "claude-sonnet-5-5")
_cache: dict[str, str] = {}  # mise en cache des réponses (coût API)


class LLM:
    def __init__(self) -> None:
        self.client = None
        key = os.environ.get("ANTHROPIC_API_KEY")
        if key:
            try:
                import anthropic  # type: ignore
                self.client = anthropic.Anthropic(api_key=key)
            except Exception:
                self.client = None

    @property
    def available(self) -> bool:
        return self.client is not None

    def complete(self, system: str, prompt: str, max_tokens: int = 900) -> str | None:
        if not self.client:
            return None
        k = hashlib.sha256((system + prompt).encode()).hexdigest()
        if k in _cache:
            return _cache[k]
        try:
            r = self.client.messages.create(model=MODEL, max_tokens=max_tokens, system=system,
                                            messages=[{"role": "user", "content": prompt}])
            text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
            _cache[k] = text
            return text
        except Exception:
            return None

    def json_complete(self, system: str, prompt: str, max_tokens: int = 1500) -> dict | None:
        text = self.complete(system, prompt, max_tokens)
        if not text:
            return None
        m = re.search(r"\{.*\}", text, re.S)
        try:
            return json.loads(m.group(0)) if m else None
        except json.JSONDecodeError:
            return None

    def read_handwriting(self, image: bytes, media_type: str) -> str | None:
        if not self.client:
            return None
        try:
            r = self.client.messages.create(
                model=MODEL, max_tokens=1200,
                messages=[{"role": "user", "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": media_type,
                                                 "data": base64.b64encode(image).decode()}},
                    {"type": "text", "text": "Transcris exactement le code Python de cette photo (indentation comprise). "
                                             "Réponds uniquement avec le code, sans explication, sans balises."}]}])
            text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
            return re.sub(r"^```\w*\n|\n```$", "", text.strip())
        except Exception:
            return None


llm = LLM()
