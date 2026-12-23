"""NVIDIA API Catalog (build.nvidia.com), accès d'essai : https://docs.api.nvidia.com/nim/reference/llm-apis

Conditions du 19/09/2025 : essai et évaluation seulement ; demandes et réponses peuvent servir à améliorer leurs produits.
"""
from .base import Connexion, effort, gabarit, model, modele


class Nvidia(Connexion):
    id, label, country = "nvidia", "NVIDIA", "États-Unis"
    base = "https://integrate.api.nvidia.com/v1"
    key_name, key_url = "ATLAS_NVIDIA_KEY", "https://build.nvidia.com/settings/api-keys"
    quota = "Environ 40 demandes par minute"
    note = "Offre d'essai : NVIDIA peut réutiliser tes demandes. N'y envoie rien de confidentiel."
    reuses_data = True
    per_minute, per_model = 40, False
    models = (
        model("deepseek-ai/deepseek-v4-pro", "DeepSeek V4 Pro", 128_000, code=9.5, raisonnement=9.5, general=9, rapide=3,
              options=gabarit("thinking")),
        model("nvidia/nemotron-3-super-120b-a12b", "Nemotron 3 Super", 128_000, code=8, raisonnement=8.5, general=8, rapide=6,
              options=gabarit("enable_thinking")),
        model("openai/gpt-oss-120b", "GPT-OSS 120B", 128_000, code=8, raisonnement=8.5, general=8, rapide=6, options=effort),
        modele("nvidia/nemotron-3-ultra-550b-a55b", "Nemotron 3 Ultra", 256_000, gabarit("enable_thinking")),
        modele("z-ai/glm-5.3-flash", "GLM 5.3 Flash", 256_000),
    )
