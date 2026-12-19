"""Détection de langue FR/EN sans dépendance (mots-outils + accents). `langdetect` est utilisé s'il est installé."""
from __future__ import annotations

import re

FR = set("le la les un une des de du et est ce cette mon ma mes que qui pas dans pour avec sur mais ou où je j tu il elle nous vous ils elles ne n ai a suis sont fait faire erreur liste fonction boucle pourquoi comment quand alors donc plante marche voudrais veux obtiens j'obtiens mon ma".split())
EN = set("the a an of and is are this that my i you it we they not in for with on but or why how when so then my have has was were do does did error list function loop crash works want get getting why".split())


def detect_lang(text: str, default: str = "fr") -> str:
    text = (text or "").strip()
    if len(text) < 8:
        return default
    words = re.findall(r"[a-zà-ÿ']+", text.lower())
    fr = sum(1 for w in words if w in FR) + 2 * len(re.findall(r"[éèêàùçôîï]", text.lower()))
    en = sum(1 for w in words if w in EN)
    if fr == en:
        try:
            from langdetect import detect  # type: ignore
            return "fr" if detect(text) == "fr" else "en"
        except Exception:
            return default
    return "fr" if fr > en else "en"
