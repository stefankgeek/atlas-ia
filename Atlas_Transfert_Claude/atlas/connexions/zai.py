"""Z.ai : seuls les modèles affichés « Free » sont inscrits, https://docs.z.ai/guides/overview/pricing (lu le 22/12/2026)."""
from .base import Connexion, model


def _thinking(think):
    return {"thinking": {"type": "enabled" if think else "disabled"}}


class Zai(Connexion):
    id, label, country = "zai", "Z.ai", "Chine"
    base = "https://api.z.ai/api/paas/v4"
    key_name, key_url = "ATLAS_ZAI_KEY", "https://z.ai/manage-apikey/apikey-list"
    quota = "Une demande à la fois"
    note = "Conditions sur tes données non vérifiées : n'y envoie rien de confidentiel."
    reuses_data = True
    models = (
        model("glm-4.7-flash", "GLM 4.7 Flash", 128_000, code=7.5, raisonnement=7, general=7, rapide=7, options=_thinking),
        model("glm-4.5-flash", "GLM 4.5 Flash", 96_000, code=6, raisonnement=6, general=6, rapide=6.5, options=_thinking),
    )
