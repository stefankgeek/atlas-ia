"""Cloudflare Workers AI : 10 000 neurones gratuits par jour, remis à zéro à minuit UTC.

https://developers.cloudflare.com/workers-ai/platform/pricing/ (lu le 22/12/2026). Sur l'offre gratuite, un dépassement est
refusé ; Atlas s'arrête de toute façon avant. Cloudflare écrit que les réponses appartiennent au client et GPT-OSS est
sous licence Apache 2.0 : ses réponses peuvent servir à l'entraînement.
"""
from .base import Connexion, effort, model


class Cloudflare(Connexion):
    id, label, country = "cloudflare", "Cloudflare", "États-Unis"
    base = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1"
    key_name, key_url = "ATLAS_CLOUDFLARE_KEY", "https://dash.cloudflare.com/profile/api-tokens"
    account_name, account_label = "ATLAS_CLOUDFLARE_ACCOUNT", "Identifiant de compte (Account ID)"
    quota = "10 000 neurones par jour, soit une centaine de réponses moyennes"
    note = "Crée un jeton avec le modèle « Workers AI ». Cloudflare déclare ne pas entraîner d'IA avec tes demandes."
    trainable = True
    neurons_day, per_model = 10_000, False
    models = (
        model("@cf/openai/gpt-oss-120b", "GPT-OSS 120B", 128_000, code=8, raisonnement=8.5, general=8, rapide=6,
              options=effort, neurones=(31_818, 68_182)),
        model("@cf/openai/gpt-oss-20b", "GPT-OSS 20B", 128_000, code=6, raisonnement=6, general=6, rapide=7.5,
              options=effort, neurones=(18_182, 27_273)),
    )

    def url(self, account=""):
        return self.base.replace("{account}", account) + "/chat/completions"
