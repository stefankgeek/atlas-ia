# Vie privée et sécurité, en détail

Ce qui reste sur ton PC, ce qui peut en sortir, et ce qui protège.

Retour au [README](../README.md).

- **Local par défaut** : le moteur et l'interface n'écoutent que sur ton PC (`127.0.0.1`), et l'interface est protégée par un jeton de session.
- **Ce qui peut sortir** : une recherche web envoie ta requête à un moteur public. Dans le chat, « Internet » est sur « Automatique » au départ :
  le modèle peut donc lancer une recherche. Choisis « Désactivé » pour une demande privée.
- **Travaux confiés** : Atlas ne sort pas du dossier donné, garde une copie avant chaque changement et ne peut ni changer ses droits, ni sa liste de sites et de logiciels.
  Le texte d'une page, d'un mail ou d'un fichier n'est jamais un ordre pour lui. Un modèle peut quand même se laisser influencer : n'ouvre que les droits utiles.
- **Google, navigateur, logiciels, téléphone** : fermés au départ. Les clés sont chiffrées par Windows sur ce PC et jamais exportées. Atlas n'apprend rien de tes mails.
- **Mini-datacenter** : sa porte réseau est fermée au départ. Un téléphone relié passe par « Mon téléphone » et n'en ouvre pas d'autre. Il reçoit des passages de pages web ; il ne les garde pas. Liaisons chiffrées, un jeton par appareil, aucune adresse d'Internet acceptée. Tes PC peuvent s'envoyer une invitation par Tailscale, qui connaît leur nom et leur adresse mais pas ce qu'ils s'échangent ; rien n'est prêté sans un accord sur le PC invité, et ton IA principale n'est jamais modifiée par une autre machine. Le partage entre PC n'envoie jamais tes discussions ; tes souvenirs, notes et documents ne partent que si tu les coches, vers un PC relié pour toujours. Si tu décoches, plus rien ne part, mais ce qui est déjà copié là-bas y reste. Un appareil qui porte des couches d'une IA voit passer des calculs tirés de tes questions : n'ajoute que des appareils à toi.
- **IA en ligne** : si tu les actives, ta demande, les échanges en ligne de la conversation, les pages web trouvées et, avec ton accord, les fichiers
  joints sont envoyés. Tes souvenirs, tes notes et tes échanges avec le modèle local ne le sont pas. Ta « Direction » ne part que si tu l'autorises.
- **Secrets** : un filtre écarte ce qui ressemble à un mot de passe, une clé, une carte ou un IBAN. Il peut en laisser passer.
- **Code généré** : exécuté dans Docker, sans réseau. Cela réduit les risques sans les supprimer.
- **Clés** : elles restent dans le fichier `.env`, exclu de GitHub. Ne le partage jamais.
- **Réponses** : un modèle peut se tromper, inventer ou oublier une règle. Vérifie ce qui est important.
- **Niveaux « Non censuré » et « Extrême »** : le modèle sans refus se trompe plus souvent et ne prévient pas toujours d'un danger. Il a pour consigne de refuser
  d'aider à causer un tort grave à quelqu'un et tout contenu sexuel impliquant un mineur, mais il peut ne pas la suivre. Il ne sert que dans le chat.
