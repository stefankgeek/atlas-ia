"""Autres hébergeurs gratuits, décrits par un tableau : tous parlent le même langage, seuls changent l'adresse et les limites.

Adresses, modèles et limites relevés le 22/12/2026 chez l'hébergeur quand sa page était lisible, sinon dans deux listes publiques
(amardeeplakshkar/awesome-free-llm-apis et mnfst/awesome-free-llm-apis). ``verified`` : exploitant connu et gratuité lue chez lui.
Tout le reste est affiché « non vérifié » et reste coupé tant que l'utilisateur ne l'active pas.

Écartés : OpenRouter (refusé par l'utilisateur), GitHub Models (fermé le 30/07/2026), Cerebras, AxForge et Aion Labs (carte bancaire),
Mistral, Ollama Cloud et Hugging Face (accès logiciel payant), Gemini (offre gratuite interdite aux logiciels destinés à l'Europe),
OpenCode Zen (réservé à son logiciel), ModelScope et SiliconFlow (identité vérifiée exigée), CrowLLM (certaines IA « :free » facturées).
"""
from .base import Connexion, effort, gabarit, modele

IDENTITY = "Exploitant non vérifié."
LOGGED = "Tes demandes peuvent être conservées ou réutilisées : rien de confidentiel."


def cohere_effort(think):
    return {"reasoning_effort": "high" if think else "none"}


def suffixe(row):
    return str(row["id"]).endswith(":free")


def _m(*ids, context=128_000):
    return tuple(modele(i, context=context, options=effort if "gpt-oss" in i else None) for i in ids)


def _c(ident, label, base, country, models, quota, *, url="", note="", free=None, key=True, verified=False, manual=None, **limits):
    """Fabrique le module d'un hébergeur. ``free`` : règle qui reconnaît ses IA gratuites dans sa liste en direct."""
    fields = {"id": ident, "label": label, "base": base, "country": country, "models": models, "quota": quota, "key_url": url,
              "note": " ".join(x for x in ("" if verified else IDENTITY, note) if x), "verified": verified,
              "key_name": f"ATLAS_{ident.upper()}_KEY" if key else "", "reuses_data": True,
              "manual": (not verified) if manual is None else manual, "discovers": bool(free), **limits}
    if free:
        fields["free"] = lambda self, row: free(row)
    return type(ident.capitalize(), (Connexion,), fields)()


VERIFIES = (
    _c("cohere", "Cohere", "https://api.cohere.ai/compatibility/v1", "Canada",
       (modele("command-a-plus-05-2026", "Command A+", 128_000, cohere_effort), modele("command-a-03-2025", "Command A", 256_000),
        modele("command-a-reasoning-08-2025", "Command A Reasoning", 256_000, cohere_effort)),
       "1 000 demandes par mois", url="https://dashboard.cohere.com/api-keys", verified=True,
       note="Clé d'essai pour un usage non commercial.", per_minute=20, per_month=1000, per_model=False),
    _c("sambanova", "SambaNova", "https://api.sambanova.ai/v1", "États-Unis", _m("gpt-oss-120b", "gemma-4-31B-it"),
       "20 demandes par jour et par IA", url="https://cloud.sambanova.ai/apis", verified=True,
       note="Gratuit tant qu'aucun moyen de paiement n'est lié au compte.", per_minute=20, per_day=20, tokens_day=200_000),
    _c("freeinference", "FreeInference (Harvard)", "https://freeinference.org/v1", "États-Unis",
       _m("glm-5.3-flash", "deepseek-v4-flash", "qwen3.6-35b", context=256_000), "Quota quotidien variable", url="https://freeinference.org",
       verified=True, note="Service de recherche : toutes les demandes sont enregistrées et peuvent être publiées après anonymisation."),
    _c("munito", "Munito AI", "https://api.munito.ai/inference/v1", "France",
       _m("deepseek-ai/deepseek-v4.1-flash-1017", "zai-org/glm-5.3-flash", "deepseek-ai/deepseek-v4-flash", context=256_000),
       "Environ 2 millions de tokens par jour et par IA", url="https://docs.munito.ai/pricing", verified=True,
       note="Demande un numéro de téléphone vérifié. Service parfois saturé.", tokens_day=2_000_000),
    _c("kilo", "Kilo", "https://ai-gateway.kilo.ai/api/v1", "États-Unis",
       _m("nvidia/nemotron-3-ultra-550b-a55b:free", "nvidia/nemotron-3.5-super-vl:free", "kilo-auto/free", context=256_000),
       "200 demandes par heure, toutes IA confondues", key=False, verified=True, manual=True, note=LOGGED, free=suffixe,
       url="https://kilo.ai/docs/gateway/usage-and-billing", per_hour=200, per_model=False),
    _c("aihorde", "AI Horde", "https://oai.aihorde.net/v1", "Bénévoles du monde entier", _m("Qwen/Qwen4-35B-A3B", "Qwen/Qwen3.8-Flash-Next", context=32_000),
       "File d'attente, réponses courtes", key=False, verified=True, manual=True, free=lambda row: True, url="https://aihorde.net",
       note="Les ordinateurs de bénévoles répondent, et leurs propriétaires peuvent lire tes demandes.", fixed_key="0000000000", max_output=512),
)

NON_VERIFIES = (
    _c("grexlabs", "GrexLabs", "https://www.grexlabs.in/api/v1", "Inde",
       _m("deepseek/deepseek-v4:free", "moonshotai/kimi-k4:free", "nvidia/nemotron-3-ultra-550b-a55b:free", "google/gemma-4-31b-it:free"),
       "100 demandes par jour", key=False, free=suffixe, url="https://www.grexlabs.in/docs", per_minute=60, per_day=100, per_model=False),
    _c("blockrun", "BlockRun", "https://blockrun.ai/api/v1", "Inconnu",
       _m("nvidia/nemotron-3-ultra-550b", "nvidia/nemotron-3-super-120b", "thinkingmachines/inkling-2-small", "poolside/laguna-xs-2.1"),
       "100 demandes par heure", key=False, free=lambda row: row.get("billing_mode") == "free" and row.get("available") is not False,
       url="https://blockrun.ai", note=LOGGED, per_minute=10, per_hour=100, per_model=False),
    _c("llm7", "LLM7", "https://api.llm7.io/v1", "Royaume-Uni", _m("gemma4:31b", "gpt-oss:20b"), "Limites non publiées", key=False,
       url="https://llm7.io", note="Cet accès sans compte n'est plus documenté et peut s'arrêter."),
    _c("vaaya", "Vaaya", "https://vaaya.ai/api/llm/v1", "Inde",
       _m("deepseek/deepseek-v4-flash:free", "openai/gpt-oss-120b:free", "google/gemma-4-26b-a4b-it:free", "openai/gpt-oss-20b:free"),
       "200 000 tokens par jour", url="https://vaaya.ai/free-llm-api/key", note="Demande un compte GitHub d'au moins 90 jours.",
       per_minute=30, tokens_day=200_000, per_model=False),
    _c("clod", "CLōD", "https://api.clod.io/v1", "Canada", _m("clod/gemma-4-31b-it", "clod/qwen3p5-9b", context=10_000), "50 demandes par jour",
       url="https://app.clod.io", note="Réponses courtes.", per_day=50, tokens_day=200_000, per_model=False, max_output=2000),
    _c("runcrate", "Runcrate", "https://api.runcrate.ai/v1", "États-Unis",
       _m("deepseek-ai/DeepSeek-V4.1-Flash", "zai-org/GLM-5.3", "zai-org/GLM-5.3-Flash", "Qwen/Qwen3.8-Flash", "openai/gpt-oss-120b", context=256_000),
       "Quota hebdomadaire non publié", url="https://www.runcrate.ai/inference/free",
       note="Connecte-toi avec un compte GitHub d'au moins 30 jours : c'est la seule inscription sans carte."),
    _c("gonka", "Gonka Broker", "https://proxy.gonkabroker.com/v1", "États-Unis",
       _m("deepseek-ai/DeepSeek-V4-Flash-0731", "zai-org/GLM-5.3-Flash", "MiniMaxAI/MiniMax-M2.7"), "Environ 1 million de tokens par mois",
       url="https://app.gonkabroker.com/signup", note="Demande un numéro de téléphone."),
    _c("kitani", "Kitani", "https://api.kitani.ai/v1", "États-Unis", _m("qwen/qwen4-35b-a3b", context=36_000), "200 demandes par jour",
       url="https://www.kitani.ai/docs/free-tier", per_minute=20, per_day=200, per_model=False, max_output=4096),
    _c("orcarouter", "OrcaRouter", "https://api.orcarouter.ai/v1", "Inconnu",
       _m("deepseek/deepseek-v4.1-flash-1214-free", "z-ai/glm-5.3-flash-free"), "50 demandes par jour", url="https://www.orcarouter.ai/offers",
       note="Demande un compte GitHub.", per_minute=10, per_day=50, per_model=False),
    _c("merkium", "Merkium", "https://chat.merkium.nl/api/v1", "Pays-Bas", _m("pluto-1.2-pro", "ganymede-1.1", "pluto-1.2-flash", context=32_000),
       "30 demandes par minute", url="https://www.merkium.nl/pricing", per_minute=30, per_model=False),
    _c("typhoon", "OpenTyphoon", "https://api.opentyphoon.ai/v1", "Thaïlande", _m("typhoon-v2.5-30b-a3b-instruct"), "200 demandes par minute",
       url="https://opentyphoon.ai", note="IA spécialisée en thaï. " + LOGGED, per_minute=200),
    _c("tokenharbor", "Token Harbor", "https://tokenharbor.ai/v1", "Inconnu", _m("deepseek-v4.1-flash:free", "mimo-v2.6-flash:free"),
       "Quota sur 7 jours, montant non publié", url="https://tokenharbor.ai", note="IA gratuites à autoriser dans ton compte. " + LOGGED,
       free=suffixe, per_minute=60, per_model=False),
    _c("llmtr", "LLMTR", "https://llmtr.com/v1", "Turquie",
       _m("nvidia/nemotron-3.5-super-vl-free", "qwen/qwen3.8-27b-free", "thinkingmachines/inkling-2-mini-free"),
       "Quota quotidien non publié", url="https://llmtr.com", note=LOGGED),
    _c("bazaarlink", "BazaarLink", "https://api.bazaarlink.ai/v1", "Taïwan",
       _m("deepseek/deepseek-flash-free", "qwen/qwen3.7-flash", "nvidia/nemotron-3.5-lightning-free"), "Jusqu'à 60 demandes par jour",
       url="https://bazaarlink.ai/free", per_minute=10, per_day=60, per_model=False),
    _c("origincoder", "OriginCoder", "https://origincoder.com/v1", "Inconnu", _m("deepseek-v4.1-flash"), "Limites non publiées",
       url="https://origincoder.com/register", note="Crée la clé dans un groupe DeepSeek. " + LOGGED),
    _c("cheapllm", "cheapllm.shop", "https://cheapllm.shop/v1", "France", _m("qwen4-35b-a3b"), "Sans limite horaire annoncée",
       url="https://cheapllm.shop/signup"),
    _c("zro", "Zro", "https://zro.moonmath.ai/v1", "Inconnu", _m("deepseek-v4.1-flash", context=256_000), "Quota quotidien non publié",
       url="https://zro.moonmath.ai/get-started?plan=free", note=LOGGED),
    _c("plugsky", "Plugsky", "https://api.plugsky.com/v1", "Inconnu", _m("plugsky-micro", context=32_000), "Une vingtaine de demandes toutes les 5 heures",
       url="https://plugsky.com/pricing", note="Réponses courtes.", per_minute=30, per_day=100, tokens_day=50_000, max_output=2000, per_model=False),
    _c("unorouter", "UnoRouter", "https://api.unorouter.com/v1", "Allemagne", (), "Environ 1 demande par minute et par IA",
       url="https://unorouter.com/token", note="Connexion par Discord ou GitHub.", free=suffixe, per_minute=1),
    _c("requesty", "Requesty", "https://router.requesty.ai/v1", "Royaume-Uni", (), "200 demandes par jour", url="https://app.requesty.ai/api-keys",
       note=LOGGED, free=lambda row: str(row.get("input_price")) in ("0", "0.0") and str(row.get("output_price")) in ("0", "0.0"),
       per_day=200, per_model=False),
)

AUTRES = VERIFIES + NON_VERIFIES
