# IA en ligne
ouvre: online-open
fenetre: online-dialog

## enligne-activer | Autoriser ou couper les IA en ligne
reglages: online-enabled
valeur: enligne
questions: activer les ia en ligne ; couper les ia en ligne ; est-ce que mes données partent sur internet ; est-ce payant ; confidentialité
mots: internet gratuit cloud vie privée données envoyées
voir: routeur cle-hebergeur internet-chat
C'est l'interrupteur général. Coupé, aucune demande ne part vers une IA en ligne.
Pourquoi: Ces IA gratuites sont plus puissantes que celle de ton PC, mais ta demande passe par l'ordinateur d'un hébergeur.
Comment: Ouvre « IA en ligne ». | Coche « Autoriser les IA en ligne ». | Dans le chat, choisis « Routeur Atlas » dans le menu « Modèle ».
Exemple: Décoche la case pour tout couper, même une réponse en cours.
Conseil: Tes souvenirs, notes et conversations locales ne partent pas. Évite quand même d'écrire des données privées dans une demande en ligne.

## cle-hebergeur | Ajouter la clé d'un hébergeur gratuit
montre: #online-providers
questions: où mettre ma clé api ; ajouter une clé ; comment avoir une clé gratuite ; connecter groq ; clé refusée
mots: clé api compte hébergeur groq cloudflare nvidia cohere ovh
voir: enligne-activer quotas jeton-github
Une clé est un code qui dit à l'hébergeur que la demande vient de ton compte gratuit.
Comment: Ouvre « IA en ligne », puis déplie « Avec une clé gratuite ». | Appuie sur « Créer une clé » et inscris-toi sur le site de l'hébergeur. | Copie la clé, colle-la dans Atlas, puis appuie sur « Vérifier et enregistrer ».
Exemple: OVHcloud marche sans clé : c'est le plus simple pour essayer.
Conseil: N'enregistre jamais de carte bancaire chez eux. La clé reste sur ton PC, dans le fichier .env.

## routeur | Le Routeur Atlas
montre: #online-models
questions: c'est quoi le routeur ; quelles ia le routeur utilise ; empêcher une ia en ligne
mots: routeur bascule secours choisir ia
voir: enligne-activer modele-chat quotas
Le routeur choisit à ta place une IA en ligne adaptée à ta demande, et change si elle est en panne ou épuisée.
Pourquoi: Tu n'as pas à surveiller les limites de chaque hébergeur. Si aucune ne répond, ton IA locale prend le relais.
Comment: Dans le chat, choisis « Routeur Atlas » dans « Modèle ». | Dans « IA en ligne », décoche les IA qu'il ne doit jamais utiliser.
Exemple: Une question de code part vers une IA forte en code.
Conseil: Si tu choisis une IA précise au lieu du routeur, Atlas ne bascule pas vers une autre.

## quotas | Les limites gratuites
montre: #online-providers
questions: limite atteinte ; quota dépassé ; combien de demandes gratuites ; pourquoi l'ia en ligne ne répond plus
mots: quota limite épuisé attendre gratuit
voir: routeur cle-hebergeur
Chaque hébergeur donne une quantité gratuite par minute, par jour ou par mois. Atlas les compte pour toi.
Comment: Ouvre « IA en ligne » pour voir la limite de chaque hébergeur. | Si une limite est atteinte, attends, ou active un autre hébergeur.
Exemple: Avec 100 demandes par jour chez un hébergeur, le routeur passe au suivant à la 101e.
Conseil: Ces offres changent souvent. « Tester la connexion » dit si l'hébergeur répond encore.

## lecons | Les leçons apprises en ligne
reglages: online-learn
questions: atlas apprend des ia en ligne ; supprimer une leçon ; à quoi servent les leçons
mots: leçon apprendre réponse gardée
voir: entrainer-memoire professeur-seance
Cochée, cette option garde les réponses des IA en ligne sur ton PC pour les relire plus tard, même sans Internet.
Pourquoi: Ton IA locale profite de ce que les plus grandes ont déjà répondu.
Comment: Ouvre « IA en ligne », partie « Leçons apprises ». | Coche ou décoche la case. | Lis ou supprime chaque leçon dans la liste.
Exemple: Une mauvaise réponse a été gardée ? Appuie sur « Supprimer » à côté d'elle.
Conseil: Effacer une leçon ne la retire pas d'un modèle déjà entraîné avec elle.
