"""Groq, offre gratuite : https://console.groq.com/docs/rate-limits

Quotas gratuits : tableau « Free Plan Limits » de cette page, d'après deux relevés de décembre 2026.
"""
from .base import Connexion, effort, model


def _qwen(think):
    return {"reasoning_effort": "medium" if think else "none", "reasoning_format": "parsed"}


class Groq(Connexion):
    id, label, country = "groq", "Groq", "États-Unis"
    base = "https://api.groq.com/openai/v1"
    key_name, key_url = "ATLAS_GROQ_KEY", "https://console.groq.com/keys"
    quota = "100 demandes par jour et par IA"
    note = "Très rapide, serveurs aux États-Unis. Compte gratuit : n'y ajoute pas de carte bancaire."
    per_minute, per_day, tokens_minute, tokens_day = 10, 100, 8000, 200_000
    models = (
        model("openai/gpt-oss-120b", "GPT-OSS 120B", 131_000, code=8, raisonnement=8.5, general=8, rapide=9, options=effort),
        model("openai/gpt-oss-20b", "GPT-OSS 20B", 131_000, code=6, raisonnement=6, general=6, rapide=9.5, options=effort),
        model("qwen/qwen3.8-27b", "Qwen3.8 27B", 131_000, code=8, raisonnement=8, general=8, rapide=8.5, options=_qwen),
    )
