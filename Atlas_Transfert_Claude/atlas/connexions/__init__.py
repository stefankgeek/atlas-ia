"""Modules de connexion directe aux hébergeurs gratuits. L'ordre est celui de l'écran « IA en ligne »."""
from .autres import AUTRES
from .base import explication, modele
from .cloudflare import Cloudflare
from .groq import Groq
from .nvidia import Nvidia
from .ovh import Ovh
from .zai import Zai

CONNEXIONS = {c.id: c for c in (Ovh(), Groq(), Cloudflare(), Nvidia(), Zai(), *AUTRES)}
