"""OVHcloud AI Endpoints en accès anonyme : ni compte, ni clé, donc aucune facture possible.

Adresse, modèles et limite de 2 demandes par minute, par adresse IP et par modèle : catalogue officiel lu le 22/12/2026,
https://www.ovhcloud.com/en/public-cloud/ai-endpoints/catalog/
Une clé OVH activerait la facturation : ce module n'en accepte pas.
"""
from .base import Connexion, effort, gabarit, model, modele


class Ovh(Connexion):
    id, label, country = "ovh", "OVHcloud", "France"
    base = "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1"
    key_url = "https://www.ovhcloud.com/fr/public-cloud/ai-endpoints/catalog/"
    quota = "2 demandes par minute et par IA"
    note = "Fonctionne tout de suite, sans compte. OVHcloud déclare ne pas conserver les demandes."
    per_minute = 2
    models = (
        model("DeepSeek-V4.1-Flash-1017", "DeepSeek V4.1 Flash", 1_000_000, code=9, raisonnement=9, general=9, rapide=6,
              options=gabarit("thinking")),
        model("Qwen3.5-397B-A17B", "Qwen3.5 397B", 262_000, code=8.5, raisonnement=9, general=8.5, rapide=4,
              options=gabarit("enable_thinking")),
        model("Qwen3.8-27B", "Qwen3.8 27B", 262_000, code=8, raisonnement=8, general=8, rapide=6.5,
              options=gabarit("enable_thinking")),
        model("gpt-oss-120b", "GPT-OSS 120B", 131_000, code=8, raisonnement=8.5, general=8, rapide=6, options=effort),
        model("gpt-oss-20b", "GPT-OSS 20B", 131_000, code=6, raisonnement=6, general=6, rapide=7.5, options=effort),
        modele("qwen3.6-35b-a3b", "Qwen3.6 35B", 262_000, gabarit("enable_thinking")),
        modele("gemma-4-26b-a4b", "Gemma 4 26B", 128_000),
        modele("nemotron3-nano-30b", "Nemotron 3 Nano", 128_000, gabarit("enable_thinking")),
        modele("Mistral-Small-3.2-24B-Instruct-2506", "Mistral Small 3.2", 128_000),
    )

    def headers(self, key):
        return {}   # jamais de clé : c'est ce qui garantit la gratuité
