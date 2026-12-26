"""Vérification des sites HTTPS (v0.47.1).

Windows garde parfois deux certificats d'une même autorité : celui qui se suffit à lui-même, et un ancien signé par une autre autorité, absente du PC.
Avant Python 3.13, un téléchargement échouait quand Python tombait sur l'ancien (« unable to get issuer certificate »), une fois sur deux environ
sur le PC de l'auteur, pour github.com. Un certificat d'autorité que Windows a déjà rangé dans ses magasins suffit donc ici, comme le fait Python 3.13.
Tout le reste est contrôlé comme avant : signature, dates, nom du site. Un site inconnu est toujours refusé.
"""
import ssl


def context(*args, **kwargs):
    """Contexte TLS d'Atlas pour aller sur Internet : celui de Python, avec la règle de Python 3.13."""
    ctx = ssl.create_default_context(*args, **kwargs)
    ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    return ctx


def install():
    """``urllib`` et ``http.client`` passent par ce contexte dans tout Atlas."""
    ssl._create_default_https_context = context


def refused(exc):
    """Vrai si l'erreur vient d'un certificat refusé."""
    return any(isinstance(e, ssl.SSLCertVerificationError) for e in (exc, getattr(exc, "reason", None)))      # seule, ou emballée par urllib
