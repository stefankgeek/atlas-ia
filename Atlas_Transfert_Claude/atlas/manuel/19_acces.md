# Accès d'Atlas : Google, navigateur, logiciels
ouvre: access-open
fenetre: access-dialog

## acces-atlas | Ce qu'Atlas peut utiliser en dehors de lui
montre: [data-group=assistant]
questions: quels accès a atlas ; donner accès à mes comptes ; couper tous les accès ; atlas peut-il changer ses permissions
mots: accès permission compte ouvrir fermer sécurité
voir: relier-google navigateur-atlas logiciels-pc droits-travail
« Accès d'Atlas » réunit Google, le navigateur et les logiciels de ton PC. Tout est fermé au départ.
Pourquoi: Tu vois au même endroit ce qui est ouvert, et tu le fermes d'un clic. Atlas ne peut rien ouvrir lui-même.
Comment: Ouvre « Assistant », puis « Accès d'Atlas ». | Ouvre seulement ce qui te sert. | Pour chaque travail, coche ensuite le droit correspondant.
Exemple: Un site autorisé ici ne sert que si « Utiliser le navigateur d'Atlas » est coché pour le travail.

## relier-google | Relier Gmail, Agenda et Drive
reglages: google-file
montre: #google-connect
questions: relier gmail ; connecter google agenda ; lire mes mails ; accéder à google drive ; fichier json de google ; créer une clé google
mots: google gmail mail agenda calendrier drive compte connexion json
voir: ecrire-google acces-atlas
Atlas peut lire tes mails, ton agenda et tes fichiers Drive quand tu le demandes.
Pourquoi: Google demande une clé à toi pour cela. Elle est gratuite et se crée une seule fois, en dix minutes environ. Atlas la garde chiffrée sur ce PC, et ton mot de passe ne passe jamais par lui.
Comment: Suis les étapes affichées : projet, services, mode « Personnel », client « Application de bureau ». | Donne à Atlas le fichier JSON téléchargé. | Choisis les services, puis « Se connecter à Google ». | La page de Google s'ouvre : accepte. Google peut prévenir que l'application n'est pas vérifiée, car c'est la tienne.
Exemple: Dans le chat : « Quels mails non lus ai-je reçus aujourd'hui ? ».
Conseil: Atlas n'apprend rien de tes mails. « Se déconnecter » efface la clé et la fait annuler par Google.

## ecrire-google | Laisser Atlas écrire un mail ou un rendez-vous
reglages: google-write
questions: atlas peut-il envoyer un mail ; ajouter un rendez-vous ; écrire un brouillon ; créer un fichier dans drive
mots: envoyer mail brouillon rendez-vous agenda écrire google
voir: relier-google droits-travail
Coché, Atlas peut préparer un brouillon, envoyer un mail, ajouter un rendez-vous ou créer un fichier Drive.
Comment: Coche la case, puis reconnecte-toi à Google. | Avant chaque action, Atlas te montre le texte et le destinataire. | Relis, puis autorise ou refuse.
Exemple: « Réponds à Paul que je viens samedi » : tu vois le message avant qu'il parte.
Conseil: Cet accord n'est jamais gardé : il est demandé à chaque fois.

## navigateur-atlas | Le navigateur d'Atlas
reglages: site-name
saisie: site-name=sncf-connect.com
montre: #site-form
questions: atlas peut-il aller sur un site ; autoriser un site ; remplir un formulaire ; le navigateur d'atlas
mots: navigateur site page cliquer formulaire edge chrome web autoriser
voir: acces-atlas droits-travail explorateur-sites
Atlas ouvre une page dans une fenêtre à part, la lit, remplit un champ ou clique, seulement sur les sites de ta liste.
Pourquoi: Certaines informations ne se trouvent qu'en cliquant dans un site.
Comment: Appuie sur « Installer » la première fois (environ 40 Mo ; il se sert d'Edge ou de Chrome, déjà présents). | Écris un site, puis « Autoriser ce site ». | Dans « Confier un travail », coche « Utiliser le navigateur d'Atlas ».
Exemple: « Trouve l'horaire du premier train de samedi pour Lyon », avec sncf-connect.com autorisé.
Conseil: Il ne connaît ni tes comptes ni tes mots de passe. S'il faut te connecter, il te laisse la main dans sa fenêtre. Il demande avant d'acheter, d'envoyer ou de publier.

## logiciels-pc | Laisser Atlas utiliser un logiciel
reglages: pc-on pc-app
montre: #pc-form
questions: atlas peut-il utiliser mes logiciels ; contrôler mon pc ; cliquer à ma place ; autoriser un logiciel
mots: contrôle pc logiciel souris clavier cliquer fenêtre bloc-notes application
voir: acces-atlas droits-travail tout-arreter
Atlas lit le texte et les boutons d'une fenêtre, puis clique et écrit, seulement dans les logiciels de ta liste.
Comment: Appuie sur « Installer » la première fois. | Coche « Permettre à Atlas d'utiliser mes logiciels ». | Choisis un logiciel, puis « Autoriser ce logiciel ». | Dans « Confier un travail », coche « Utiliser mes logiciels ».
Exemple: « Écris la liste des courses dans le Bloc-notes ».
Conseil: Touche la souris ou le clavier et il s'arrête. Les réglages de Windows, les terminaux, les navigateurs et les coffres de mots de passe sont interdits d'office. Un logiciel qui dessine lui-même ses boutons, comme un jeu, ne peut pas être lu. Windows seulement.
