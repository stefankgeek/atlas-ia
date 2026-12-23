"""Base commune des modules de connexion : un fichier par fournisseur, tous au format « chat/completions ».

Règle du projet : gratuit seulement. Un module ne liste que des modèles accessibles sans payer et déclare les quotas
gratuits ; le routeur (atlas/online.py) s'arrête avant de les dépasser. Pour ajouter un fournisseur : créer un module,
puis l'inscrire dans ``connexions/__init__.py``.
"""
import re


def model(mid, label, context, *, code, raisonnement, general, rapide, reflexion=True, options=None, neurones=None):
    """Les notes de 0 à 10 sont un ordre de préférence choisi pour Atlas, pas une mesure officielle."""
    return {"id": mid, "label": label, "context": context, "reflexion": reflexion, "options": options, "neurones": neurones,
            "notes": {"code": code, "raisonnement": raisonnement, "general": general, "rapide": rapide}}


def effort(think):
    return {"reasoning_effort": "medium" if think else "low"}


def gabarit(name):
    """Réglage de réflexion passé au gabarit du modèle (hébergeurs vLLM)."""
    return lambda think: {"chat_template_kwargs": {name: bool(think)}}


FAMILLES = [   # (motif, notes code / raisonnement / général / rapide)
    (r"deepseek-v4.*pro|kimi-k[34]|glm-5\.[2-9](?!.*flash)|intellect-4", (9, 9, 9, 3)),
    (r"deepseek", (8.5, 8.5, 8.5, 6)),
    (r"glm-5.*flash|qwen3\.5-397b|minimax|mimo|nemotron-3-ultra", (8.5, 8.5, 8, 5)),
    (r"qwen4|qwen3\.8|gpt-oss.120b|nemotron-3.*super|command-a", (8, 8, 8, 6)),
    (r"qwen3\.[67]|gemma-?4.*(?:26|31)b|glm-4|inkling|laguna|flint|nemotron", (7, 7, 7, 6.5)),
    (r"gpt-oss|mistral|command-r|qwen", (6, 6, 6, 7)),
]
# Écartés d'une liste lue en direct : pas du chat, versions débridées ou jeux de rôle, et tout ce qui passe par OpenRouter.
ECARTES = re.compile(r"(?i)openrouter|embed|rerank|guard|image|video|whisper|tts|ocr|audio|bge|toolcall|uncensored|ablit|heretic|debug|"
                     r"meromero|bizkit|lumimaid|magnum|stheno|lunaris|[-_/]rp|roleplay|(?<![\w.])(?:0\.\d|[1-4](?:\.\d)?)b\b")


MARQUES = [   # (motif, nom affiché, créateur)
    ("deepseek", "DeepSeek", "DeepSeek (Chine)"), ("qwen", "Qwen", "Alibaba (Chine)"), ("gpt-?oss", "GPT-OSS", "OpenAI (États-Unis), modèle libre"),
    ("glm", "GLM", "Z.ai (Chine)"), ("nemotron", "Nemotron", "NVIDIA (États-Unis)"), ("gemma", "Gemma", "Google (États-Unis), modèle libre"),
    ("mistral", "Mistral", "Mistral AI (France)"), ("command", "Command", "Cohere (Canada)"), ("kimi", "Kimi", "Moonshot AI (Chine)"),
    ("minimax", "MiniMax", "MiniMax (Chine)"), ("mimo", "MiMo", "Xiaomi (Chine)"), ("inkling", "Inkling", "Thinking Machines (États-Unis)"),
    ("laguna", "Laguna", "Poolside"), ("typhoon", "Typhoon", "SCB 10X (Thaïlande)"),
]


def titre(mid):
    """Nom lisible : « zai-org/GLM-5.3-Flash:free » devient « GLM 5.3 Flash »."""
    name = re.sub(r"[-_:]free$", "", mid.split("/")[-1])
    if name in ("free", "auto"):
        return "Choix automatique"
    for rx, nice, _ in MARQUES:
        name = re.sub(rf"(?i)^{rx}", nice + " ", name)
    words = re.sub(r"[-_:\s]+", " ", name).strip().split(" ")
    text = " ".join(w.upper() if re.fullmatch(r"(?i)[av]?\d[\w.]*b|v\d.*", w) else w[:1].upper() + w[1:] for w in words)
    return re.sub(r" It$", "", re.sub(r"^Qwen (?=\d)", "Qwen", text)).replace("GPT OSS", "GPT-OSS")


def explication(m):
    """À quoi sert cette IA, en mots simples, pour les bulles « i »."""
    maker = next((who for rx, _, who in MARQUES if re.search(rx, m["id"].lower())), "")
    notes = m["notes"]
    if notes["code"] >= 8.5 and notes["raisonnement"] >= 8.5:
        use = "Parmi les plus puissantes ici : bien pour programmer, réfléchir à un problème difficile ou préparer un projet. Elle peut être plus lente."
    elif notes["rapide"] >= 8:
        use = "Répond très vite : bien pour les questions courantes."
    elif max(notes.values()) >= 8:
        use = "Bon équilibre : questions courantes, textes, code et explications."
    elif notes["rapide"] >= 6.5:
        use = "Plus légère : bien pour les questions simples et les réponses courtes."
    else:
        use = "IA peu connue : essaie-la et garde-la seulement si ses réponses te plaisent."
    return (f"Créée par {maker}. " if maker else "") + use


def modele(mid, label="", context=128_000, options=None):
    """Modèle décrit par son seul nom : ses notes viennent de sa famille."""
    notes = next((n for rx, n in FAMILLES if re.search(rx, mid.lower())), (5, 5, 5, 5))
    if not label:
        label = titre(mid)
    return model(mid, label, context, options=options, **dict(zip(("code", "raisonnement", "general", "rapide"), notes)))


class Connexion:
    id = label = base = ""
    key_name = ""            # variable du fichier .env ; vide = aucun compte
    key_url = ""
    account_name = ""        # second identifiant, s'il est nécessaire dans l'adresse
    account_label = ""
    note = ""                # ce que l'utilisateur doit savoir avant de s'en servir
    quota = ""               # texte affiché
    reuses_data = False      # le fournisseur peut réutiliser les demandes : choisi après les autres
    verified = True          # exploitant connu et gratuité lue chez lui ; sinon affiché « non vérifié »
    manual = False           # coupé tant que l'utilisateur ne l'active pas lui-même
    country = ""
    trainable = False        # vrai seulement si le droit d'entraîner avec les réponses est établi
    per_minute = 0           # demandes par minute (0 = non limité ici)
    per_hour = 0
    per_day = 0
    per_month = 0
    tokens_minute = 0
    tokens_day = 0
    neurons_day = 0          # unité de Cloudflare, commune à tout le compte
    max_output = 0           # longueur maximale d'une réponse (0 = non limitée ici)
    fixed_key = ""           # clé publique d'accès anonyme
    discovers = False        # la liste des IA gratuites change souvent : lue chez le fournisseur
    per_model = True         # quotas comptés par modèle, sinon pour tout le compte
    models = ()

    def url(self, account=""):
        return self.base + "/chat/completions"

    def models_url(self, account=""):
        return self.url(account).replace("/chat/completions", "/models")

    def free(self, row):
        """Une ligne de la liste du fournisseur désigne-t-elle une IA gratuite ? Au moindre prix, la réponse est non."""
        return False

    def discover(self, rows):
        found = []
        for row in rows:
            try:
                mid = str(row["id"])
                if re.fullmatch(r"[\w@.:/+-]{2,150}", mid) and not ECARTES.search(mid) and not priced(row) and self.free(row):
                    found.append({"id": mid, "context": int(row.get("context_length") or row.get("context_window") or 32_000)})
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
        found.sort(key=lambda m: -sum(modele(m["id"])["notes"].values()))
        return found[:8]

    def headers(self, key):
        key = key or self.fixed_key
        return {"Authorization": "Bearer " + key} if key else {}

    def body(self, m, messages, max_tokens, think, json_mode):
        """Renvoie (corps minimal, options). Les options sont retirées si le fournisseur les refuse."""
        core = {"model": m["id"], "messages": messages, "stream": True, "max_tokens": max_tokens,
                "temperature": 0.1 if json_mode else 0.5}
        extra = {"stream_options": {"include_usage": True}, **(m["options"](think) if m["options"] else {})}
        if json_mode:
            extra["response_format"] = {"type": "json_object"}
        return core, extra

    def neurons(self, m, tokens_in, tokens_out):
        return (tokens_in * m["neurones"][0] + tokens_out * m["neurones"][1]) / 1e6 if m["neurones"] else 0.0


def priced(row):
    """Vrai si la ligne affiche un prix non nul, quelle que soit la façon de l'écrire."""
    prices = [row.get(k) for k in ("input_price", "output_price", "prompt_price", "completion_price")]
    for block in (row.get("pricing"), row.get("price")):
        prices += list(block.values()) if isinstance(block, dict) else [block]
    for p in prices:
        if isinstance(p, bool) or p is None or isinstance(p, (dict, list)):
            continue
        try:
            if float(p) != 0:
                return True
        except (TypeError, ValueError):
            continue
    return False
