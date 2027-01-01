# Historique des versions d'Atlas

Les nouveautés de chaque version, de la plus récente à la plus ancienne. Pour découvrir ou installer Atlas,
lis plutôt le [README](README.md) et le [guide d'installation](GUIDE_INSTALLATION.md).

Chaque section décrit Atlas **au moment de sa version** : les plus anciennes (installation à la main,
nombre de langages, fonctions « à développer ») ne correspondent plus toujours à la version actuelle.

## Prochaine version (pas encore publiée)

- **Programmes ESP32** : ils sont de nouveau traduits. Atlas n'installe pas la bibliothèque de domotique Matter, mais la demandait encore à la fin de la traduction. Rien à réinstaller.
- **Le bon coupable** : s'il manque un fichier dans les outils, Atlas ne dit plus « Programme à corriger ». Il dit que le programme n'est pas en cause et propose de réinstaller les outils.
- **Nom déjà pris** : une fonction qui porte le nom d'une fonction des outils est expliquée en français.

## Nouveau v0.89.0 : Atlas s'ajoute des fonctions à ta demande

- **Dans la discussion** : « ajoute un minuteur à Atlas » montre un petit plan et un bouton « Commencer ». Rien ne démarre avant.
- **Un module à part** : l'IA du PC écrit une page autonome, rangée avec les données. Elle tourne dans un cadre isolé, sans Internet, sans tes fichiers et sans le jeton d'Atlas.
- **Essai automatique** : Atlas l'ouvre dans un cadre caché, remplit ses champs et appuie sur ses boutons. Une erreur, un champ jamais lu, un bouton relié à rien ou une boucle sans fin revient à l'IA, trois essais au plus.
- **« Mes ajouts »** : essayer, installer, ouvrir, changer, version d'avant, éteindre, supprimer. Les ajouts allumés sont dans le menu « Assistant ».
- **Exemples gardés** : un ajout installé sert de modèle au suivant qui lui ressemble.
- **Le programme lui-même** : une demande qui touche à l'écran d'Atlas part sur une copie, avec tous les tests. S'ils échouent, Atlas corrige, deux fois au plus.
- **Après une mise à jour** : les changements du programme qu'elle a remplacés sont reportés seuls dans une copie neuve, puis testés. Un conflit est annoncé.
- **Une fiche pour toutes les IA** : chacune reçoit la liste de ce qu'Atlas sait faire. Si elle nie une de ces fonctions, « Correction d'Atlas » l'écrit sous la réponse.
- **Questions sur lui-même** : « peux-tu t'auto-évoluer ? » ou « peux-tu te coder ? » reçoivent l'état réel d'Atlas.
- **Pause pendant un apprentissage** : une réponse d'IA coupée par la pause ou l'arrêt n'est plus gardée. La page est relue à la reprise.

Limites : l'essai automatique trouve les pannes, pas tous les mauvais calculs. Une petite IA peut échouer. L'essai demande que la fenêtre d'Atlas soit ouverte. Un ajout n'a accès ni à Internet, ni aux fichiers.

Code : `atlas/ajouts.py`, `atlas/capacites.py`, `atlas/programme.py`, `atlas/static/ajouts.js`. Tests : `tests/test_ajouts.py`, `tests/test_capacites.py`, `tests/test_programme.py`, `outils/essai_ajouts.py`. Mode d'emploi : fiches « Demander une nouvelle fonction à Atlas », « Ouvrir, changer ou enlever un ajout » et « Une IA dit « je ne peux pas » alors qu'Atlas sait le faire ».

## Nouveau v0.88.0 : tes fichiers lus en entier, dans tous les formats

- **Lecture complète** : un fichier trop long pour l'IA est lu partie par partie, jusqu'à la fin. Atlas montre la partie en cours et le temps restant. Arrêtée, la lecture reprend où elle en était. Pour une question précise, il cherche dans tout le fichier et donne seulement les bons passages.
- **Plus de coupure** : les limites de caractères, de pages, de lignes et de pages scannées sont retirées. Une page web dont tu donnes l'adresse est lue en entier aussi.
- **Tous les formats** : e-mails (.eml, .msg, .mbox), bases SQLite, PLIST, paroles des sons et des vidéos, archives dans une archive. Un fichier mal nommé est reconnu à son contenu. D'un format inconnu, Atlas garde les textes lisibles et dit ce qu'il n'a pas compris.
- **« Taille des fichiers »**, dans « Configuration » : fichiers, dossiers et import dans la mémoire, avec « Sans limite ». Départ : 200 Mo par fichier, 1 000 Mo et 10 000 fichiers par dossier, 100 Mo pour la mémoire. Les gros fichiers partent en morceaux.
- **« Tout reprendre en entier »**, dans « Mémoire locale » : un seul bouton refait les documents et leurs fiches, les sites appris, l'apprentissage web et l'index, puis trie les doublons. Un aperçu donne les nombres et le temps estimé, avec des cases pour choisir. Pause, suite après une fermeture, et liste finale de ce qui n'a pas pu être relu. Rien n'est vidé avant d'être remplacé, et ce qui est corrigé à la main reste.
- **Pages web entières** : « Apprendre un site », la veille, la collecte et l'explorateur lisent et gardent toute la page, et non plus ses premiers caractères. Jusqu'à 50 000 pages par site.
- **Tri des doublons** : deux textes presque identiques, comparés mot pour mot et sans IA. Le plus complet reste, l'autre est mis de côté. « Annuler le tri » le remet.
- **Index aussitôt** : une fiche créée pendant la reprise part à l'index en quelques secondes, sans attendre la fin.
- **Index complet** : chaque texte est indexé du début à la fin, et non plus sur trois passages.
- **« Mes PC reliés aident »** : les PC du Mini-datacenter écrivent une partie des fiches. Décoché au départ, jamais un téléphone ni un service en ligne.

Limites : un fichier chiffré ou abîmé ne donne parfois aucun texte. Dans un dossier ou une archive, les scans, les images et les sons ne sont pas lus. Une IA en ligne reçoit des passages, pas tout le fichier. L'IA prend des notes sur chaque partie : un petit détail peut lui échapper. Un document importé à la main, et coupé par une ancienne version, est à importer de nouveau. Une page disparue d'Internet garde son ancien texte. Le temps affiché avant une reprise est une estimation. Un long texte demande plus de travail à l'IA qu'avant.

Code : `atlas/lecture.py`, `atlas/formats.py`, `atlas/tailles.py`, `atlas/files.py`, `atlas/sens.py`, `atlas/apprendre_pc.py`, `atlas/reprise_totale.py`, `atlas/site_web.py`, `atlas/explorer.py`. Tests : `tests/test_reprise_totale.py`, `tests/test_lecture.py`, `tests/test_formats.py`, `tests/test_tailles.py`. Mode d'emploi : fiches « Faire lire un long fichier en entier », « Choisir la taille des fichiers acceptés » et « Tout reprendre en entier, en un clic ».

## Nouveau v0.87.0 : des réseaux, des skills et un programme qui évoluent mieux

- **Familles d'architectures** : la recherche de réseaux range ensemble ceux qui se ressemblent. Une idée neuve est protégée deux générations, une famille sans progrès laisse sa place. À l'essai : une case la met en marche, elle est coupée au départ.
- **Croisements** : un réseau peut avoir deux parents. Il lit le texte comme l'un et raisonne comme l'autre.
- **Croissance confirmée** : un réseau agrandi est entraîné trois fois. Il n'est gardé que s'il tient au moins deux fois sur trois.
- **Variantes d'un skill** : chaque essai d'amélioration est gardé, même moyen, et peut servir de départ au suivant. À partir de quatre tests, un sur quatre est mis de côté : l'IA qui écrit ne le voit jamais, et il vérifie que la fiche a vraiment progressé.
- **« Préparer une correction »**, dans « Journaux » : pour un bug d'Atlas, l'agent cherche la cause dans une copie du programme, la corrige, et tous les tests sont lancés. Rien ne s'installe sans toi.
- **Atlas Neural Live** : les familles, les croisements, les variantes et les corrections ont leur point. Une correction prête à relire porte un halo orange.

Mesure : 60 comparaisons à budget égal (5 exercices, 12 départs). La recherche par familles obtient 52,2 % de bonnes réponses sur des questions jamais vues, l'ancienne 50,8 %. L'écart va de −1,4 à +4,3 points (intervalle à 90 %) : le gain n'est pas prouvé. La règle était fixée avant la mesure : sans gain sûr, pas de mise en marche automatique.

Limites : ces petits réseaux apprennent des exercices courts, ils ne rendent pas les réponses de la discussion meilleures. Une petite IA locale peut ne pas trouver la cause d'une panne : la copie est alors marquée « Pas réussie ».

Idées reprises, sans code copié : [neat-python](https://github.com/CodeReclaimers/neat-python) pour les familles et les croisements, [Darwin Gödel Machine](https://github.com/jennyzzt/dgm) pour les variantes gardées et le choix du départ.

Code : `atlas/evolutive/familles.py`, `atlas/evolutive/anre.py`, `atlas/evolutive/dnge.py`, `atlas/variantes.py`, `atlas/skill_evolution.py`, `atlas/programme.py`, `atlas/journaux.py`, `atlas/neural_live/carte.py`. Tests : `tests/test_familles.py`, `tests/test_evolutive.py`, `tests/test_skill_evolution.py`, `tests/test_programme.py`, `tests/test_neural_live.py`. Mode d'emploi : fiches « Les familles d'architectures et les croisements », « Les variantes d'un skill » et « Faire corriger une panne par Atlas ».

## Nouveau v0.86.0 : les journaux d'Atlas, et une 3D qui ne bloque plus la fenêtre

- **« Journaux »**, dans « Paramètres » : quatre journaux sur une page, avec recherche, période et fichier à enregistrer.
- **Erreurs et bugs** : ce qui a raté, combien de fois, et depuis quand. « Nouvelle », « Revenue », « Ancienne » ou « Réglée » : une vieille erreur ne passe plus pour une nouvelle. Un rapport se copie en un clic.
- **Évolution** : fiches, corrections, skills, examens, entraînements, réseaux et changements de version.
- **Activité** : travaux terminés, arrêtés ou ratés, avec leur durée, et actions sur les fichiers.
- **Discussions** : une note par réponse, avec l'IA utilisée, les souvenirs relus et les sites consultés.
- **Résumé du jour** en haut de la page, et un compteur des erreurs à regarder dans le menu.
- **Nettoyage automatique** : 90 jours au départ, 30 jours ou un an au choix. Ni discussion, ni fiche, ni réseau n'est effacé.
- **La 3D ne bloque plus la fenêtre** : si la carte graphique peine, le dessin s'allège tout seul, et c'est écrit dessous. La qualité choisie est gardée au prochain démarrage.
- **Une fenêtre figée laisse une trace**, avec l'état de la 3D.

Limites : les erreurs sont notées à partir de cette version. Les réponses plus anciennes portent la date de leur discussion. Un arrêt brutal de Windows ou d'Atlas peut ne laisser aucune ligne. Les journaux ne sont pas dans la page du téléphone.

Code : `atlas/journaux.py`, `atlas/static/journaux.js`, `atlas/pouls.py`, `atlas/static/pouls.js`, `atlas/static/neural.js`. Tests : `tests/test_journaux.py`, `tests/test_pouls.py`, `tests/test_interface.py`. Mode d'emploi : fiches « Journaux », « Le journal des erreurs et des bugs » et « Atlas Neural Live ».
## Nouveau v0.85.1 : corrections après un contrôle complet

- **L'IA se prépare de nouveau pendant que tu écris** : une erreur l'en empêchait depuis la 0.81.
- **« Qui fait quoi »** : l'aide « i » de « Choix automatique » montre son texte, plus celui des IA en ligne.
- **Mini-datacenter** : Atlas ne dit plus qu'il est immobile ou arrêté pendant qu'il entraîne des réseaux. Il lisait le message d'un ancien essai.
- **Calcul réparti** : une IA qui sert à l'index de la mémoire est refusée tout de suite, avec la raison.
- **Installeur** : la place qu'il faut et la place libre sont écrites sous les cases, avec un avertissement s'il en manque. WebView2, qui affiche la fenêtre d'Atlas, est installé s'il manque, après contrôle de la signature de Microsoft.
- **Guide d'installation, README et captures** remis à jour.
- **Avant chaque version**, un contrôle automatique cherche les noms oubliés et les clés en double.

Limites : les tailles de l'installeur sont arrondies ; il regarde seulement le disque où Atlas s'installe.

Code : `atlas/plus.py`, `atlas/static/app.js`, `installeur/atlas.iss`. Tests : `tests/test_routes.py`, `tests/test_guide.py`, `outils/test_desinstallation.py`, `.github/workflows/release.yml`.
## Nouveau v0.85.0 : tous les essais, avec leurs neurones

- **La partie verte montre tous les essais** : avec la qualité « Maximale », chaque essai non retenu et chaque ancien réseau est dessiné avec ses neurones, un point pour un neurone. Avant, Neural Live montrait les 24 derniers, en un seul point chacun.
- **Leur total est écrit à part sous le dessin** : « Essais ». Ils ne sont pas mélangés aux « Neurones d'Atlas », ceux des réseaux qui servent vraiment.
- **Le cœur doré ne change pas** : ses neurones ont leur propre part, les essais ne leur prennent aucun point.

Limites : dans les autres qualités, la 3D montre les 24 derniers essais, avec une partie de leurs neurones. En « Maximale », 3 000 essais au plus ; au-delà de 300 000 neurones d'essais, un point en représente plusieurs. Beaucoup d'essais ralentissent un petit PC.

Code : `atlas/neural_live/carte.py`, `atlas/static/neural.js`. Tests : `tests/test_neural_live.py`, `tests/test_neural_branches.py`, `outils/essai_3d.py`. Mode d'emploi : fiche « Atlas Neural Live ».
## Nouveau v0.84.0 : toute la mémoire en 3D

- **Un point par élément réel** : avec la qualité « Maximale », Neural Live dessine chaque fiche, note, document, souvenir, message et mot du lexique. Avant, il montrait les plus récents.
- **Le total est écrit sous le dessin**, à côté de celui des neurones.
- **Le lexique est en fuchsia** : son rose ressemblait trop au violet de la mémoire.

Limites : les éléments récents se cliquent un par un ; les autres sont dessinés en nuage autour de leur catégorie. Au-delà de 300 000 éléments, ou sans carte graphique, un point en représente plusieurs. Aucun titre ni texte n'est lu pour les dessiner.

Code : `atlas/neural_live/carte.py`, `atlas/neural_live/branches.py`, `atlas/static/neural.js`. Tests : `tests/test_neural_branches.py`. Mode d'emploi : fiches « Atlas Neural Live » et « lire les couleurs et le chemin d'une réponse ».
## Nouveau v0.83.0 : Atlas sait ce qu'il fait

- **« Que fais-tu en ce moment ? »** : Atlas lit son état réel et répond tout de suite, sans IA qui devine. Travaux en cours, avancement, temps restant quand il se mesure, appareils connectés.
- **« Qu'as-tu fait aujourd'hui ? »** : ce qui est terminé, réparé, arrêté ou raté, et pourquoi. Aussi pour hier, cette nuit ou cette semaine.
- **« Pourquoi ça n'avance pas ? »** : la raison de chaque attente. S'il ne la connaît pas, il le dit.
- **Ses propres réseaux** : trois nouveaux petits réseaux apprennent de ce journal à prévoir la durée d'un travail, s'il va avancer, et si une question parle de lui. Une prévision est toujours annoncée comme une estimation.
- **Des réseaux reliés entre eux** : un réflexe peut écouter la réponse d'un autre. La liaison est un essai comme un autre, gardé seulement s'il réussit l'examen. Elle se voit dans Neural Live.
- **Il te prévient** : appareil parti en plein travail, travail raté ou figé, réparation faite. Une case coupe ces avis.
- **Il se répare** : moteur arrêté, étape figée, relecture en pause sur une erreur, téléchargement échoué. Il commence par ce qui a déjà marché, vérifie, et s'arrête après trois essais. Une case le coupe.
- **À l'écran** : tout est en haut de « Activité en direct », et la Conscience a son point dans le cœur d'Atlas en 3D.

Limites : un réseau demande environ 60 exemples avant son premier essai, et peut ne jamais battre la méthode simple. Un échec est annoncé seulement si le travail l'a signalé. Atlas ne répare que ces quatre pannes.

Code : `atlas/conscience.py`, `atlas/reflexes.py`, `atlas/static/conscience.js`. Tests : `tests/test_conscience.py`. Mode d'emploi : fiche « Demander à Atlas ce qu'il fait ».

## Nouveau v0.82.0 : le mode « Intensif »

- **Des appareils qui ne s'attendent plus** : dans « Mini-datacenter », le mode « Intensif » donne à chaque appareil un nouveau travail dès qu'il a fini. Coupé au départ.
- **Des réseaux à la taille de chacun** : petits pour un téléphone, moyens pour un PC, grands pour une carte graphique. Celle de tes autres PC travaille si PyTorch la reconnaît.
- **Du travail utile** : tes autres PC relisent aussi tes fiches et préparent l'index, seulement pour les types de contenu que tu partages déjà avec eux.
- **Bouger la souris n'arrête rien** : pour chaque machine, choisis « Intelligent », « Toujours à fond » ou « Attendre que je parte ». « Intelligent » baisse sa part quand un jeu ou un gros logiciel en a besoin, puis remonte.
- **Téléphone branché** : plusieurs réseaux à la fois. Il en fait moins quand sa vitesse chute, signe qu'il chauffe.
- **Corrigé** : le curseur de puissance s'applique dès le travail suivant. Avant, les entraînements gardaient le nombre de cœurs choisi au démarrage.

Limites : ce PC garde sa puissance pour répondre. La carte graphique d'un appareil sans Atlas n'est pas utilisée. Plus de calcul veut dire plus d'électricité et de chaleur, sans accélérer le chat.

Code : `atlas/parc/appareil.py`, `atlas/parc/apprentissage.py`, `atlas/parc/__init__.py`, `atlas/relecture.py`, `atlas/sens.py`, `atlas/skill_index.py`, `atlas/static/telephone-calcul.js`. Tests : `tests/test_intensif.py`. Mode d'emploi : fiche « Faire travailler tes appareils à fond ».

## Nouveau v0.81.0 : Atlas trace ses propres routes

- **Où passe le temps** : sous chaque réponse, le détail donne la durée des étapes avant l'écriture (recherches, décision Internet, chargement, lecture). « Réflexes » montre la durée habituelle de chacune.
- **Routes d'Atlas** : Atlas repère son étape la plus longue et essaie un chemin plus court. Il compare les deux, garde la route si elle fait gagner au moins 15 %, l'annule sinon ou si les réponses sont plus souvent à côté. Une route gardée continue d'être surveillée.
- **Cinq sortes de routes** : charger l'IA dès que tu écris, garder le début de la discussion pareil pour que l'IA en relise moins, chercher en mémoire pendant le choix des skills, un petit réseau qui sait quand Internet est inutile, et les réponses que tu choisis de garder.
- **« Garder cette réponse »** : la même question redonne la même réponse, tout de suite, pendant 30 jours. « Régénérer » l'oublie.
- **Dans Neural Live** : les routes sont en jaune citron. Clique sur l'une d'elles pour lire le temps gagné.
- **Tu gardes la main** : une case coupe toutes les routes, un bouton coupe chacune, « Tout oublier » efface tout. Les routes ne touchent ni aux protections, ni aux autorisations. Atlas n'enregistre que des durées et des empreintes, jamais le texte de tes questions.
- **Corrigé** : les réflexes ne pouvaient pas s'entraîner, à cause d'une erreur au moment de l'annoncer.

Limites : le gain dépend de ton PC et de tes discussions. Il faut plusieurs réponses avant qu'une route s'ouvre, puis une douzaine pour la juger.

Code : `atlas/routes.py`, `atlas/reflexes.py`. Tests : `tests/test_routes.py`.

## Nouveau v0.80.2 : les neurones d'Atlas reviennent dans la 3D

- **Neurones disparus, réparé** : quand l'intelligence évolutive était mise en pause au mauvais instant, sa base restait verrouillée jusqu'à la reprise. Pendant une longue relecture de la mémoire, cela durait des heures : plus de neurones dans Neural Live, et un Laboratoire IA qui ne répondait plus. Atlas attend maintenant que la base soit libre avant de la mettre en pause.
- **Reprise plus rapide** : sous Windows, une longue pause demandait autant de reprises que de demandes de pause. Une seule suffit maintenant.
- **Bouton « Neurones »** : il ouvre toujours son cadre. Si les réseaux ne peuvent pas être lus, le cadre écrit pourquoi, et les derniers connus restent dessinés.
- **Fiches mieux visibles** : dans la branche « Mémoire », celles qui attendent l'index étaient presque invisibles. Elles sont deux fois plus claires, et restent dessinées si la mémoire est occupée un instant.
- **Un réseau abîmé n'en cache plus d'autres.**
- **Réglage « Skills » retiré de la 3D** : « Qualité » suffit. Double-clique un thème pour en voir plus.

Code : `atlas/evolutive/guardian.py`, `atlas/neural_live/carte.py`, `atlas/static/neural.js`. Tests : `tests/test_evolutive.py`, `tests/test_neural_live.py`, `tests/test_neural_branches.py`. Mode d'emploi : fiche « Atlas Neural Live ».

## Nouveau v0.80.1 : la 3D montre la réalité, les plugins dans une seule fenêtre, « Discuter » répond

- **Un point pour un neurone** : avec la qualité « Maximale », Neural Live dessine tous les neurones des réseaux créés par Atlas, ici et sur les PC qui les partagent. Avant, au-delà de 12 000, un point en représentait plusieurs. Le total est écrit sous le dessin.
- **La 3D de tes autres PC, corrigée** : un PC portable, ou un PC fixe avec un onduleur, n'avait pas ses neurones, sa mémoire et ses skills.
- **« 3D vide » expliqué** : dans « Ressources », le bloc du PC dit pourquoi rien n'arrive et quoi faire. Le plus souvent, il faut répondre à la question du partage sur les deux PC.
- **Plugins sans onglets** : la fenêtre montre tout de suite la liste complète, avec la recherche. Les plugins installés sont en haut, et ceux qu'Atlas a vraiment essayés ouvrent la liste.
- **« Discuter », dans le menu « Assistant »** : le bouton semblait mort quand la conversation était déjà à l'écran. Il replie maintenant le menu, descend en bas de la conversation et encadre un instant la zone de texte.
- **« Discuter avec lui », sur un agent que tu viens d'ajouter** : avec plus de 200 agents allumés, il pouvait ne rien choisir, sans le dire. Tous les agents allumés sont maintenant dans la liste, et un agent éteint est signalé.

Limites : au-delà de 300 000 neurones, ou sans carte graphique, un point en représente plusieurs. Une grande IA de chat garde ses couches et ses experts : ses neurones sont trop nombreux pour être dessinés un par un. Les autres PC peuvent rester en 0.78 ou plus.

Code : `atlas/neural_live/carte.py`, `atlas/parc/echange.py`, `atlas/static/neural.js`, `atlas/static/plugins.js`. Tests : `tests/test_partage.py`, `tests/test_neural_branches.py`, `tests/test_plugins.py`, `tests/test_discuter.py`. Mode d'emploi : fiches « Atlas Neural Live » et « voir tes autres PC en 3D ».

## Nouveau v0.80.0 : Mes fiches

- **Tes propres fiches de savoir-faire** : « Apprentissage », puis « Mes fiches ». Un sujet, quand s'en servir, les étapes, ce qu'il faut éviter et comment vérifier.
- **Trois façons d'en ajouter** : remplir les cases, laisser ton IA locale ranger tes explications, ou copier un prompt pour une autre IA et coller sa réponse. Des fichiers aussi, avec une ou plusieurs fiches chacun.
- **Utilisées tout de suite** : une fiche est retrouvée dès la question suivante, citée sous la réponse, gardée dans les sauvegardes et visible dans Neural Live. Elle passe parmi les premières dans l'index.
- **Doublons signalés** : une fiche semblable n'est pas ajoutée sans ton accord.
- **« À vérifier »** : une fiche venue d'ailleurs garde cette marque jusqu'à ta validation. Atlas le dit à l'IA et ne s'entraîne pas dessus.
- **Modifier, éteindre, supprimer** : trois boutons sur chaque fiche.

Limites : une IA qui rédige peut se tromper, relis avant d'enregistrer. Tes fiches ne partent pas dans le partage entre PC.

Code : `atlas/fiches.py`, `atlas/static/fiches.js`. Tests : `tests/test_fiches.py`.

## Nouveau v0.79.1 : Premiers pas et aides

- **La mémoire est vide au départ** : le guide le dit dès la première étape, et montre comment la remplir : documents, sites, Internet, bibliothèques, corrections.
- **Une dernière page plus courte** : quatre thèmes à ouvrir, avec l'accès au PC, « Voir l'écran », les plugins et la 3D.
- **Tous les « i » répondent** : six ne montraient rien (Protections, Journal des actions, Extrême, atelier des pages, composants de KiCad, partage entre PC). Lire un « i » ne referme plus son bloc.
- **Neuf « i » de plus** : Diagnostics & modèles, contexte, Mémoire personnelle, Studio, Projet et sa mémoire, Rig GPU, Cluster intelligent, Intelligence évolutive. Les champs et boutons de ces écrans, d'« Accès d'Atlas », de « Plugins » et de « Mes autres PC » ont une infobulle.
- **Corrigé** : « Partager », en haut du chat, ouvrait la fenêtre de partage entre deux PC au lieu de l'aperçu de la conversation.

Code : `atlas/static/app.js`, `atlas/static/index.html`, `atlas/static/agent.js`. Tests : `tests/test_guide.py`, `outils/essai_aides.js` (vrai clic sur chaque « i »).

## Nouveau v0.79.0 : les plugins

- **Une page « Plugins »** : tes plugins d'un côté, le catalogue de l'autre. Plus de 400 plugins dans 25 domaines, de Claude, Cowork, OpenAI et d'une sélection d'Atlas.
- **Une recherche en français** : même quand la fiche est en anglais. Ton IA locale traduit une fiche si tu le demandes ; noms, commandes et chemins restent d'origine.
- **Tes propres plugins** : un `.zip`, un dossier du PC ou du NAS, ou GitHub, au format Claude ou Codex. Indexés tout de suite, éteints au départ.
- **Le bon plugin au bon moment** : Atlas choisit celui qui sert ta demande, ou propose celui qui manque. Un refus vaut pour la discussion.
- **Tu vois ce qui a servi** : le plugin, sa version, ses actions et leurs résultats restent sous la réponse.
- **Un savoir-faire** : quand tu confirmes la réussite, Atlas garde la méthode, sans tes clés ni ton texte. Tes avis entraînent un quatrième réflexe.
- **Plus sûr** : versions fixées, empreintes contrôlées, essai avant de servir, retour en arrière. Un connecteur ne démarre que s'il est utile, et ses clés sont dans le coffre.
- **En 3D** : chaque plugin a son point dans Neural Live. Il ne s'anime que pour un vrai travail.

Limites : un plugin tourne avec tes droits. Seuls ceux marqués « vérifié » ont été essayés avec Atlas. Certains ne peuvent pas être installés par Atlas, et la fiche dit pourquoi. Atlas ne devine pas qu'un résultat est bon : c'est toi qui le confirmes.

Code : `atlas/plugins.py`, `atlas/plugin_sources.py`, `atlas/plugin_outils.py`, `atlas/plugin_choix.py`, `atlas/mcp.py`, `atlas/static/plugins.js`. Tests : `tests/test_plugins.py`, `outils/essai_plugins.py`. Mode d'emploi : fiches « Les plugins d'Atlas » et suivantes.

## Nouveau v0.78.0 : la grande mise à jour de la 3D

- **Les branches se poussent** : une branche qui grossit écarte doucement celles qu'elle touche, puis tout s'arrête. Quand elle rétrécit, chacune revient à sa place.
- **Le disque travaille sous tes yeux** : des boules circulent entre le disque, les bases de données et les programmes pendant l'index, la relecture et les enregistrements.
- **Le cœur d'Atlas en doré** : son IA et ses propres neurones, au centre. Un neurone né depuis moins de 24 heures clignote. L'orange reste aux autres IA.
- **Le chemin de la réponse** : les skills et les fiches donnés à l'IA s'allument l'un après l'autre. La liste est à droite, et « Voir le titre » le lit seulement si tu le demandes.
- **L'index et le lexique** : une fiche pâle n'est pas encore indexée. Les mots liés forment une branche rose, dont les traits s'allument pendant une recherche.
- **Plus de skills** : environ 600 au départ, avec un réglage « Skills » de 300 à 2 000.
- **Anneau orange ou rouge** : un travail attend, ou il est bloqué. La raison est dans sa fiche.
- **Tes autres PC** : chacun a sa propre 3D à côté du tien, grise s'il est éteint. Le cadre « Ressources » a un bloc par PC, et un clic y emmène.

Limites : un autre PC n'envoie que des nombres et des noms de thèmes, pour les types qu'il partage ; il lui faut aussi la 0.78. Windows donne le débit de chaque programme sans dire quel disque : Atlas le relie au disque de ses fichiers. Le chemin montre ce que l'IA a reçu, pas ce qu'elle en a retenu ; il n'existe pas pour une IA en ligne.

Code : `atlas/neural_live/branches.py`, `atlas/neural_live/carte.py`, `atlas/static/neural.js`, `atlas/parc/echange.py`. Tests : `tests/test_neural_branches.py`, `tests/test_partage.py`. Mode d'emploi : fiches « Atlas Neural Live », « lire les couleurs et le chemin d'une réponse » et « voir tes autres PC en 3D ».

## Nouveau v0.77.0 : voir l'écran, jouer, et travailler sur tes autres PC

- **Voir l'écran** : pour un logiciel qui dessine lui-même ses boutons, une IA locale regarde l'image de la fenêtre. Atlas agrandit l'endroit visé, le contrôle, puis clique, glisse, fait défiler ou tape. Coupé au départ.
- **Tous mes logiciels d'un coup** : un seul interrupteur, sans les logiciels interdits d'office. L'Explorateur et les éditeurs de code s'ajoutent un par un.
- **Jeux vidéo** : un logiciel marqué « Jeu » reçoit des touches tenues, et Atlas peut jouer image par image. Un message prévient du risque de bannissement des jeux en ligne. Aucune protection contre la triche n'est contournée.
- **Travail sur un autre PC** : le but part par la liaison chiffrée, et l'Atlas de là-bas travaille avec ses propres accès et protections. À permettre sur chaque PC. Les demandes d'accord s'affichent sur le PC qui a confié le travail.
- **Corrigé** : un numéro de bouton périmé arrêtait tout le travail ; Atlas relit maintenant la fenêtre et continue. L'aide disait que bouger la souris arrête Atlas : c'est la touche Échap, tenue une demi-seconde.

Limites : la visée à l'image dépend de l'IA qui voit, et reste plus lente et moins sûre que la lecture directe. Atlas renonce s'il n'est pas certain. Il ne suit pas un jeu rapide. À distance, il n'y a ni commandes, ni Google, ni connecteurs, ni image de l'autre écran.

Code : `atlas/ecran.py`, `atlas/pc.py`, `atlas/parc/travaux.py`, `atlas/static/distance.js`. Tests : `tests/test_ecran.py`, `tests/test_travaux.py`. Mode d'emploi : fiches « Laisser Atlas voir l'écran », « Laisser Atlas jouer à un jeu vidéo » et « Confier un travail à ton autre PC ».

## Nouveau v0.76.0 : accès total au PC

- **« Accès total »** dans « Accès d'Atlas » : tous les disques d'un coup, ou un disque, un dossier, un partage du réseau. Fermé au départ, et « Tout fermer » coupe tout de suite.
- **Cinq protections, un interrupteur chacune** : Windows et les programmes, secrets, accord avant de déplacer ou modifier, accord avant de supprimer, Internet coupé pendant un travail large. Une protection se coupe pour toujours ou pour un seul travail.
- **Apprendre un disque** : lecture en fond avec barre, pause et reprise, sans doublon, puis une fiche par document. « Oublier » retire ce qui vient d'un lieu.
- **Ranger un dossier** : Atlas propose, tu décoches, tu valides, tu peux annuler. Les fichiers identiques sont mis à part, jamais supprimés.
- **« À blanc »** : un travail montre ce qu'il ferait sans changer un fichier.
- **Journal des actions** : ce qu'Atlas a lu, écrit et déplacé, avec « Annuler ».

Limites : un travail porte sur un seul lieu à la fois. Les commandes sont coupées sur un lieu large, car un programme lancé ne suivrait aucune protection. Les secrets sont reconnus au nom et à la forme du texte : ce n'est pas infaillible. Un dossier précis garde ses règles d'avant. Les tâches programmées restent limitées à un dossier précis.

Code : `atlas/acces_pc.py`, `atlas/apprendre_pc.py`, `atlas/journal_pc.py`, `atlas/agent.py`, `atlas/static/acces.js`. Tests : `tests/test_acces_pc.py`. Mode d'emploi : fiche « Donner à Atlas l'accès total au PC ».

## Nouveau v0.75.2 : les transferts du processeur et de la carte graphique en 3D

- **Le processeur est relié** aux programmes d'Atlas qui s'en servent, à la mémoire vive et à la carte graphique. Avant, il n'avait que ses cœurs.
- **Des boules de transfert** circulent sur ces liaisons, sur celles de la carte graphique avec ses moteurs, sa mémoire vidéo et les programmes. Plus le travail mesuré est fort, plus elles sont nombreuses et rapides. Au repos, aucune.
- **« Transferts en cours »** : clique le processeur, la carte ou un programme pour lire la mesure de chaque liaison.

Limites : Windows ne compte pas ces transferts un par un. Une boule n'est donc pas un paquet précis, et son sens n'est pas mesuré. Entre le processeur et la carte, les boules suivent le moteur « Copy » de la carte : sans cette mesure, le trait reste sans boule.

Code : `atlas/neural_live/carte.py`, `atlas/static/neural.js`. Tests : `tests/test_neural_live.py`. Mode d'emploi : fiche « Atlas Neural Live ».

## Nouveau v0.75.1 : relecture et index visibles, sans bloquer le PC

### Tu vois ce qui se passe

- **État et barre** pour « Faire relire » et pour l'index : dans leur écran, en haut du chat, et une fois par minute dans la fenêtre noire.
- **« Tout arrêter » actif ?** Atlas le dit et propose « Reprendre », au lieu de refuser sans explication visible.
- **« Créer l'index »** est expliqué : un seul bouton, aucune recherche à faire. L'essai de recherche est rangé à part, facultatif.
- **Coup d'œil avant de lancer** : si la mémoire vive ou le disque est presque plein, Atlas prévient. Le travail démarre quand même.

### La mémoire vive

- **Windows** : l'IA n'est plus gardée en double en mémoire vive quand une carte graphique la fait tourner (`use_mmap` coupé pour Ollama et llama.cpp).
- **Mémoire presque pleine** : le travail de fond attend, l'IA est retirée, puis tout reprend seul. « Tout arrêter » reste le dernier recours, et la chaleur arrête toujours tout.

### L'index

- **Une fiche créée ou modifiée** est indexée en quelques secondes. Pendant un gros index, les autres travaux de fond attendent, puis repartent.
- **Reprise après une fermeture** : l'index et la relecture repartent vraiment seuls. Avant, leur minuterie n'était jamais lancée.
- **Relecture et index** ne tournent jamais ensemble.
- **Textes en double** : calculés une seule fois.
- **Sauvegarde** : l'index et le lexique vont dans la sauvegarde portable et dans l'export. À la reprise, Atlas ne calcule que ce qui manque, et garde tes corrections du lexique.

Limites : la place gagnée en mémoire vive n'est pas encore mesurée sur un vrai PC Windows. Le premier chargement de l'IA peut être plus long.

Code : `atlas/sens.py`, `atlas/relecture.py`, `atlas/background.py`, `atlas/protection.py`, `atlas/ollama.py`, `atlas/mesdonnees.py`, `atlas/static/app.js`. Tests : `tests/test_suivi.py`.

## Nouveau v0.75.0 : chaque PC choisit ce qu'il partage

### Un accord par type, sur chaque PC

- **Deux questions sur chaque PC**, aussi pour les PC déjà reliés : ce qu'il donne, ce qu'il reçoit, type par type. Rien ne part sans les deux accords.
- **Plus de types** : aux réseaux, fiches et leçons s'ajoutent les skills et agents créés, le lexique, les notes et projets, et le texte des documents. L'index voyage avec son texte.
- **Privé d'abord** : souvenirs, notes et documents ne sont jamais cochés d'avance. Tu choisis « Seulement pour ce PC » ou « Pour tous mes PC reliés ».
- **Les discussions ne partent plus**, ni les leçons et corrections qui en viennent. Le titre d'une conversation n'est plus demandé à un autre appareil, et une IA apprise avec tes données ne se copie plus.
- **Trois PC ou plus** : le PC principal relaie. Un PC absent rattrape son retard, une coupure ne perd rien.
- **Deux versions d'une note** : la plus récente gagne, l'ancienne reste 60 jours dans « Versions remplacées ». Une page ou une fiche modifiée ici n'est jamais remplacée.
- **« Retirer ce qui vient de ce PC »** enlève d'ici ce qu'un autre a envoyé. Les notes indiquent leur PC d'origine.

Limites : le PC principal doit être allumé. L'heure des PC doit être juste. Un PC en version plus ancienne n'échange que ce qu'il connaît. Pas encore essayé sur les vrais PC.

Code : `atlas/parc/echange.py`, `atlas/static/voisins.js`. Tests : `tests/test_partage.py`, `tests/test_echange.py`. Mode d'emploi : fiche « Partager l'apprentissage entre tes PC ».

### Un appareil refusé sait pourquoi

Un appareil retiré du parc, ou relié avec un mauvais jeton, pouvait voir « connexion coupée » au lieu de « Appareil inconnu ou retiré », surtout avec Windows. Atlas jetait son message sans le lire, et Windows effaçait alors la réponse. Atlas lit maintenant ce petit message avant de répondre, sans s'en servir.

Code : `atlas/parc/porte.py`. Test : `test_refus_recu_en_entier` dans `tests/test_parc.py`.

## Nouveau v0.74.0 : une mémoire rangée par le contenu, Neural Live lisible

### Le contenu des fiches, pas leur nom

Avant, « complète le code » pouvait ramener un dossier sans rapport, à cause de son nom. Et « faire payer le joueur » ne trouvait pas le code qui le fait.

- **Index du contenu**, dans « Mémoire locale » : pour chaque texte, son genre (code, guide, panne, annonce) et ses termes importants. Le nom d'un fichier importé ne compte pas.
- **Recherche par le sens** : un petit modèle local, embeddinggemma (622 Mo), relie une question en français à du code ou à une page en anglais. Il n'est téléchargé qu'avec ton accord et travaille sur le processeur.
- **Lexique** : les mots souvent écrits ensemble dans tes fiches et tes pages, comme « argent » et « money ». Tu peux séparer deux mots ou en relier d'autres.
- **Rien plutôt que n'importe quoi** : un texte trop éloigné de la question n'est plus joint.
- **« Essayer une recherche »** montre les passages qu'Atlas donnerait à l'IA, sans lui poser la question.
- **Le PC est ménagé** : un texte à la fois, après le chat, avec pause et reprise après un redémarrage. Les fiches et les pages passent d'abord, les documents en dernier.

Limites : pour le sens, Atlas lit trois passages par document importé. Des dizaines de milliers de documents demandent plusieurs nuits. Un bon texte peut encore être écarté, ou un texte voisin joint. Pas encore essayé sur le vrai PC.

Code : `atlas/sens.py`, `atlas/rappel.py`, `atlas/static/sens.js`. Tests : `tests/test_sens.py`. Mode d'emploi : fiche « Trouver les fiches par leur contenu ».

### Neural Live reste lisible avec des milliers de skills

Avec des milliers de skills et d'agents allumés, leurs points couvraient toute la 3D.

- **Une limite, comme pour la mémoire** : de 60 à 240 fiches dessinées selon la « Qualité ». D'abord celles qui servent, puis les tiennes et les plus choisies. Le total allumé reste écrit à droite.
- **Un point par thème**, avec son nombre : jeux vidéo, sécurité, IA, design… Double-clique pour en voir plus, jusqu'à 1 000 fiches.
- **« Trouver un élément »** retrouve aussi un skill qui n'est pas dessiné.
- Aucun skill n'est éteint ni supprimé. Avec moins de fiches que la limite, rien ne change.

Limites : le thème vient des mots du nom et de la catégorie. Il peut se tromper, et environ une fiche sur six va dans « Autres ».

Code : `atlas/neural_live/themes.py`, `atlas/neural_live/carte.py`. Tests : `tests/test_neural_live.py`.

## Nouveau v0.73.0 : ton IA relit et trie tes fiches et ta mémoire

### Faire relire les fiches en masse

Avec des milliers de fiches importées, aucun moyen de savoir lesquelles sont bonnes sans les lire une à une.

- **« Faire relire »**, dans « Skills & agents », agit sur toute la liste affichée. L'IA locale donne un avis par fiche : conseillée, à vérifier ou déconseillée, avec un résumé et la raison en français.
- **Tu décides** : filtre par avis, « Allumer les conseillées », « Éteindre les déconseillées » et « Annuler ». La relecture n'allume, n'éteint et ne modifie rien.
- **Le PC est ménagé** : une fiche à la fois, après le chat, avec « Configuration », « Garder Windows fluide » et la protection du PC. Pause, arrêt, et reprise après un redémarrage. En « Indépendance stricte », la file attend sans rien perdre.
- **Deux copies identiques** ne sont lues qu'une fois. Une fiche modifiée redevient « pas encore relue ».
- **Consignes suspectes** : Atlas repère lui-même quelques tournures, comme ignorer les autres consignes ou cacher une action. Il voit aussi quand une fiche cite un script ou un fichier absent de son dossier. Ces fiches ne sont jamais conseillées.

Limites : l'avis est celui de ton IA locale, qui peut se tromper. Au-delà de 12 000 caractères, seuls le début et la fin sont lus, et Atlas le dit. Les tournures suspectes connues sont peu nombreuses.

Code : `atlas/relecture.py`. Tests : `tests/test_relecture.py`. Mode d'emploi : fiche « Faire relire les fiches en masse par ton IA ».

### Faire relire les fiches de savoir et les documents

Dans une grande mémoire, un menu de site ou une copie y prenait la place d'un bon passage.

- **« Trier et faire relire »**, dans « Mémoire locale », cherche par site ou par dossier et filtre par genre et par avis. « Créations d'Atlas » y mène aussi, réglé sur les fiches d'Atlas.
- **Quatre avis** : bon, douteux, hors sujet, en double. Atlas trouve les doubles lui-même, sans IA, et nomme l'original.
- **Tu décides** : « Éteindre » ou « Rallumer » toute la liste, puis « Annuler », même après un redémarrage. Rien n'est supprimé ni réécrit. Une copie ne s'éteint en groupe que si son original est allumé.
- **Une seule file** pour les skills, les agents et la mémoire. Les fiches d'Atlas passent avant les pages lues, et les documents en dernier.

Limites : l'IA juge la clarté, pas la vérité. Au-delà de 6 000 caractères, elle lit le début et la fin. Relire des dizaines de milliers de documents demande plusieurs jours.

Code : `atlas/relecture_notes.py`, `atlas/static/relire.js`.

### « Reprends tout le code » ne change plus de projet

« Complète le code » pouvait ramener un dossier sans rapport, à cause de son nom.

- **Les mots d'action ne comptent plus** : « reprends », « corrige », « complète » ou « en entier » ne désignent aucun projet. Sans autre mot, Atlas prend le sujet de la discussion, ou ne joint rien.
- **Le contenu décide, pas le nom du fichier** : un mot présent seulement dans un nom ne suffit plus. Un dossier ne compte comme projet que si son nom se lit surtout dans ses propres textes. Un nom donné en entier, comme « fxmanifest.lua », reste reconnu.
- **Les sites appris sont suivis** : si tu nommes un site déjà appris, Atlas lit d'abord ce qu'il en a appris, et y revient dans la suite de la discussion. Pour du code, les fiches de développement passent avant les fiches de pannes. Une annonce de ressource du forum passe après.
- **L'IA est prévenue** : un document de la mémoire ne remplace pas le travail en cours.

Limites : une fiche de pannes peut encore être jointe quand un site n'a presque que cela. Pas encore essayé avec la réponse d'une vraie IA.

Code : `atlas/rappel.py`, `atlas/memory.py`. Tests : `tests/test_rappel.py`. Mode d'emploi : fiche « La case Mémoire ».

## Nouveau v0.72.0 : des réponses jusqu'au bout, une mémoire qui sert, des dossiers complets

### Des longues réponses sans pause, sans trou et sans arrêt au milieu

Une très longue réponse s'arrêtait dans une phrase, réécrivait six fichiers déjà faits, puis finissait au milieu d'un JSON.

- **L'IA reprend son texte au caractère près** : Atlas lui demandait de « continuer » dans un nouveau message, et elle reprenait mal une ligne coupée. Elle allonge maintenant son propre message.
- **Presque plus de pause** : le moteur n'a plus rien à relire entre deux morceaux. Quand le contexte est plein, il relit la fin du texte une fois, et la ligne d'état le dit.
- **Une fin en plein code est relancée**, trois fois au plus sans progrès. Si l'IA ne finit toujours pas, Atlas le dit sous la réponse.
- **Une répétition est coupée à son début** : le morceau entier était jeté, même sa partie utile. Le bloc de code est refermé avant la remarque.
- **Plus de « Réponse vide du modèle »** quand la réflexion a pris toute la place : Atlas demande alors la réponse directement.
- **Durée et vitesse** comptent toute la réponse, plus seulement le dernier morceau.

Limites : une longue liste inventée, dont chaque ligne est différente, n'est pas reconnue comme une répétition. Une IA qui ne sait pas reprendre son message garde l'ancienne méthode.

Code : `atlas/suites.py`, `atlas/ollama.py`. Tests : `tests/test_generation.py`.

### Atlas retrouve enfin ce qu'il a appris

Avec des milliers de documents en mémoire, Atlas pouvait répondre comme s'il n'avait rien lu.

- **Les bons documents** : les mots rares et les noms de fichiers comptent plus que les mots courants. Une question sur ton projet ne ramène plus des notices sans rapport.
- **Le sujet reste** : après avoir parlé d'un dossier importé, « corrige le code » cherche encore dans ce dossier.
- **Tout est trié pareil** : notes, documents, fiches de savoir-faire et pages apprises. Deux passages au plus par document, pour en montrer plusieurs.
- **Fiches techniques** : le régulateur d'une chambre froide (ELIWELL, dégivrage) ne ramène plus les fiches des régulateurs de tension.
- **L'IA sait qu'elle ne voit que des extraits** : Atlas lui donne des passages plus longs quand il reste de la place, le nombre de documents du dossier et des noms de fichiers. Elle ne doit plus dire qu'un document n'existe pas.
- **Souvenirs personnels et mémoire de projet** : leur mise à jour automatique partait avant la fin de la réponse et abandonnait à chaque fois. Elle attend maintenant son tour. Une mise à jour coupée ne remplace plus rien.

Limites : une question sans mot précis (« écris un poème ») peut encore ramener un document sans rapport. L'IA voit des passages, jamais un projet entier. La recherche a été essayée sur une grande mémoire, mais pas la réponse d'une vraie IA.

Code : `atlas/rappel.py`, `atlas/memory.py`. Tests : `tests/test_rappel.py`. Mode d'emploi : fiche « La case Mémoire ».

### Des dossiers complets dans la discussion

- **Joindre un dossier entier** : un bouton après le trombone, ou un dossier glissé sur le chat, avec tous ses sous-dossiers. Jusqu'ici, seuls 10 fichiers passaient et un dossier était refusé.
- **L'IA lit les bons fichiers** : elle reçoit l'arborescence et les fichiers qui parlent le plus de la demande. Un fichier nommé passe devant, et « Remarques » dit lesquels ont été lus.
- **Reprendre le dossier complet en .zip** : Atlas repart de sa copie, y met tous les fichiers écrits dans la discussion et laisse les autres intacts, octet pour octet. Il signale un fichier bien plus court que l'original.
- **« Une archive doit contenir au moins un fichier »** : l'IA écrivait ses fichiers sous de simples titres, puis annonçait `generator.zip` vide. Atlas reconnaît maintenant ces fichiers et les réunit lui-même, aussi quand tu demandes après coup « mets tout dans un zip ». Les réponses déjà écrites en profitent.
- **Un projet créé de zéro** se télécharge aussi en un seul .zip, avec ses dossiers. Ce bouton remplace « Tout télécharger ».

Limites : 3 000 fichiers et 100 Mo. Un gros projet ne tient pas en entier dans une IA locale. Les fichiers « .env », les dossiers techniques et les dossiers vides ne sont pas joints. Essayé avec un faux moteur, pas avec une vraie IA ni avec ton vrai projet.

Code : `atlas/dossiers.py`, `atlas/static/dossiers.js`. Tests : `tests/test_dossiers.py`.

## Nouveau v0.71.0 : des pannes mieux supportées, une électronique plus proche du réel

### Ton projet relu, et des réponses en français

Quand on lui disait que son code était trop simplifié, l'IA sans refus défendait sa version, en chinois.

- **Les fichiers restent lisibles** : ils n'étaient donnés à l'IA qu'avec le message où tu les joignais. La suite les reprend maintenant quand elle en parle, et « Fichiers relus » les nomme. Jamais vers une IA en ligne.
- **Un gros fichier est mieux choisi** : plan, début et passages liés à la demande, au lieu du seul début. Un petit fichier laisse sa place aux grands.
- **« Trop simplifié »** : l'IA doit relire l'original, nommer ce qu'elle a perdu et refaire la version complète. Sans original, elle doit le demander au lieu de l'inventer.
- **Réponse en français** : une réponse partie en chinois est redemandée une fois, et n'est plus relue ensuite. Demander une traduction ou une autre langue reste possible.
- **Une IA sans refus plus forte, au choix** : au niveau « Non censuré », le bandeau propose Qwen3.8 27B compacte (12,7 Go) sur une carte de 16 Go. La 14B reste celle par défaut, rien n'est téléchargé sans accord, et Atlas prévient si la mémoire est juste.

Limites : essayé avec un faux moteur, pas avec l'IA de 14 milliards ni avec ton vrai projet. Un projet plus grand que le contexte ne tient toujours pas en entier.

Code : `atlas/reprise.py`. Tests : `tests/test_reprise.py`.

### Une mémoire pleine ne bloque plus l'IA

- **Atlas mesure la vraie place libre** sur la carte avant de charger une IA. Ollama ne voit pas ce que les autres programmes occupent sur une carte AMD : le chargement débordait en mémoire vive, la remplissait, puis échouait.
- **Il s'adapte** : contexte plus court, puis IA partagée avec le processeur. Le réglage est gardé 30 minutes, et une ligne sous la réponse le dit.
- **Il nomme les programmes** qui prennent la carte ou la mémoire vive, au lieu d'afficher « erreur HTTP 500 ». Si rien ne tient, il ne charge pas.
- **Protection du PC et « Tout arrêter »** coupent aussi une IA en cours de chargement.
- **Moins de rechargements** : la décision de recherche Internet garde le même contexte que la réponse.

Limites : les programmes qui occupent la carte ne sont nommés que sous Windows. Essayé avec un faux moteur, pas encore sur une vraie carte AMD.

Code : `atlas/place.py`, `atlas/ollama.py`, `atlas/load.py`, `atlas/arret.py`. Tests : `tests/test_place.py`. Mode d'emploi : fiche « Mémoire insuffisante ».

### Un réseau de PC qui continue si une machine tombe

- **Un appareil s'éteint en plein entraînement** : une autre machine reprend là où il en était, au lieu de tout refaire. Vaut aussi pour les téléphones, et pour ce PC quand il s'arrête pour te répondre.
- **Ton PC principal s'éteint** : sans nouvelles pendant une minute, un PC relié pour toujours continue l'expérience, sans dépasser la puissance que tu as choisie. Au retour, il rend le travail, et le PC principal refait l'examen.
- **Atlas se ferme pendant une expérience** : elle reprend à la prochaine ouverture, à la dernière manche finie.
- **Un arrêt voulu reste un arrêt** : après « Tout arrêter », ou si tu éteins le mini-datacenter, personne ne continue à ta place.
- **Un réglage** : « Continuer le travail si l'autre PC s'éteint », dans « Mes autres PC ».
- **Réparation** : un appareil qui se coupait puis revenait pouvait bloquer une expérience pendant une heure.
- **Réparation** : l'icône « i » de « Puissance de ce PC » montrait l'explication d'un autre réglage.
- **Mesuré** entre trois Atlas sur un seul ordinateur : 16 secondes pour reprendre le travail d'un appareil coupé, 60 pour remplacer le PC principal. Pas encore essayé entre de vrais PC.
- **Limite** : un téléphone ou un Raspberry Pi relié seulement au PC principal attend son retour.

Code : `atlas/parc/releve.py`, `taches.py`, `apprentissage.py`, `appareil.py`. Tests : `tests/test_releve.py`. Mode d'emploi : fiche « Quand une machine s'éteint ».

### Atlas gêne moins les petites IA

Le « Tableau de notes » l'avait montré : gemma3:1b répondait moins bien dans Atlas que toute seule.

- **La cause** : à « Combien font 48 × 37 ? Termine par une ligne… », Atlas joignait un agent de sécurité, deux skills et une fiche d'électronique. « Termine », « écris », « puis » ou « 30 » suffisaient à les choisir.
- **Corrigé pour toutes les IA** : la façon de répondre, un nombre seul et une unité ne sont plus un sujet. Un seul mot commun, perdu dans la demande, ne choisit plus rien.
- **Toute petite IA** (1,6 milliard de paramètres au plus) : consignes d'une phrase, aucun skill ni agent choisi tout seul, mode d'emploi des fichiers seulement si la demande en nomme un. Un agent choisi à la main sert toujours. Les autres IA gardent les consignes complètes.
- **Tableau de notes** : une réponse coupée parce que tu écris dans le chat pouvait compter, sur un PC très occupé. Elle est toujours reposée.

Mesuré dans le vrai Atlas, sous Linux et sur processeur, 40 questions par série :

| IA | Avant | Après | Temps par réponse |
|---|---|---|---|
| gemma3:1b | 7, 6 et 7 | 9, 12 et 9 | 3 à 5 s, puis 1 s |
| qwen3:1.7b | 24 | 26 et 24 | 12 s, puis 5 à 6 s |

Seule, gemma3:1b fait 7 à 11 : Atlas ne la gêne plus, mais ne l'aide pas non plus. Pour qwen3:1.7b, l'écart peut venir du hasard.

Limites : aucune grande IA essayée. Elles ne changent que par des skills et des fiches moins souvent joints à tort.

Code : `atlas/skill_select.py`, `atlas/savoir/__init__.py`, `atlas/comprehension.py`, `atlas/assistant.py`, `atlas/ollama.py` (`tiny`). Tests : `tests/test_petite_ia.py`.

### Des pièces comme en vrai

- **L'essai est refait jusqu'à 6 fois** avec des pièces un peu différentes, une alimentation à 5 % près et de 5 à 45 °C. Atlas dit si le circuit marche toujours, et ce qui change sinon.
- **Tu choisis ce qui alimente la carte** : bloc stable, port USB, pile ou batterie, neuve ou presque vide. Une pile fatiguée baisse vraiment quand le circuit tire dessus.
- **Un moteur est un moteur** : il demande environ 5 fois son courant au démarrage, prend sa vitesse, et fabrique sa propre tension en tournant.
- **Coups de tension** : sans diode, la coupure d'un relais envoie plus de 50 V dans un transistor prévu pour 45. Atlas le mesure et le dit.
- **Limite** : les parasites, les fils et les soudures ne sont pas simulés. Avec un vrai programme de carte, l'essai se fait une seule fois.

### Dépanner une console pas à pas

- **« Diagnostic pas à pas »**, dans « Savoir technique » : une question à la fois, jusqu'à la pièce à contrôler. PS2 à PS5, Xbox 360, One et Series, Switch, 3DS, Steam Deck, manettes, consoles à cartouches ou à disques.
- **Tes mesures comptent** : tu écris ce qu'affiche ton multimètre, Atlas choisit la suite.
- **Sans IA ni connexion** : tout vient des fiches et de leurs sources. Tes réponses sont gardées pour reprendre plus tard.
- **Trois fiches en plus** : Game Boy, PS2 et Nintendo 3DS.

Code : `atlas/pcb/reel.py`, `atlas/savoir/diagnostic.py`, `atlas/savoir/diagnostics.txt`. Tests : `tests/test_pcb.py`, `tests/test_savoir.py`. Mode d'emploi : fiches « Une simulation avec des pièces comme en vrai » et « Dépanner une console pas à pas ».

### Un autre moteur local, aussi complet que les autres

- **La réponse s'affiche au fur et à mesure** avec Strata, llama.cpp ou vLLM. « Arrêter » la coupe et garde le début. Une réponse trop longue continue toute seule.
- **Les images** passent si le moteur annonce que son IA les voit, ou si tu le dis dans le nouveau réglage « Images ».
- **Les outils des connecteurs** passent aussi. Si le moteur les refuse, Atlas répond sans eux et le dit.
- **Une seule grande IA à la fois** : Atlas décharge les siennes quand ce moteur répond. S'il manque de mémoire parce que ce moteur tourne encore, il le dit clairement.

Limite : essayé avec un vrai llama.cpp sous Linux, pas encore avec Strata ni sous Windows.

Code : `atlas/local_backend.py`, `atlas/brain.py`. Tests : `tests/test_strata.py`.

## Nouveau v0.70.0 : des réseaux qui se relient, et un Atlas qui apprend de ses erreurs et d'Internet

### Des réseaux qui grandissent et se relient

- **Agrandir passe en premier** : créer, élargir, approfondir et relier sont choisis trois fois plus souvent que l'étude ou la recherche d'architectures. La taille permise suit la mémoire libre du PC. Un réseau qui réussit n'est resserré que si aucun autre ne peut grandir.
- **Des liaisons entre réseaux** : un réseau reçoit une copie de ce qu'un autre a appris et l'adapte. L'autre ne change pas. La liaison n'est gardée que si l'examen ne baisse pas.
- **Ce qui a été mesuré** (deux essais par matière) : l'électronique passe de 77 à 90 %, le calcul difficile de 33 à 87 %, le texte de 97,5 à 98,7 %. Aucun progrès sur le code, et presque aucun sur la loi d'Ohm. Pour le calcul, ajouter les mêmes neurones sans savoir repris donne presque autant : le gain vient surtout de la taille.
- **Ces mesures datent d'avant la 0.69** et n'ont pas été refaites avec elle.
- **Dans Neural Live** : un trait doré entre deux réseaux reliés, et leur nombre dans le cadre.

### Un réseau qui sert dans le chat

- **Tes calculs, avec tes mots** : anneaux d'une résistance, loi d'Ohm, puissance, LED, hexadécimal, binaire, pourcentage, opération simple. Un réseau créé sur ton PC reconnaît la demande, même mal écrite. Une formule exacte répond.
- **Au moindre doute, rien ne change** : l'IA répond comme avant. Le réseau n'entre en service que s'il ne donne aucune réponse fausse à un examen de phrases écrites à la main, et s'il en reconnaît plus que de simples mots-clés.
- **Il répond plus souvent en grandissant** : dans nos essais, 72 phrases reconnues sur 89 à sa naissance, puis 77 à 85 après une à quatre croissances. Sur 60 phrases jamais vues, dont 31 calculs : 25 à 27 reconnus, aucune réponse fausse.
- **Tu le vois** : la ligne « Reconnu par un réseau d'Atlas » sous la réponse, le réseau qui s'allume dans Neural Live, et le nombre de réponses dans « Créations d'Atlas », où il s'éteint.

Code : `atlas/evolutive/demandes.py`, `adl.py`, `dnge.py`, `worker.py`, `atlas/neural_live/carte.py`. Tests : `tests/test_liaisons.py`. Mode d'emploi : fiches « Un calcul demandé avec tes mots » et « Comment ton IA se développe ».

### Atlas apprend de ses erreurs

- **Ta correction suffit** : « non, c'est 3,3 V, pas 5 V » est repéré sans IA et devient une fiche et un exercice. Une phrase ambiguë est seulement proposée. Seuls tes mots comptent, jamais la nouvelle réponse de l'IA.
- **La fiche est relue** quand la même question revient, avant les autres souvenirs. Si la réponse redit l'erreur, Atlas l'écrit dessous.
- **L'exercice revient** : la question est reposée à ton IA sans la fiche, puis avec. Réussi, il revient après 1, 3, 7, 21, 60 puis 120 jours ; raté, le lendemain.
- **« Erreurs corrigées »**, dans « Apprentissage » : résultats, modification, oubli, et « C'est vérifié » pour que la correction serve aussi à l'entraînement. Les corrections déjà approuvées y arrivent toutes seules.

Limites : essayé avec un faux moteur, pas encore avec une vraie IA locale. L'erreur redite est reconnue sur des nombres et des mots, pas sur une idée reformulée. Atlas ne vérifie pas que ta correction est vraie. Une fiche ne passe à tes autres PC qu'après « C'est vérifié ».

Code : `atlas/erreurs.py`, `atlas/static/erreurs.js`. Tests : `tests/test_erreurs.py`.

### Récupérer ses IA depuis un autre PC

- **« IA de mes autres PC »**, dans « Mes IA installées » : copie une IA d'un PC relié, ou toutes, par la liaison chiffrée du mini-datacenter et sans Internet. IA d'Ollama et du second moteur, dans les deux sens.
- Coupé au départ : chaque PC décide s'il laisse copier ses IA. Impossible pendant un prêt limité dans le temps.
- La copie reprend après une coupure, laisse passer le chat, vérifie chaque fichier et ne remplace jamais une IA déjà là. Une version apprise avec tes données demande le partage « Tout ».

### Apprendre sur Internet, avec ses sources

- **« Apprends sur Internet comment… »** dans le chat lance l'Explorateur web.
- Après chaque exploration, une **fiche** : chaque point cite sa page et dit combien de sites indépendants le confirment. Un point sans preuve, un nombre absent de la page ou un ordre glissé dans une page est retiré, sans demander à l'IA.
- Un **skill** quand au moins trois étapes viennent de deux sites. Il suit le niveau d'autonomie de « Skills et agents » ; avec une commande à lancer, il attend toujours un accord.
- Tes corrections sont gardées, et ce que tu supprimes ne revient pas tout seul.

Limites : une fiche vaut ce que valent ses pages. Le contrôle compare les nombres et les mots, il ne juge pas si une page dit vrai.

Code : `atlas/parc/copies.py`, `atlas/savoir_web.py`. Tests : `tests/test_copies.py`, `tests/test_savoir_web.py`.

### Des sauvegardes bien plus courtes après la première

- Atlas retient ce qu'il a déjà vérifié (`vault_index.json`, sur ce PC). Un fichier dont la taille et la date n'ont pas changé n'est plus recopié sur le PC ni relu sur le NAS. Avant, chaque passage reprenait tout.
- Le contenu déjà sauvegardé est tout de même relu toutes les une à deux semaines, pour réparer une altération silencieuse du disque.
- L'intervalle de synchronisation se compte depuis la fin du passage précédent : une longue sauvegarde n'est plus suivie aussitôt d'une autre.
- Le nombre de fichiers préparés s'affiche pendant la préparation.
- La sauvegarde portable aboutit aussi quand des réseaux neuronaux ont été créés par le moteur de fond. Il les range dans un sous-dossier (`evolutive/evolutive/reseaux`) que la sauvegarde refusait, une fois tous les fichiers préparés, puis elle recommençait. Les deux emplacements sont acceptés, à la sauvegarde et à la reprise, sans déplacer de réseau. Le contrôle se fait maintenant avant toute copie.
- Précaution : la préparation utilise des noms courts et la reprise accepte les chemins Windows de plus de 260 caractères.
- Un fichier modifié pendant sa copie est réessayé, un fichier retiré entre-temps est ignoré : la sauvegarde entière n'échoue plus pour autant.
- Après un échec, le travail déjà fait est gardé, l'erreur reste affichée pendant l'essai suivant et apparaît dans « Activité en direct ». Les essais s'espacent, d'une minute à 30 minutes.
- La première sauvegarde portable reste longue : tous les petits fichiers doivent être envoyés une fois.

Code : `atlas/vault.py`, `atlas/vault_index.py`, `atlas/vault_pack.py`. Tests : `tests/test_vault_multiple.py`.

### Des skills et des agents choisis tout seuls (AT-21)

- **Tout sélectionner / Tout désélectionner**, pour les skills ou les agents, sur toute la liste filtrée. Accord demandé avant d'allumer des fiches importées, et « Annuler » remet chaque fiche comme avant.
- **Un choix plus juste avec une grande bibliothèque** : plus de doublons, fautes de frappe et verbes conjugués reconnus, faux amis français-anglais écartés, une fiche modifiée est toujours relue. Une question banale n'appelle presque plus de skill.
- **Indexer les skills et agents** : une petite IA locale (`paraphrase-multilingual`, 563 Mo) compare le sens des fiches. En arrière-plan, avec avancement, pause, arrêt et reprise ; le chat passe avant. Ensuite, seules les fiches changées sont relues.
- **Bon choix / Mauvais choix**, avec la raison de chaque choix, sous une réponse ou dans « Essayer une demande ». L'avis compte aussitôt pour les demandes proches. Un petit réseau de neurones apprend de ces avis et ne sert que s'il fait mieux à un examen.
- Réparé : le choix par le sens ne marchait pas avec le nom conseillé `nomic-embed-text`, qu'Ollama range sous `nomic-embed-text:latest`. Une IA de ce genre n'est plus proposée pour répondre dans le chat.

Mesuré sur 6 335 fiches publiques toutes allumées, avec 46 demandes et 30 questions banales : les questions banales qui recevaient une fiche passent de 16 à 4 par mots-clés, et le temps de choix d'environ 300 à 10 millisecondes. Les demandes sont écrites par Claude et jugées sur le nom des fiches : c'est un repère, pas une évaluation indépendante.

Limites : le partage des avis entre plusieurs Atlas n'est pas fait, et la réussite d'un projet du Studio ne compte pas comme un avis.

Code : `atlas/skill_select.py`, `atlas/skill_index.py`. Tests : `tests/test_skill_index.py`.

### Un tableau de notes face aux autres IA (AT-28)

« Tableau de notes », dans « Apprentissage » :

- **40 questions fixes**, cinq dans chacun des huit sujets : calcul, logique, français, connaissances, programmation, électronique, lecture et pièges. Une règle corrige, jamais une IA. Elles ne servent jamais à l'entraînement.
- **Atlas répond comme dans la discussion**, sans mémoire, Internet ni connecteur. Sa note est gardée pour chaque version, à la main ou tout seul si tu le demandes.
- **Les autres** : tes IA installées, seules ; tes IA en ligne gratuites ; ChatGPT ou une autre, en copiant les questions puis en collant la réponse.
- **Honnête** : les erreurs affirmées sont comptées à part de « je ne sais pas », et Atlas dit si un écart peut venir du hasard. Une série arrêtée reprend où elle en était. Le chat passe avant.

Premier essai réel sous Linux, avec deux très petites IA, sur processeur. qwen3:1.7b : 23 sur 40 seule, 29 dans Atlas ; l'écart peut venir du hasard. gemma3:1b : 12 seule, 4 dans Atlas ; l'écart est net. Les consignes d'Atlas semblent donc gêner une IA aussi petite. Rien n'est prouvé pour les grandes IA.

Limites : réponses courtes seulement ; ni le style, ni les longues discussions, ni les images, ni les vrais programmes ne sont notés. Les questions sont publiques, une IA peut les avoir lues.

Code : `atlas/tableau.py`, `atlas/tableau_questions.py`. Tests : `tests/test_tableau.py`.

### Un guide « Premiers pas » réparé

- L'objectif que tu tapes ne s'efface plus tant qu'il n'est pas enregistré, et l'étape « Ton objectif » n'est plus cochée à cause des sujets ajoutés par Atlas.
- « Sa première leçon » ne parle plus d'IA en ligne quand l'autonomie locale est active. Les six étapes tiennent sur une ligne au téléphone, et le dernier écran mène à « Configuration ».

Code : `atlas/guide.py`, `atlas/teacher.py`. Tests : `tests/test_guide.py`.

## Nouveau v0.69.0 : des réponses plus fidèles et des compétences qui coopèrent

Travail commencé sous le numéro 0.67, qui n'a jamais été publié.

À part « Des réponses plus fidèles », qui aide l'IA du chat, ces fonctions marchent sans modèle de langage, sur le processeur, dans des domaines bornés. Elles ne remplacent pas l'IA du chat.

### Des réponses plus fidèles

Essayé sur une discussion de 13 demandes. Ce qui change :

- **Le sujet reste en tête** : « cherche la photo sur internet » ou « pourquoi ? » garde la référence dont vous parliez, et elle part telle quelle dans la recherche. Changer de sujet l'oublie.
- **Plus de document hors sujet** : un document qui ne cite pas la référence demandée est écarté. « Que sais-tu faire ? » reçoit l'état réel du PC, jamais la description d'un autre logiciel.
- **[M1], [S1] ont une origine** : numéro et titre sous la réponse, provenance relue dans les réponses précédentes, alerte si l'IA cite un numéro inexistant.
- **Une vraie photo** : la page de la notice du fabricant quand Atlas la connaît, sinon une image du web dont le titre ou l'adresse cite la référence, avec son lien. Sinon, l'échec est dit.
- **Brochages vérifiés** des modules ESP32-WROOM-32 et 32E, tirés de la bibliothèque KiCad 8.0.0. Une réponse qui les contredit reçoit une correction visible.
- **Deux calculs réparés** sans IA : « 0x1A3 sa fait combien » donne 419, et « rendez-vous le 12/06 à 15h » n'est plus une division.

Limites : essayé avec un faux moteur et un web simulé, pas encore avec une grande IA locale ni la vraie recherche d'images. Les brochages d'autres composants ne sont pas vérifiés, et une image du web est choisie sur son titre ou son adresse, sans être regardée.

Code : `atlas/fidelite.py`, `atlas/savoir/brochages.json`. Tests : `tests/test_fidelite.py`.

### Des compétences qui se suivent

- **Chaînes** : en Indépendance stricte, jusqu'à huit étapes se transmettent leur résultat, avec un calcul exact de contrôle. Un résultat neuronal n'est annoncé que s'il a vraiment été publié et vérifié.
- **Routeur appris** : un petit réseau classe cinq opérations à partir de phrases françaises ou anglaises. Il ne sert que si son contrôle réservé réussit. Une étape non reconnue arrête tout le plan.
- **Modèle causal** : distingue observer et intervenir, sur des relations que tu fournis.

### Des réponses tirées des notes actives

- **Synthèse par aspects, comparaison de deux sujets et questions documentées** en français, anglais, espagnol et allemand. Les extraits sont cités, les manques signalés, rien n'est traduit ni inventé.
- Une page dont le texte ne correspond plus à son empreinte n'oriente plus l'apprentissage.

### Des programmes et des savoir-faire

- **Projet natif** : trois fichiers Python proposés après vérification, jamais écrits sur le PC. **Graphe de programme** : branches et sorties multiples, avec tri, limite et regroupement.
- **Synthèse par exemples** : peut aussi trouver une condition numérique et deux branches.
- **Savoir-faire natif** : appris par exemples à ta demande, rangé dans ta bibliothèque de skills sans rien écraser.

### Des petits réseaux qui s'aident

- Transfert d'encodeur, fusion, division puis recomposition, apprentissage d'un réseau par un autre et réduction de taille. Un candidat ne prend la place que s'il réussit la validation sans reculer à l'examen scellé, et l'ancien est gardé.
- **Mini-datacenter** : la mise en commun est contrôlée sur ce PC. Si la moyenne régresse, Atlas essaie la médiane ou un pas réduit, sinon il garde les poids d'avant.

### Réparations

- **Entraînement de l'IA morceau par morceau** : sur certains processeurs, l'essai du calcul en 16 bits arrêtait net l'entraînement. Il se fait maintenant dans un programme à part. S'il échoue, l'entraînement continue en 32 bits.
- **Mise à jour sous Windows** : le contrôle final pouvait échouer pour rien, et Atlas revenait à la version précédente. Une demande refusée reçoit maintenant toujours sa réponse.

### Des contrôles

- « Ses progrès » montre les bilans du routeur, des chaînes, du modèle causal et du contrôle multimoteur. « Examen externe natif » et « Examen d'autonomie natif » acceptent tes propres cas, sans s'en servir pour apprendre.

Code : `atlas/evolutive/`, `atlas/parc/apprentissage.py`. Tests : `tests/test_cooperation_067.py`, `tests/test_intelligence_067.py`, `tests/test_autonomy_067.py`.

## 0.68.0 : le menu « Configuration »
- **« Configuration »**, dans « Paramètres » : trois curseurs (processeur, carte graphique, mémoire) et des profils Silencieux, Équilibré et Puissant. Les limites de l'intelligence évolutive, du Mini-datacenter et de « Cluster intelligent » suivent, dans les deux sens. « Automatique », le réglage de départ, ne change rien et remet tes valeurs d'avant.
- **Apprentissages** : « Apprentissage web » et « Apprendre un site » ont chacun « Seulement quand je n'utilise pas le PC » et un curseur d'intensité.
- **« Extrême »** : ces deux apprentissages travaillent en permanence. Tes questions, la protection contre la chaleur et les règles des sites passent toujours avant.
- **Horaire** : un autre profil entre deux heures, par exemple « Puissant » la nuit.
- **« Tout arrêter »** coupe aussi Extrême, l'intelligence évolutive et le prêt de ce PC. Rien ne repart avant **« Reprendre »**, même après une fermeture d'Atlas, sur le PC comme sur le téléphone. Les rappels sonnent quand même.
- **En ce moment** : ce qui travaille et la charge du PC, dans le même écran.

## 0.66.1 : la sauvegarde ne grossit plus sans fin
- Sauvegarde portable : chaque passage ajoutait une base complète dans `recovery_objects` sans jamais retirer les anciennes, même avec 0 version historique. Les copies qu'aucune version conservée n'utilise sont maintenant retirées, une heure au moins après leur écriture. Le retrait a lieu aussi avant la copie, pour débloquer une destination arrivée au quota.
- Les copies interrompues sont retirées, sur la destination et sur le PC (dossiers temporaires d'une base entière après une fermeture d'Atlas).
- « Synchroniser aussi après de nouveaux savoir-faire » attend 15 minutes entre deux passages quand la base complète est sauvegardée, au lieu d'une minute.
- La place occupée et la place libérée s'affichent sous chaque destination.
- Un catalogue ou un manifeste illisible bloque tout retrait de copie portable. Les fiches archivées restent toujours conservées.

## Nouveau v0.66.0 : répondre sans modèle de langage, et garder ses acquis

Publiée le 29 décembre 2026. Elle contient aussi les versions 0.65.0, 0.65.1 et 0.65.2 décrites plus bas, qui n'ont pas été publiées à part.

- **Acquis conservés** : « Ses progrès » relie les sources et corrections autorisées aux compétences et aux réseaux actifs. Les niveaux réussis sont révisés, et une régression suspend la préférence pour ce domaine.
- **Indépendance stricte** : réponses à partir des notes avec leur provenance, logique prudente, calculs techniques en français et reprises dans la même discussion. Atlas s'abstient face à un fait inconnu ou contradictoire.
- **Connaissances web** : déclarations simples, règles, sigles et oppositions repérés dans les fiches, avec leur source, sans devenir des faits vérifiés.
- **Fichiers joints** : aperçu, recherche et comptage sans modèle de langage, dans le respect des discussions éphémères.
- **Python borné** : fonctions connues, compositions, fonctions trouvées à partir d'exemples et traitements de données, testés avant d'être remis. Si un programme échoue, une autre version connue est essayée.
- **Plusieurs demandes à la fois** : chacune va au moteur qui convient, et les abstentions sont signalées.
- **Nouveaux exercices** : transfert, stockage, tension électrique et résistances en parallèle. Capteurs AMD lus sous Linux quand le pilote les fournit.

Code : `atlas/evolutive/`.

## 0.65.2 (publiée avec la 0.66.0)
- Contexte structuré borné : objectif, contraintes, préférences, corrections, projets/versions tirés des messages utilisateur, provenance par tour. Rappel ancré sur les demandes de suite ; recherche locale explicite dans d'autres discussions avec exclusions et mémoire désactivable.
- Douze skills et quatre profils agents automatiques, sans droits d'action, sélection conditionnelle et limites conservées. Mode Performance : relecture locale supplémentaire sur certaines demandes, alertes avec citations contrôlées ; pas de réécriture silencieuse ni de vérité externe attestée.
- Compteurs de cohérence et examen quotidien déterministe du rappel, pas de mesure inventée de l'intelligence générale. Thèmes, commandes d'apprentissage et modes précédents conservés.

- Neural Live : qualité ajustable et mémorisée, cadre des neurones masquable, panneau de ressources mesurées repliable, catégories de fiches, messages anonymisés et relations cognitives à la demande.
- Programme pédagogique IA ajouté à la veille existante sur consentement ; dix profils de méthode spécialisés, sans droits supplémentaires.

- Apprentissage Web sans LLM : les pages brutes réellement collectées orientent ACEE, DNGE et ANRE. Quatre familles de mathématiques IA et un domaine ACEE supplémentaires, calculs exacts et jeux scellés séparés. Rappel explicite des extraits locaux en mode strict avec provenance. Aucune promesse de remplacement général des LLM.

## 0.65.1 (publiée avec la 0.66.0)
- Profil Strata facultatif dans Cluster intelligent : connexion sur la boucle locale, test de l'API en direct, limites et réflexion configurables. Utilise le moteur OpenAI-compatible existant, sans remplacer Ollama, llama.cpp ni l'apprentissage Atlas.
- Strata est installé séparément. Aucun téléchargement automatique, aucune modification de ses poids, aucune promesse de vitesse ou de compatibilité physique. Clef facultative par variable d'environnement, jamais enregistrée.
- Entretien Strata à la demande : dossier de confiance, contrôle de l'origine Git, arrêt préalable, confirmation, lancement du script officiel local et suivi du résultat. Les copies ZIP ne récupèrent pas le nouveau code automatiquement.

## 0.65.0 (publiée avec la 0.66.0)

- Plusieurs archives indépendantes sur disques/NAS ; copie vérifiée, suivi par octets, pourcentage, débit, estimation et annulation.
- Catalogue : l'information d'apprentissage est ajoutée aux étiquettes existantes ; la compatibilité n'est pas déduite du nom du modèle.
- Installation initiale : choix général du catalogue, vérification de la présence réelle après téléchargement, confirmation conservée. Alias Atlas toujours disponibles sur demande.
- Curseurs CPU, RAM, VRAM et poids sur disque, avec saisie numérique conservée.
- Six nouvelles familles d'exercices déterministes et priorité par thèmes détectés dans les sources autorisées. ACEE compte ses huit domaines ; séances sans doublon.
- Experts neuronaux facultatifs : Guardian prépare des résultats exacts à partir des réseaux actifs et vérifiés, le chat ne les reprend que pour une question strictement reconnue.
- Neural Live : historique des scores, usage réel, sorties mesurées sur un lot (pas un jugement d'utilité), activités ACEE/DNGE/ANRE et raisons des tâches distribuées. Pas de changement de thème ni d'animations décoratives.

- Mini-datacenter : 15 familles modulaires d'exercices en plus des 7 d'origine, perfectionnement d'un réseau sauvegardé, 1 à 1 000 cycles et ×1 à ×10 (petites tâches répétées), déclenchement à la connexion d'un appareil prêt, progression, estimation et arrêt.

- Fiches de savoir-faire progressives, conservation des anciennes jusqu'à consolidation, thèmes vérifiables automatiquement pris en compte par ACEE, DNGE et ANRE y compris ceux reçus par partage autorisé. Révision des compétences ACEE et bilan des examens complets comparables.
- Sauvegardes parallèles depuis un instantané commun, réessais ciblés, priorité chat, déclenchement après les nouveaux savoir-faire, historique vérifiable et sauvegarde portable facultative. Reconstitution des poids neuronaux et relogement des chemins lors d'une reprise sur un nouveau PC. Archives privées non chiffrées ; clés, modèles téléchargés et liaisons exclus.
- Professeur entièrement local pour sept matières de calcul déterministe, avec bouton d'autonomie.
- Import local de fiches Markdown de skills et agents sans écrasement ni activation ; reprise du Studio dans une copie à tests figés ; option de référence vocale fidèle (enregistrement conservé, transcription exacte, demande de micro sans corrections, pas de garantie sur l'accent généré).

## Nouveau v0.64.0 : tes PC apprennent ensemble

### L'apprentissage se partage

- **Dans les deux sens** : toutes les minutes, tes PC reliés comparent ce qu'ils savent et s'envoient ce qui manque : réseaux de neurones, exercices, pages lues, fiches, leçons, corrections. Rien n'arrive en double, et une coupure ne fait que retarder la suite.
- **Le meilleur réseau gagne** : un réseau reçu repasse l'examen sur ce PC, et ne sert que s'il fait mieux.
- **Discussions et souvenirs**, si tu choisis « Tout » sur les deux PC : seulement entre des PC reliés pour toujours. Par défaut, une liaison partage uniquement les réseaux et exercices. Une suppression est suivie partout. Si une discussion continue sur deux PC à la fois, les deux versions sont gardées.
- **Ce que tu éteins reste éteint** : une création éteinte ou supprimée ici ne revient pas par un autre PC.
- **Jamais envoyés** : tes documents et fichiers joints. Un PC prêté pour quelques heures ne reçoit que des réseaux et des exercices.

### Réseau de calcul

- Un PC accepté se reconnecte tout seul, au démarrage comme au retour du réseau, même si son adresse a changé.
- Il reste dans la liste, même éteint, avec un interrupteur « Activé » ou « Désactivé ». « Retirer » est à part.
- « Mes autres PC » et « Réseau de calcul » montrent la même liste : rien à relier deux fois.
- « Experts réseau » demande aussi un avis à ces PC.

### Des réseaux qui grandissent

- Les machines libres agrandissent d'abord les réseaux les plus faibles, au plus une fois par quart d'heure. Le grand remplace le petit seulement s'il répond mieux.

- **Fiabilité conservée** : les corrections de la 0.63.2 protègent aussi les réseaux reçus pendant une activation concurrente. Le partage reste expérimental.

Code : `atlas/parc/echange.py`, `atlas/parc/apprentissage.py`, `atlas/evolutive/usine.py`, `atlas/cluster.py`. Tests : `tests/test_echange.py`.

### Les nouveaux neurones se voient dans Neural Live (complément de Claude intégré dans la 0.64)

Les réseaux créés par l'intelligence évolutive étaient bien là, mais montrés comme de simples points « en veille », avec un nom technique. Rien ne disait qu'ils venaient de naître.

- **Un cadre les compte** : nombre de nouveaux neurones, réseaux en service, et les derniers nés avec leur note et leur âge. Un clic emmène au réseau. Si rien n'a été créé, ou si l'intelligence évolutive est éteinte, il le dit.
- **Un point par neurone** autour de chaque réseau. Doré : né depuis moins de 24 heures. Quand un réseau grandit, seuls les neurones ajoutés sont dorés.
- **Des noms clairs** : « la loi d'Ohm » au lieu de « périodique v1 ». Le nom technique reste dans la fiche.
- **Une ligne au tableau** quand un réseau entre en service pendant que tu regardes.
- **Réparation** : après beaucoup d'essais non retenus, les réseaux en service les plus anciens disparaissaient de la vue. Ils sont maintenant tous montrés.
- **Réparation** : au premier démarrage du mini-datacenter, deux parties d'Atlas pouvaient créer son certificat en même temps, et il refusait parfois de s'ouvrir.

Code : `atlas/neural_live/carte.py`, `atlas/worker.py`, `atlas/evolutive/dnge.py`, `atlas/static/neural.js`, `neural.css`. Tests : `tests/test_neural_live.py`.

## Nouveau v0.63.2 : fiabilité neuronale et mini-datacenter

- Sauvegardes DNGE protégées contre les écritures concurrentes ; activation atomique et respect de l'arrêt d'un réseau ou exercice.
- ANRE reprend les confirmations interrompues sans les déclarer terminées.
- Réglage matériel : retour sûr au CPU et restauration des limites de threads en cas d'interruption.
- Réseau distribué : tâches expirées et résultats invalides écartés, mesures de performance plus fiables.
- PyTorch reconnu aussi avec un Python Windows installé hors environnement virtuel.
- Tests de régression et entraînement CPU réel sous Linux et Windows avant fabrication de l'installateur.

Aucun changement de format de données ; les fonctions existantes demeurent disponibles. Les gains de performances matérielles ne sont pas encore mesurés. Détails : `docs_transfert/FIABILITE_NEURONALE.md`.

## Nouveau v0.63.1 : des réponses longues jusqu'au bout, et PyTorch reconnu

### Des réponses longues, jusqu'au bout

- **Réparation** : avec une grosse IA, l'erreur « exceeds the available context size (4096 tokens) » faisait perdre la réponse déjà écrite. Elle est maintenant gardée.
- **Milliers de lignes** : dans le chat, une IA locale continue jusqu'à la fin, même au-delà de son contexte. Elle relit la demande, le plan du texte et sa fin. Le bouton d'arrêt garde ce qui est écrit, et Atlas s'arrête seul si l'IA se répète.
- **Contexte** : une IA qui tient sur la carte graphique a au moins 8 192 tokens, sauf en mode Économique.

Code : `atlas/suites.py`, `atlas/ollama.py`, `atlas/resources.py`. Tests : `tests/test_generation.py`, `tests/test_comprehension.py`.

### PyTorch reconnu dans la croissance neuronale

- **Faux « PyTorch absent »** : la page « Croissance neuronale » cherchait PyTorch au mauvais endroit et le disait toujours absent, même bien installé. Elle montre maintenant la version réellement installée.
- **Réseaux entraînés par tes appareils** : ils restaient de côté pour la même raison. Ils sont maintenant vérifiés, puis mis en service s'ils ne font pas moins bien.
- **PyTorch installé mais bloqué** : la raison s'affiche. Avant, les moteurs s'arrêtaient et redémarraient sans fin.

Code : `atlas/evolutive/usine.py`, `atlas/evolutive/worker.py`, `atlas/parc/apprentissage.py`. Tests : `tests/test_croissance.py`. Mode d'emploi : fiches « DNGE et ANRE : créer des réseaux » et « PyTorch, le moteur d'entraînement ».

## Nouveau v0.63.0 : une IA qui comprend mieux, grandit seule, et des PC qui travaillent ensemble

### Elle comprend mieux ce que tu demandes

- **Elle relit mieux la discussion** : le début de la conversation reste en tête, et la longueur relue augmente quand la carte a la place.
- **Questions sur Atlas** : elle consulte son manuel avant de répondre. Les skills sans rapport ne s'invitent plus dans la réponse.
- **Réflexion automatique** : elle réfléchit seulement quand la question est difficile.
- **« Non, ce n'est pas ça »** : elle repart de ta question. Le bouton « Cette fois c'est bon, retiens-le » garde la bonne réponse.

### Elle grandit seule

- **Réparation** : depuis la création de l'usine neuronale, les réseaux ne gagnaient presque jamais de neurones, à cause d'une erreur dans le code. Ils grandissent maintenant, et chaque changement passe un examen.
- **Exercices inventés** : quand elle réussit, elle s'en crée de plus difficiles. Elle règle aussi sa vitesse de calcul, et apprend quelle machine confier à quelle tâche.
- **Entraîner une grande IA sans grosse carte** : Atlas lit l'IA couche par couche depuis le disque. Les modèles MoE aussi. Une machine NVIDIA reliée peut faire le calcul ; ton PC fait toujours passer l'examen.
- **Elle continue tant qu'elle progresse** sur des questions mises de côté, puis garde sa meilleure version.
- **Apprendre sans oublier** : elle revoit aussi des questions générales pendant l'entraînement. L'examen vérifie 12 autres connaissances ; une seule perdue, et la version est refusée.
- **Bits** : « Ses progrès » dit si ta carte a la place pour une version plus précise. Un modèle MoE garde au moins 4 bits en débordant sur la mémoire vive.
- **« Ses progrès »**, nouvelle page : scores avant et après, neurones, réponses à côté semaine par semaine, et ce que le matériel permet. Rien ne dépend d'une liste de cartes.

Code : `atlas/comprehension.py`, `atlas/progres.py`, `atlas/morceaux.py`, `atlas/greffe.py`, `atlas/evolutive/`. Tests : `tests/test_comprehension.py`, `tests/test_morceaux.py`, `tests/test_croissance.py`. Mode d'emploi : fiches « Comment ton IA se développe » et « Entraîner une grande IA sans grosse carte ».

### Tes PC travaillent ensemble, d'un clic

- **Mes autres PC** : Atlas trouve tes PC où il est ouvert. « Inviter » affiche la demande sur l'autre écran, avec le même code des deux côtés. Tu acceptes pour 1, 4, 12 ou 24 heures, ou pour toujours. Plus de lien à copier.
- **Avec ou sans Tailscale** : par Tailscale, rien ne s'ouvre dans le pare-feu. Sans lui, une case permet de rester sur le réseau de la maison.
- **Puissance en %** : un curseur de 10 à 100 % par appareil, sur les deux PC. Le réglage le plus bas gagne. Une pause est possible quand quelqu'un se sert du PC, et son propre Atlas passe toujours avant.
- **Notes et fiches réparties** : chaque machine libre prend une page ou une fiche. Un PC qui a Atlas prête aussi son IA, sans la modifier.
- **Contrôle** : une information dont le nombre n'est pas dans la source est retirée. Ton PC refait un texte trop douteux, et la note de chaque réseau.
- **IA plus grosse que la mémoire** : carte graphique, mémoire, machines reliées et SSD servent ensemble. C'est lent, surtout sans modèle MoE.
- **Mesures gardées** : chaque essai réel, réussi ou raté, reste sur ton PC pour améliorer la répartition.

Code : `atlas/parc/sonnette.py`, `atlas/parc/controle.py`, `atlas/parc/strategie.py`, `atlas/background.py`. Tests : `tests/test_sonnette.py`, `tests/test_parc.py`. Mode d'emploi : fiches « Inviter un autre PC d'un clic » et « Choisir la puissance prêtée, en % ».

### Atlas travaille dans un dossier de code, et sur son propre programme

- **Dans un dossier** : « Confier un travail » lit le plan du code, cherche, change des lignes précises et vérifie la syntaxe. Il suit les consignes d'un fichier ATLAS.md, AGENTS.md ou CLAUDE.md.
- **Commandes et tests** : nouveau droit, décoché au départ. Atlas te montre chaque commande avant de la lancer. Elle a les mêmes droits que toi sur le PC : lis-la avant d'accepter.
- **Avant et après** : chaque ligne changée, en rouge et en vert. « Annuler les changements » remet aussi ce qu'une commande a modifié.
- **Continuer la conversation** : donne une précision pendant le travail, ou la suite quand il est fini.
- **Le programme d'Atlas** : Atlas modifie une copie, jamais l'Atlas ouvert. La copie est testée, essayée à part, puis installée seulement si tu le décides, au démarrage suivant.
- **Retour en arrière** : une version qui ne démarre pas est annulée toute seule. « Revenir à la version officielle » ou REVENIR_VERSION_OFFICIELLE.bat défait tout. Tes discussions et tes données ne changent pas.
- **Tout reste sur ton PC** : c'est ton IA locale qui travaille.

Code : `atlas/agent.py`, `atlas/agent_outils.py`, `atlas/commandes.py`, `atlas/programme.py`. Tests : `tests/test_commandes.py`, `tests/test_programme.py`. Mode d'emploi : fiches « Coder avec Atlas dans un dossier » et « Faire travailler Atlas sur son propre programme ».

### Créations d'Atlas : tu gardes la main

- **Une page, une brique par création** : réseaux, réflexes, exercices inventés, réglage, skills, agents, notes de lecture, souvenirs, versions entraînées et changements du programme.
- **Un interrupteur** : éteinte, une brique ne sert plus, et Atlas ne la refait pas.
- **Une corbeille** : Atlas dit d'abord ce qui dépend de la brique. Tu la reprends comme elle était, ou tu l'effaces pour de bon.

Code : `atlas/briques.py`, `atlas/evolutive/eteint.py`, `atlas/static/creations.js`. Tests : `tests/test_briques.py`. Mode d'emploi : fiche « Voir et éteindre ce qu'Atlas a créé ».

### Le logo animé d'Atlas pendant les chargements

- **Fenêtre de démarrage du PC** : le vrai logo d'Atlas, avec l'anneau et les points qui tournent, remplace l'ancien rond bleu. Il se fige si Atlas ne peut pas démarrer.
- **Aux couleurs du thème choisi**, dès l'ouverture. Avec « Comme Windows », en clair ou en sombre selon le PC.
- **Téléphone** : le logo animé n'existait que dans l'onglet « Calcul », quand le téléphone prêtait sa puissance. Il tourne maintenant à l'ouverture de la page et pendant qu'Atlas prépare sa réponse.
- **La page du téléphone suit le thème choisi sur le PC**, à sa prochaine ouverture.
- **Animations coupées dans le système** (l'économie de batterie d'Android peut le faire) : l'anneau s'éclaire doucement au lieu de rester immobile.

Code : `atlas/static/logo-anime.css`, `atlas/static/telephone.*`, `atlas/telephone.py`, `bureau/`. Tests : `tests/test_logo_anime.py`. Mode d'emploi : fiches « Choisir les couleurs d'Atlas » et « Utiliser Atlas depuis ton téléphone ».

### Neural Live suit le thème, trois nouveaux thèmes

- **Atlas Neural Live prend les couleurs du thème choisi**, clair ou sombre : dans Atlas, dans la fenêtre du noyau et dans sa fenêtre séparée. Une fenêtre séparée déjà ouverte change en une à deux secondes.
- **Sur fond clair**, les points et les liens sont dessinés comme de l'encre, avec des couleurs plus foncées. Chaque région garde sa teinte.
- **Trois thèmes de plus** : Menthe (blanc et vert frais), Néon (violet très foncé, rose et cyan), Océan (bleu pétrole et turquoise).
- **Le petit noyau du menu** reste sur le fond du menu, sombre dans tous les thèmes.

Code : `atlas/static/themes.css`, `neural.css`, `neural.js`, `atlas/interface.py`. Tests : `tests/test_interface.py`, `tests/test_neural_live.py`. Mode d'emploi : fiches « Choisir les couleurs d'Atlas » et « Atlas Neural Live ».

## Nouveau v0.60.1 : « Arrêter la lecture » arrête vraiment

- **Visite qui attend son tour** : quand « Apprendre un site » passait devant, la visite en pause d'office restait « en cours » et le bouton n'avait aucun effet. Il la coupe maintenant.
- **Pendant la recherche des pages** : le bouton est là aussi, et ce que la recherche trouve après l'arrêt n'est plus mis en lecture.
- **Réponse visible** : le bouton affiche « Arrêt en cours… » jusqu'à ce que la lecture soit coupée.

Code : `atlas/veille.py`, `atlas/site_web.py`, `atlas/learner.py`. Tests : `tests/test_veille.py`. Mode d'emploi : fiche « Suivre ce qu'Atlas étudie ».

## Nouveau v0.60.0 : six thèmes de couleur

- **Trois thèmes clairs** : Sable (crème et terre cuite), Ciel (bleu), Lavande (violet).
- **Trois thèmes sombres** : Nuit bleue, Braise (brun et orange), Carbone (noir pur et vert).
- **Choix en images** : dans « Apparence & mode », chaque carte montre les vraies couleurs de son thème. Les couleurs classiques et « Comme Windows » restent disponibles.
- **Partout dans Atlas** : menu, fenêtres, discussion, code et jauges. Atlas Neural Live garde son fond sombre.
- **Lisibilité** : un essai automatique vérifie le contraste des textes principaux de chaque thème.

Code : `atlas/static/themes.css`, `atlas/interface.py`. Tests : `tests/test_interface.py`. Mode d'emploi : fiche « Choisir les couleurs d'Atlas ».

## Nouveau v0.59.0 : Atlas Neural Live

- **Atlas en 3D et en direct** : programmes et fils d'exécution, cœurs du processeur, carte graphique, mémoires, IA, couches et experts, agents, tâches, apprentissage, notes, appareils, réseau et disques. Chaque point existe vraiment, sa lumière et sa taille suivent sa mesure.
- **Rien d'inventé** : ce qui n'est pas mesurable reste un anneau vide, avec la raison. Ollama et llama.cpp ne disent pas quels experts ils choisissent. Le cerveau neuronal d'Atlas, lui, donne l'activité de ses couches et le choix de ses experts.
- **Événements et paquets** : chaque impulsion correspond à une ligne du tableau, avec sa taille, sa durée et ses premiers octets. Textes, mots de passe et codes sont masqués.
- **Trois endroits** : une fenêtre à part, une vue plein écran dans Atlas, et le noyau dans le même style au-dessus des jauges.
- **Peu gourmand** : rien n'est mesuré quand aucune vue n'est affichée, et le dessin ralentit quand rien ne bouge.
- **Le noyau** garde la liste des appareils, dans « Appareils connectés ».

Code : `atlas/neural_live/`, `atlas/static/neural.js`, `bureau/src-tauri/src/main.rs`. Tests : `tests/test_neural_live.py`, `outils/test_neural_live.py`. Mode d'emploi : fiche « Atlas Neural Live ».

## Nouveau v0.58.0 : des réponses sans hors-sujet

- **La cause** : « vois-tu les téléphones connectés sur Atlas » recevait une fiche de panne, parce que « connecté » était pris pour « connecteur », et des pages web sur l'ESP32 qui ne partageaient que des mots courants avec la question. L'IA les récitait.
- **Fiches** : un mot isolé ne suffit plus, sauf s'il est propre à l'électronique. « Alimentation équilibrée » ou « composition d'un gouvernement » n'ouvrent plus de fiche. « Mon téléphone ne charge plus » en trouve maintenant une.
- **Changement de sujet** : une nouvelle question ne garde plus les fiches de la panne d'avant.
- **Mémoire** : une page lue sur le web doit partager la plupart des mots de la question. Tes notes et documents restent plus faciles à retrouver.

Code : `atlas/savoir/__init__.py`, `atlas/memory.py` (`relevant`), `atlas/assistant.py`. Mode d'emploi : fiches « La case Mémoire » et « Trouver une panne avec le Savoir technique ».

## Nouveau v0.57.0 : Windows reste fluide

- **Les tâches de fond attendent quand tu te sers du PC** : « Apprendre un site », la veille web et les séances automatiques s'arrêtent dès que tu touches la souris ou le clavier, et reprennent après 2 minutes de calme. Avant, une lecture de plusieurs heures occupait la carte qui affiche aussi l'écran.
- **Un réglage** : « Paramètres », « Protection du PC », « Garder Windows fluide ». Le chat, l'agent et une séance lancée à la main n'attendent pas.
- **Jusqu'à 7 Go de mémoire vive rendus** : le moteur gardait 8 Go d'anciennes demandes, il en garde 1.
- **Windows passe avant l'IA** : Ollama donnait à son moteur une priorité plus haute que les autres programmes. Elle est maintenant plus basse.

Code : `atlas/fluidite.py`, `atlas/background.py`, `atlas/ollama.py`. Mode d'emploi : fiche « Garder Windows fluide ».

## Nouveau v0.56.0 : tout appareil relié prête sa puissance

- **Sans bouton** : un téléphone relié aide dès que sa page d'Atlas est ouverte. Il met le mini-datacenter en marche tout seul, sans ouvrir de porte de plus sur le réseau. « Arrêter » sur l'appareil, ou « Tout éteindre » sur le PC, reste le dernier mot. Réglage : « Tout appareil relié prête sa puissance ».
- **Une vraie petite IA dans la page du téléphone** : un Android de 8 Go la reçoit de ton PC, une seule fois, en wifi (Qwen3 1.7B, 1,3 Go). Il prend alors les notes de l'Explorateur et d'« Apprendre un site », même pendant que tu discutes, et donne un titre à tes nouvelles conversations. Un PC relié en reçoit une aussi.
- **Le Laboratoire sur les appareils libres** : les petits réseaux de l'usine neuronale s'y entraînent tout seuls, au plus une expérience par heure. Si le dernier appareil s'en va, le PC continue l'expérience.
- **Ton IA locale connaît tes appareils** : à « Vois-tu les téléphones connectés ? », Atlas répond lui-même avec leur état réel, au lieu de laisser l'IA dire qu'elle ne voit rien. Pour les autres questions, l'IA locale reçoit cet état. Rien n'est envoyé à une IA en ligne.
- **Limites** : la page doit rester ouverte, un iPhone n'entraîne que de petits réseaux, et un téléphone lit bien plus lentement qu'une carte graphique. Le mode « Performance » rend les notes au PC.

Code : `atlas/parc/__init__.py`, `atlas/static/telephone-calcul.js`, `atlas/telephone.py`, `atlas/noyau.py`, `atlas/background.py`. Moteur de la page : wllama 4.1.0 (llama.cpp en WebAssembly, licence MIT). Mode d'emploi : fiches « Faire calculer un iPhone ou un Android » et « Confier des tâches de fond ».

## Nouveau v0.55.0 : relier deux PC, avec la vraie cause quand ça bloque

- **« L'autre PC ne répond pas »** : au lieu d'un message technique en anglais, Atlas dit quoi vérifier, et conseille Tailscale quand la liaison directe est bloquée.
- **Mauvaise ligne collée** : Atlas reconnaît l'adresse du téléphone et la ligne prévue pour Linux, et dit laquelle copier.
- **Réseau « Public »** : en créant une invitation, Atlas prévient si Windows classe ainsi le réseau du PC, car son pare-feu y bloque souvent les autres appareils. Atlas ne change aucun réglage de Windows.

Code : `atlas/parc/__init__.py`, `atlas/parc/appareil.py`. Mode d'emploi : fiche « Prêter ce PC à un autre Atlas ».

## Nouveau v0.54.0 : le calcul se voit

- **Sur le téléphone** : quand il prête sa puissance, sa page affiche le logo d'Atlas entouré d'un anneau et de points en orbite. Ils tournent vite pendant un calcul, lentement en attente, et se figent en pause. La page ne change pas toute seule pendant que tu écris.
- **Dans le noyau** : des signaux courent entre le PC et chaque appareil connecté, un arc tourne autour de ceux qui calculent et des ondes partent du PC quand il travaille.
- Les animations respectent le réglage « réduire les animations » du téléphone et de Windows.

Code : `atlas/static/telephone.css`, `atlas/static/noyau.js`, `atlas/static/noyau.css`.

## Nouveau v0.53.0 : ton téléphone prête vraiment sa puissance

- **Un bouton sur le PC** : « Utiliser sa puissance », dans « Mini-datacenter » et dans le noyau, démarre le partage et le demande au téléphone. Sur le téléphone, « Prêter sa puissance » suffit, une seule fois : il reprend ensuite tout seul quand sa page est ouverte.
- **Le mini-datacenter montre les téléphones reliés**, même quand ils ne prêtent rien, et dit ce qui manque. Avant, ils n'y étaient pas, et l'on croyait le partage en marche.
- **Plus besoin du chargeur pour commencer** : « Seulement pendant la charge » devient un choix. Sous 30 % de batterie, le calcul se met en pause.
- **L'état réel du téléphone dans le noyau** : batterie, vitesse mesurée, dernier travail fini et part du processeur utilisée par Atlas. Il ne passe plus pour absent entre deux demandes de travail.
- **« Ajouter un appareil » propose d'abord un téléphone.** Le dessin réservé à Termux, qui ouvrait une recherche avec l'appareil photo, est rangé à part.
- **Jamais de page vide** : la page du téléphone affiche « Connexion à ton PC… », abandonne une connexion morte, réessaie et dit quoi vérifier. Chaque ouverture laisse une ligne dans le journal d'activité.

Limite : la page d'un téléphone entraîne de petits réseaux de neurones. Elle n'accélère pas les réponses du chat. Code : `atlas/parc/__init__.py`, `atlas/static/telephone.js`. Mode d'emploi : fiche « Faire calculer un iPhone ou un Android sans rien installer ».

## Nouveau v0.52.0 : Atlas exécute ton vrai programme, sur Arduino, Pico et ESP32

- **Le programme et le circuit ensemble** : pour un Arduino Uno, un Nano, un ATmega328P, un Raspberry Pi Pico ou un ESP32, « Programme de la carte » traduit ton programme avec les outils officiels d'Arduino ou d'Espressif, l'exécute sur une puce imitée et le relie au circuit simulé.
  Un bouton appuyé change ce que lit le programme, et ses sorties allument vraiment les LED, `analogWrite` compris.
- **Ce que fait ton programme, en français** : « D1 s'allume quand il fait sombre ou quand SW1 est appuyé », et la console série montre ce qu'il écrit.
- **Ton IA écrit le programme** : dis ce qu'il doit faire, dans l'atelier ou dans la discussion. Atlas essaie de le traduire et renvoie les erreurs à l'IA, trois fois au plus.
- **Des erreurs compréhensibles** : « Ligne 8 : il manque « ; » juste avant ». « Enregistrer en .ino » donne le fichier pour le logiciel Arduino.
- **Outils facultatifs** : 60 Mo pour Arduino, 140 Mo pour le Pico et 514 Mo pour l'ESP32 (1,7 Go une fois rangés), à télécharger une seule fois depuis les sites d'Arduino et d'Espressif, avec contrôle de leur empreinte. Le programme n'est jamais exécuté par ton PC, seulement par la puce imitée.

Pas encore possible : ESP32-S3, ESP32-C3, ESP8266, grand Raspberry Pi, MicroPython, Wi-Fi et Bluetooth, les échanges I2C, SPI et 1-Wire, les bibliothèques à ajouter. Code : `atlas/pcb/programme.py`, `atlas/static/puce.js`. Mode d'emploi : fiche « Essayer un vrai programme Arduino, Pico ou ESP32 » du manuel.

## Nouveau v0.51.0 : le PCB se fait dans la discussion, et la simulation montre le circuit en marche

- **Dans la discussion** : « crée un PCB qui… » lance tout dans la réponse, sans ouvrir l'atelier. Le circuit, la simulation, le schéma, la carte et les fichiers y arrivent étape par étape.
- **Corriger en parlant** : « ajoute un interrupteur » modifie le circuit, refait la simulation et la carte. « Annuler ce changement » rend la version d'avant. Une question comme « à quoi sert R3 ? » est posée à l'IA avec le vrai circuit sous les yeux.
- **Une simulation qui ressemble à la réalité** : avant, l'Arduino ou l'ESP32 était retiré du calcul, donc tout restait à zéro. Maintenant ses sorties fonctionnent, un bouton est appuyé, la nuit tombe, un moteur est branché, et chaque réglage se change.
  L'écran est animé et des phrases disent ce qui se passe : « Le relais K1 colle quand l'ESP32 met IO26 à 1 ».
- **Vérifications en plus** : courant de chaque broche, tension trop forte sur une entrée, température d'un régulateur, condensateur à l'envers, broche réservée aux entrées, broches de démarrage de l'ESP32.
- **Cartes ajoutées** : Arduino Uno, ESP32-S3, ESP8266, Raspberry Pi (40 broches) et Pico W. Quatre nouveaux circuits modèles.
- **Ce qu'Atlas a appris sert aussi** : les tutoriels et notes de sa mémoire sont donnés à l'IA quand ils parlent du sujet, et leurs titres sont cités.

- **82 fiches de conception** : alimentations, transistors, moteurs, bus, mesures, cartes, tracé et premier essai, écrites d'après les notices des fabricants, avec leurs liens.
  L'IA les reçoit quand elle dessine un circuit, l'atelier montre celles qui concernent ton circuit, et le chat s'en sert aussi.
- **Plus de 20 000 composants** : la recherche de l'atelier lit les bibliothèques de KiCad. Une référence écrite dans ta demande, comme « BME280 », y est cherchée toute seule.
  Atlas contrôle l'accord entre broches et pastilles, puis te rappelle de comparer avec la notice : il ne connaît pas les limites de ces composants et ne les simule pas.
- **Catalogue du commerce, facultatif** : 611 631 composants en stock chez JLCPCB le 26/12/2026, avec prix, stock et notices, téléchargés en un clic (520 Mo) puis cherchés sur ton PC.
  « Proposer les références » cherche une pièce en stock pour chaque ligne de ton circuit, compare le boîtier et estime le prix. Tes choix vont dans la liste Excel et dans un fichier pour le montage.

Dans cette version, Atlas ne lit pas ton programme : c'est toi qui dis ce que fait chaque sortie. Code : `atlas/pcb/discussion.py`, `essai.py`, `verdict.py`, `cartes.py`, `bibliotheque.py`, `catalogue.py`, `atlas/savoir/conception_*.md`. Mode d'emploi : fiche « Créer un PCB dans la discussion » du manuel.

## Nouveau v0.50.0 : Atlas apprend le dépannage électronique

- **« Savoir technique »**, dans le menu « Assistant » : 72 fiches livrées avec Atlas. Sécurité, mesures, recherche de panne, pièces équivalentes, consoles (PS1 à PS5, Xbox, Nintendo, rétro),
  PC et téléphones, appareils de la maison, cartes Arduino, ESP32 et Raspberry Pi. Chaque fiche cite ses sources avec leurs liens.
- **Dans le chat**, Atlas donne à l'IA seulement les fiches utiles à ta question. Les dangers passent avant la réponse, les fiches et les liens sont dessous. Une question sans rapport n'en reçoit aucune.
- **18 bibliothèques à télécharger**, lues ensuite sans Internet : iFixit en français (105 678 pages), Electronics Stack Exchange (325 921 pages), Arduino, Raspberry Pi, cours d'ingénierie…
  Le téléchargement se met en pause et reprend, et l'empreinte publiée par Kiwix est contrôlée avant usage.
- **Pages en anglais** : ton IA traduit les mots cherchés, lit les pages, te répond en français et donne le lien d'origine.
- **20 sites à connaître**, en sept langues, avec un bouton qui ouvre « Apprendre un site » sur l'adresse choisie.

Code : `atlas/savoir/`. Mode d'emploi : chapitre « Savoir en électronique » du manuel.

## Nouveau v0.49.0 : le noyau, tes appareils d'un coup d'œil

- **Le noyau**, au-dessus des jauges : ton PC au centre, tes appareils autour, leur charge mesurée, l'agent et le skill qui travaillent. Un clic ouvre le détail.
- **Un état clair pour chaque appareil** : calcule, prêt à calculer, télécommande seulement, en pause, pas connecté, ou visible dans Tailscale mais pas encore relié à Atlas.
- **« Mon téléphone »** dit si chaque téléphone est connecté en ce moment et s'il prête vraiment sa puissance. La page du téléphone l'affiche aussi, tout en haut.
- Une charge qu'Atlas ne peut pas mesurer reste vide : rien n'est inventé.

Code : `atlas/noyau.py` et `atlas/static/noyau.js`.

## Nouveau v0.48.0 : le mini-datacenter personnel

- **« Mini-datacenter »** (menu « Appareils connectés ») réunit PC Windows, Linux et Mac, téléphones, tablettes, Raspberry Pi et NAS. On ajoute un appareil avec un code à photographier ou une ligne à coller.
- **Une IA sur plusieurs appareils** : ses couches, ou les experts d'un modèle MoE, se posent sur d'autres machines. Atlas mesure chaque façon de faire et garde la meilleure ; en mode Automatique, un appareil qui ralentit n'est pas retenu.
- **Écriture anticipée** (décodage spéculatif) essayée aussi sur le PC seul : parfois plus rapide, avec le même texte.
- **Un appareil disparaît pendant une réponse** : Atlas recharge l'IA sans lui et continue la phrase.
- **Petits réseaux à plusieurs** : concours d'architectures et apprentissage fédéré, avec points de sauvegarde, test scellé et intégration à l'usine neuronale (DNGE) seulement en cas de progrès.
- **Relier un téléphone, corrigé** : tant que ton compte Tailscale n'a pas donné son autorisation, Atlas pouvait afficher un code sans adresse, et le téléphone ouvrait une recherche. Maintenant, **un seul bouton, « Connecter mon téléphone »**, règle le PC, ouvre la page de Tailscale quand ton accord est nécessaire, reprend tout seul, puis affiche le code. L'écran explique aussi à quoi sert ce code.
- **iPhone et Android sans installation** : onglet « Calcul » dans la page du téléphone.
- **Cinq modes**, limites par appareil (cœurs, mémoire, batterie, température, charge), arrêt d'urgence, puissance électrique mesurée ou marquée « estimée ».
- **Prêter ce PC à un autre Atlas** avec une invitation.
- À savoir : si ton IA tient déjà sur ta carte graphique, ton PC seul reste presque toujours le plus rapide. Répartir sert surtout à charger une IA trop grosse. Aucun vrai téléphone ni aucune paire de machines séparées n'a encore été essayé.

Une bibliothèque de plus, installée toute seule par la mise à jour : numpy (licence BSD), pour entraîner les petits réseaux environ cent fois plus vite.

Code : `atlas/parc/`, `atlas/static/parc.js` et `atlas/static/telephone-calcul.js`. Mode d'emploi : chapitre « Mini-datacenter » du manuel.

## Nouveau v0.47.2 : l'Atelier PCB refuse les cartes dangereuses

- **Le défaut** : une carte décrite par l'IA envoyait le 220 V de la prise sur un régulateur prévu pour 35 V, et Atlas donnait quand même ses fichiers Gerber.
- **Bloqué maintenant, sans dépendre de l'IA** : le courant d'une prise, un fil à plus de 60 V, une puce qui reçoit plus de volts que sa fiche ne permet, un régulateur trop chargé, un composant relié d'un seul côté.
- **Les cartes déjà faites sont contrôlées de nouveau** : une carte dangereuse passe en « À corriger » et ses fichiers ne sont plus donnés.
- **L'IA reçoit la consigne** de prévoir un bloc d'alimentation du commerce, même si la demande parle du 230 V.

Les contacts d'un relais peuvent encore aller vers un bornier 230 V, avec l'accord écrit. Code : `atlas/pcb/limites.py`. Mode d'emploi : fiche « Circuits en 230 V ou avec une batterie au lithium » du manuel.

## Nouveau v0.47.1 : KiCad se télécharge de nouveau

- **Le téléchargement de KiCad échouait** au premier contact avec github.com (« certificate verify failed »), environ une fois sur deux selon le lancement d'Atlas.
  Windows peut garder deux certificats de la même autorité, dont un ancien signé par une autorité absente du PC : Python 3.12 refusait le site quand il tombait sur celui-là.
- **Tous les téléchargements d'Atlas** suivent maintenant la règle de Python 3.13, qui n'a pas ce défaut. Un site inconnu, expiré ou au mauvais nom est toujours refusé.
- **Si un certificat est vraiment refusé**, Atlas l'écrit en français et dit quoi vérifier.
- **La voix Kokoro s'installe de nouveau** : son archive avait été remplacée le 26/12/2026 chez son éditeur, et Atlas la refusait. Il prend maintenant une version figée des mêmes fichiers.

Code : `atlas/tls.py`. Mode d'emploi : fiche « Un téléchargement échoue » du manuel.

## Nouveau v0.47.0 : un dossier entier dans la mémoire

- **« Choisir un dossier »**, dans « Enrichir la mémoire » : Atlas lit tous les fichiers du dossier et de ses sous-dossiers, avec une barre d'avancement et un bouton « Arrêter ».
- **Chaque connaissance porte le chemin du fichier**, par exemple « Notices/Cuisine/four.pdf » : deux fichiers du même nom ne se confondent pas.
- **Choisir de nouveau le même dossier** ajoute seulement ce qui est nouveau ou modifié. Rien n'est remplacé ni supprimé.
- **Les fichiers non lus** sont listés à la fin, avec la raison : vidéo, mot de passe, plus de 8 Mio…

Mode d'emploi : fiche « Importer des documents » du manuel.

## Nouveau v0.46.0 : les options du message se cachent

- **Un seul bouton « Options »** sous la zone de texte montre le modèle, Internet, la réflexion, la mémoire, le niveau, le mode, le style, l'agent et le reste. Il remplace « Plus d'options ».
- **Cachées au départ**, elles se recachent dès que tu cliques dans ton message, que tu écris ou que tu appuies sur Échap. La zone de texte prend moins de place, même en Mode expert.
- **À côté du bouton**, Atlas écrit l'IA choisie et seulement ce que tu as changé : « Recherche approfondie », « Réflexion », « Extrême »…

Code : `chatOptions` et `optionsNow` dans `atlas/static/app.js`. Mode d'emploi : fiche « Ouvrir et cacher les options du message » du manuel.

## Nouveau v0.45.0 : de belles pages web

- **L'IA écrit le contenu, Atlas fait le design** : couleurs, polices, dessins, icônes et animations sont fournis par Atlas. Même une petite IA donne une page soignée, et rien n'est chargé sur Internet.
- **Trois versions** de chaque nouvelle page, dans trois styles. Une case suffit pour ne plus les proposer.
- **« Design »** : 18 styles, couleurs, polices, fond, animations, clair et sombre. Les couleurs peuvent venir d'un logo, d'une photo ou d'un site que tu aimes.
- **« Retoucher »** : clique dans la page pour changer un texte, une photo, une couleur, un lien ou l'ordre. Annuler et rétablir.
- **« Ajouter »** : 13 blocs prêts (galerie, tarifs, avis, questions, plan d'accès, formulaire…) et des sites de plusieurs pages, avec menu commun et téléchargement complet.
- **Un contrôle** du contraste, du téléphone et des débordements, avec « Corriger » sans IA et « Améliorer avec l'IA ».
- **Skill « Belle page web »** et agent Design choisis d'office pour une page web.
- **Mise à jour plus sûre** : si l'ancienne version mise de côté disparaît pendant une mise à jour, Atlas la reprend dans sa sauvegarde et s'ouvre toujours. Avoir déjà la dictée ne fait plus échouer les vérifications.
- À savoir : le formulaire passe par la messagerie du visiteur, le plan d'accès est un dessin avec un lien, et les avis sont à remplir toi-même.

Code : `atlas/page/` et `atlas/static/atelier.js`. Mode d'emploi : chapitre « Pages web et sites » du manuel.

## Nouveau v0.44.0 : télécharger ses fichiers, compressés ou non

- **Format au choix** sur chaque bouton « Télécharger » : le fichier tel quel, ou compressé en 7z (par défaut), en ZIP, ou en RAR si WinRAR est installé.
- **Dossier au choix** : Téléchargements par défaut, ou un autre dossier choisi au moment du téléchargement.
- **Paramètres, « Téléchargements »** : le format et le dossier de départ. « Garder ces choix et ne plus me demander » enregistre ensuite en un clic.
- **Mes fichiers** : chaque fichier se télécharge, seul ou avec d'autres dans une seule archive.
- **« Tout télécharger »** et les projets du Studio arrivent dans un dossier, ou dans une archive.
- Un fichier déjà présent n'est jamais remplacé, et « Ouvrir le dossier » montre le résultat.

Code : `atlas/telechargement.py` et `atlas/static/telecharger.js`. Mode d'emploi : fiches « Télécharger un fichier, compressé ou non » et « Choisir le dossier des téléchargements » du manuel.

## Nouveau v0.43.0 : le code s'ouvre à droite

- **« Ouvrir à droite »** sur chaque bloc de code de la discussion : le programme s'affiche en grand, à côté, avec ses numéros de ligne et ses couleurs.
- **Les longs programmes** (plus de 30 lignes) sont raccourcis dans la discussion. Le code entier s'ouvre à droite, ou se déplie sur place.
- **Un menu** passe d'un bloc à l'autre et d'une version à l'autre. Si le panneau montre du code, la nouvelle version s'y affiche à la fin de la réponse.
- **Dans le panneau** : exécuter dans le bac à sable avec le résultat dessous, envoyer au Studio, couper les longues lignes, copier, télécharger, agrandir. Échap le ferme.
- **À côté du panneau**, la barre du haut et les réglages du message se resserrent au lieu de se chevaucher.

Code : `atlas/static/code.js`. Mode d'emploi : fiche « Ouvrir le code à droite » du manuel.

## Nouveau v0.42.0 : une mise à jour visible et plus courte

- **La fenêtre d'Atlas montre l'avancement** : téléchargement, sauvegarde, remplacement, vérification. Avant, rien ne bougeait à l'écran pendant plusieurs minutes.
- **Une vérification courte** : Atlas contrôle l'essentiel de la nouvelle version, et remet l'ancienne en cas de problème. Les 900 tests, déjà lancés sous Windows avant chaque publication, ne tournent plus sur ton PC. `python -m atlas.updater apply --tests-complets` les relance si tu le veux.
- Ce progrès se voit à partir de la mise à jour **suivante** : celle vers la 0.42.0 est encore faite par l'ancien système.

Mode d'emploi : fiche « Mettre Atlas à jour » du manuel.

## Nouveau v0.41.0 : un apprentissage web approfondi

- **Lecture approfondie de tes thèmes** : l'IA locale lit les pages entières, au lieu de garder le début du texte, et suit les liens qui parlent de ton thème, sans quitter le site.
- **Schémas et photos** regardés par une IA locale qui voit.
- **Fiches de savoir-faire** par thème et par site, que le chat consulte en premier. Une visite suivante continue plus loin et ajoute des fiches.
- **Ce qu'Atlas étudie** : les pages, les images, les fiches et la raison de chaque page écartée, avec « Arrêter la lecture » et « Oublier cette visite ».
- **Lire un de ces sites en entier** : chaque site de ta liste peut partir dans « Apprendre un site ».
- **Au premier démarrage**, la lecture approfondie est cochée et un cycle passe à 20 pages au moins. La décocher redonne la collecte simple, utilisée aussi quand aucune IA locale n'est prête.

Code : `atlas/veille.py`. Mode d'emploi : chapitre « Explorateur et apprentissage web » du manuel.

## Nouveau v0.40.0 : tout installé dès la première fois, et tout retiré à la fin

- **L'installeur met tout** : quatre cases de plus, cochées d'office. Dictée, navigateur d'Atlas, contrôle du PC et 7-Zip ; WSL 2 et Docker ; KiCad ; Tailscale. Décoche ce qui ne te sert pas.
- **Redémarrage proposé à la fin** si WSL 2 ou Docker en ont besoin. Atlas se rouvre ensuite et termine seul.
- **Python 3.12 pour Atlas**, même si ton PC a une version plus récente : la dictée n'existe pas pour Python 3.15. Un Atlas déjà installé y passe en relançant le Setup, sans toucher à tes données.
- **« Tout installer » et « Vérifier & réparer »** connaissent aussi 7-Zip, le navigateur, KiCad et Tailscale, et signalent les modules d'entraînement qui manquent.
- **Dictée prête tout de suite** : son modèle est téléchargé à l'installation, plus à la première phrase.
- **Une installation ne se bloque plus** à cause d'un seul test ou d'une fenêtre qui attend une touche. L'essentiel est vérifié ; la suite complète reste dans `TESTER.bat`.
- **Désinstallation** : Tailscale et les copies « IA d'Atlas » sont proposés, et l'accès de ton téléphone est toujours refermé.

Mode d'emploi : chapitre « Logiciels installés avec Atlas » du manuel.

## Nouveau v0.39.0 : tes skills et tes agents, en une phrase et un clic

- **Dans la discussion** : « Crée un agent qui relit mes devis ». Atlas rédige la fiche, « Ajouter à Atlas » l'intègre et l'active. « Retirer » la met dans la corbeille.
- **« En faire un skill »**, sous une réponse, ajoute maintenant la méthode en un seul clic.
- **Formulaire guidé** : modèles prêts à remplir, noms écrits normalement et bouton « Essayer » qui n'enregistre rien.
- **Depuis un fichier** : glisse un `.md` ou un `.zip` dans « Skills & agents ». Tout arrive éteint, sans programme.
- **Des agents qui agissent** : chacun a ses skills, son IA et ses droits maximum. Il se choisit dans le chat, dans « Confier un travail » et dans les tâches programmées.
- **Tes skills servent aussi dans « Confier un travail »**, même sans choisir d'agent.
- **Garde-fou écrit dans le code** : un agent écrit par Atlas ne peut ni modifier tes fichiers ni agir sur ton PC avant que tu le permettes, et aucun agent ne peut s'ajouter un droit.

Code : `atlas/createur.py`. Mode d'emploi : chapitre « Skills et agents » du manuel.

## Nouveau v0.38.0 : une miniature pour chaque fichier de la discussion

- **Les fichiers que tu joins** montrent leur contenu : première page d'un Word, d'un LibreOffice, d'un RTF ou d'un livre EPUB, grille d'un Excel ou d'un CSV, première diapositive d'un PowerPoint, liste du contenu d'une archive, texte ou code mis en page.
- **Les fichiers créés par Atlas** aussi, au-dessus de leur texte. Un clic agrandit la miniature. « Voir le texte écrit par Atlas » déplie le contenu complet.
- **Dessins et circuits** : dessins SVG, cartes et schémas KiCad, couches de fabrication Gerber et perçages.
- **Pages HTML** : la page est montrée en réduction, sans lancer ses scripts ni appeler Internet.
- **Conversations déjà enregistrées** : les miniatures qui manquaient sont faites à l'ouverture.
- Tout est dessiné sur ton PC, sans Office ni LibreOffice : le contenu est le bon, mais la mise en page peut différer un peu du vrai document. Les très anciens Word et PowerPoint (.doc, .ppt) demandent toujours LibreOffice.

Code : `atlas/miniatures.py`. Mode d'emploi : chapitre « Discuter avec Atlas » du manuel.

## Nouveau v0.37.0 : apprendre un site entier

- **« Apprendre un site »**, dans Apprentissage : colle un lien, et Atlas lit tout ce site (rubriques, discussions jusqu'à la dernière page, tutoriels, cours, PDF).
- **Il ne sort jamais du site** : aucun moteur de recherche, et tout lien ou redirection vers un autre site est refusé par le code. Fini, les détours par Wikipédia.
- **Schémas et photos** regardés par une IA locale qui voit, sans rien envoyer.
- **Un savoir-faire** : des fiches par thème (pannes, causes, mesures, solutions, méthode, sources) et une conclusion. Le chat les consulte en premier.
- **Pause et reprise**, même après un redémarrage du PC, heures de travail au choix, temps restant affiché, « Chercher les nouveautés » et « Oublier ce site ».
- **Explorateur corrigé** : un lien collé dans l'Explorateur ouvre « Apprendre un site » au lieu de partir chercher sur tout le web.
- Les anciens sites français qui n'utilisent pas l'alphabet UTF-8 sont maintenant lus avec leurs accents.

Code : `atlas/site_web.py`. Mode d'emploi : chapitre « Explorateur et apprentissage web » du manuel.

## Nouveau v0.36.1 : deux corrections

- **Archives RAR** : un fichier que l'outil de Windows 10 n'arrive pas à lire n'est plus oublié sans le dire. Atlas passe par 7-Zip s'il est installé, sinon il prévient.
- **Travaux confiés** : un nom réservé par Windows (« CON », « nul.txt »…) reçoit un refus clair. L'accès était déjà bloqué, mais avec une erreur brute de Windows 10.

## Nouveau v0.36.0 : Atlas agit, et construit ses propres réflexes

- **Confier un travail** : un but, un dossier, et Atlas agit étape par étape. Il montre son plan, contrôle son résultat et tient un journal. « Annuler les changements » remet le dossier comme avant. Il crée aussi des PDF et des archives.
- **Tâches programmées** : tous les jours, certains jours, toutes les x heures ou une fois, avec rattrapage si le PC était éteint. Une phrase dans le chat suffit pour en préparer une. Rappels simples aussi.
- **Il apprend de tes avis** : « Bon résultat » garde la méthode, « À revoir » garde ta remarque. Après trois réussites, il propose un skill.
- **Réflexes** : Atlas crée lui-même de petits réseaux de neurones avec tes corrections, les essaie en silence, et ne les propose que s'ils battent sa méthode habituelle sur des cas nouveaux.
- **Google** : lire Gmail, Agenda et Drive avec une clé à toi ; écrire seulement après ton accord, à chaque fois.
- **Navigateur et logiciels** : une fenêtre à part pour les sites de ta liste, et les logiciels Windows que tu autorises un par un.
- **Téléphone** : discuter, suivre un travail et donner un accord, par le lien chiffré de Tailscale.
- **Connecteurs en ligne**, images renvoyées par un outil, et **packs** de skills, d'agents et de connecteurs.
- **Conversation éphémère** et **partage** d'une conversation dans une page web que tu envoies toi-même.
- **Garde-fous écrits dans le code** : Atlas ne peut ni changer ses droits, ni sa liste de sites et de logiciels, ni son journal. Le texte d'une page ou d'un mail n'est jamais un ordre.

Code : `atlas/agent.py`, `atlas/agent_outils.py`, `atlas/taches.py`, `atlas/reflexes.py`, `atlas/plus.py`. Essai sous Windows : `outils/agent_windows.py`. Mode d'emploi : chapitres « Confier un travail à Atlas », « Accès d'Atlas » et « Les réflexes » du manuel.

## Nouveau v0.35.0 : l'Atelier PCB

- **D'une phrase à la carte électronique** : l'IA locale décrit le circuit, tu le relis, KiCad dessine le schéma, place les composants, trace les pistes et contrôle le tout.
- **Fichiers pour le fabricant** : ZIP Gerber, perçages, positions, liste des composants, schéma en PDF et projet KiCad.
- **Simulation** : tensions et courants avec des courbes, LED ou résistance en surcharge signalée.
- **Depuis une image** : une IA qui voit recopie le schéma. C'est un brouillon, à comparer ligne par ligne avant toute fabrication.
- **8 circuits modèles** : clignotant, alimentation 5 V, prise USB-C, ESP32 avec capteur, relais, moteur, détecteur de nuit, Arduino Nano.
- **KiCad et le traceur Freerouting installés en un clic**, avec signature et empreinte vérifiées. La désinstallation d'Atlas sait les retirer.
- **Garde-fous** : pas de Gerber tant que KiCad trouve une erreur ; avertissement et accord écrit pour le 230 V et le lithium.
- **Dans le chat**, demander un PCB propose l'atelier au lieu d'une réponse « je ne peux pas ».
- Les photos de téléphone sont maintenant montrées dans le bon sens aux IA qui voient.

Code : `atlas/pcb/`. Essai réel : `outils/pcb_essai.py`. Mode d'emploi : chapitre « Atelier PCB » du manuel.

## Nouveau v0.34.0 : de vrais PDF, et tous les formats de documents

- **PDF réparés** : Atlas écrivait du texte dans un fichier nommé `.pdf`, illisible. Il fabrique maintenant un vrai PDF : titres, listes, tableaux, code, accents, numéros de page.
- **Plus de faux fichiers** : un format qu'Atlas ne sait pas fabriquer (`.doc`, `.png`, `.mp3`…) est refusé, avec le format le plus proche en un clic.
- **Créer aussi** : LibreOffice (`.odt`, `.ods`, `.odp`), RTF, EPUB, ZIP, 7z, TAR et GZ. Un RAR se crée seulement si WinRAR est installé.
- **Lire aussi** : le contenu des ZIP, RAR, 7z, TAR, GZ, BZ2 et XZ, les EPUB, les anciens Excel, les PDF scannés, et les `.doc` et `.ppt` si LibreOffice est installé. Les accents des RTF sont corrigés.
- **Scans et photos** : Windows lit le texte lui-même, sans rien installer. RapidOCR ne s'installait plus avec les versions récentes de Python.
- **Mot de passe** : demandé pour un PDF ou une archive protégés, utilisé une fois, jamais gardé.
- **Deux boutons** sous les réponses : « Exporter en PDF » et « Tout télécharger en ZIP ».
- **Mémoire locale** : elle accepte les mêmes documents que le chat.

Code : `atlas/documents.py`, `atlas/archives.py`, `atlas/ocr_windows.ps1`. Nouveaux modules : ReportLab et xlrd (licences BSD).

## Nouveau v0.33.0 : le Laboratoire neuronal

- **Fabriquer une variante d'une IA**, sans toucher à l'originale : l'alléger (quantification), la mélanger avec une cousine, ou lui retirer des couches.
- **Les mêmes 48 questions pour les deux**, avec le même moteur, corrigées sans l'avis d'une IA : calcul, logique, connaissances, français, code, consignes. Vitesse et taille aussi.
- **Les refus sont comptés à part** : ils ne changent jamais la note.
- **Trois réglages d'un coup** : Atlas les essaie et désigne le meilleur. L'historique garde tous les résultats.
- **Adopter** une variante la met par défaut, puis Atlas la vérifie en service. Si elle régresse, il remet l'IA précédente tout seul.
- **Outils étudiés** : la liste dit ce qui est intégré (llama.cpp, recettes de MergeKit), ce qui est ailleurs (LoRA) et ce qui ne l'est pas (Heretic, Unsloth, lm-evaluation-harness), et pourquoi.
- Le labo travaille dans un programme à part, en priorité basse, et s'arrête avec « Tout arrêter ».

Code : `atlas/neurolab.py`, `atlas/neurolab_worker.py`, `atlas/neurolab_tests.py`. Mode d'emploi : chapitre « Laboratoire neuronal » du manuel.

## Nouveau v0.32.0 : ranger ses IA où l'on veut, et protéger son PC

- **« Où sont mes fichiers »** : dossier, taille et place libre des IA, des archives, de l'entraînement et des données.
- **Déplacer les IA d'Ollama** sur un autre disque, sans les retélécharger : chaque poids est vérifié par son empreinte, le moteur doit retrouver toutes les IA, sinon
  l'ancien dossier est gardé. L'ancienne copie n'est effacée qu'à ta demande.
- **Disque débranché** : Atlas demande de le rebrancher au lieu d'ouvrir un dossier vide.
- **Copie rapide** sur ce PC d'une IA du second moteur rangée sur un NAS ou un disque externe.
- **Protection du PC** : limites de température et de mémoire vive. Au-delà, Atlas fait « Tout arrêter » et dit pourquoi.
- **Réseau de calcul** : une demande ne part qu'aux PC prêts, et le plus rapide relit.
- Limite : Windows ne donne pas la température du processeur aux programmes.

Code : `atlas/stockage.py`, `atlas/protection.py`. Mode d'emploi : fiches « Déplacer les IA sur un autre disque » et « Protéger mon PC de la chaleur ».

## Nouveau v0.31.0 : la bonne IA pour chaque demande, et des IA qui se relisent

- **« Qui fait quoi »** : en « Automatique », Atlas reconnaît douze sujets (programmation, Arduino, PCB, électronique, maths, traduction…) et prend l'IA installée la
  mieux placée. Tu peux donner une IA à chaque sujet, ou couper ce choix. Le Studio s'en sert aussi.
- **« Travail à plusieurs »** : une IA prépare, une autre répond, une autre relit, et la réponse est corrigée si besoin. Un petit programme Python ou JavaScript est
  essayé dans Docker. Tu vois qui a fait quoi, et la première réponse est gardée.
- Une IA sans refus n'est jamais choisie d'office. Une IA choisie à la main dans le chat reste celle qui répond.
- Limites : le sujet est reconnu par mots-clés, et la force d'une IA est estimée. Ce partage du travail n'est pas un modèle MoE.

Code : `atlas/routeur.py`, `atlas/collaboration.py`. Mode d'emploi : fiches « Qui fait quoi » et « Le travail à plusieurs ».

## Nouveau v0.30.0 : un menu à sept entrées, un thème sombre et « Tout arrêter »

- **Menu** : Assistant, Mes IA, Catalogue IA, Apprentissage, Appareils connectés, Laboratoire IA, Paramètres. Aucun outil n'est retiré.
- **Mode expert** : les outils et réglages avancés sont à un clic, ou toujours visibles si tu le coches.
- **Thème sombre**, clair, ou comme Windows.
- **« Tout arrêter »** : réponse, téléchargement, Studio, Explorateur, Professeur, Examen, veille, entraînement et voix, puis la mémoire est rendue.
- **Mes IA installées** : démarrer ou décharger une IA, choisir celle par défaut, en comparer deux avec la même question.
- **Apprentissage** : des étiquettes séparent les souvenirs, les neurones et les essais expérimentaux.

Code : `atlas/interface.py`, `atlas/arret.py`. Mode d'emploi : fiches « Où se trouve chaque outil ? », « Tout arrêter d'un coup » et « Comment Atlas apprend vraiment ».

## Nouveau v0.29.0 : un second moteur, et Qwen4

- **Second moteur** : llama.cpp fait tourner les IA qu'Ollama ne sait pas installer. Atlas choisit le bon moteur et l'installe tout seul (30 Mo,
  version figée, empreinte vérifiée). Il marche avec les cartes AMD, NVIDIA et Intel, par Vulkan.
- **Qwen4 35B**, normale ou sans refus, est installable. Atlas indique la place sur le disque et celle en mémoire : une table de 11,5 Go reste
  sur le disque, et deux versions de Qwen4 la partagent quand elles viennent du même fichier.
- **Une IA déjà sur un disque** : colle le chemin d'un fichier GGUF (autre disque, NAS, LM Studio). Rien n'est copié. Un disque débranché ne fait
  pas perdre l'IA.
- **Format d'origine** : les IA de ce moteur sont gardées telles que publiées, sous leur vrai nom, dans le dossier « Fichiers d'origine ».
- **Comme les autres IA** : reprise du téléchargement, essai réel, mises à jour, suppression, réflexion, images et connecteurs.
- **Une seule IA en mémoire** : un moteur rend la place avant que l'autre ne charge son IA.
- Limite : ce moteur ne sert ni aux variantes Atlas, ni à l'entraînement, ni au classement des skills par le sens.

Code : `atlas/llamacpp.py`, `atlas/gguf_file.py`. Mode d'emploi : fiches « Le second moteur » et « Utiliser une IA déjà sur un disque ».

## Nouveau v0.28.0 : un catalogue ouvert, et des IA qui restent à jour

- **« La meilleure IA pour mon PC »** : trois modes, Économique, Équilibré et Performance maximale. Ils changent l'IA conseillée et la mémoire utilisée.
- **Sélection d'Atlas** avec des IA récentes (Qwen3.5, Gemma 4, Qwen3.8), en vert, orange ou rouge selon le PC. Elle est relue sur Internet : une
  nouvelle IA peut y arriver sans mettre Atlas à jour.
- **Recherche sur Hugging Face** : tailles réelles, licence, version conseillée. Les éditeurs et dépôts s'ajoutent depuis l'écran, ainsi qu'une IA d'Ollama.
- **Mises à jour des IA** : Atlas compare tes IA à celles publiées, une fois par jour ou sur demande. Il propose, tu décides. L'ancienne version est
  gardée, et remise si la nouvelle ne répond pas.
- **Fichiers d'origine** : chaque IA peut être rangée sous son vrai nom, au format GGUF publié, dans le dossier de ton choix. Sur le même disque, cela
  ne prend pas de place en plus.
- **IA sans refus** : « Utiliser » choisit laquelle répond aux niveaux « Non censuré » et « Extrême ». Elles ne sont jamais choisies d'office.
- Limite : une IA découpée en plusieurs fichiers, comme Qwen4 35B, demande un autre moteur, prévu dans la prochaine version.

Code : `atlas/hub.py`, `atlas/originals.py`, `atlas/catalogue_ia.json`. Mode d'emploi : chapitre « Modèles » du manuel.

## Nouveau v0.27.0 : installer une IA sans surprise

Avant, il fallait démarrer le moteur soi-même, une coupure faisait tout recommencer, et une IA pouvait être annoncée « disponible » sans répondre.

- **Moteur démarré tout seul** : installer une IA lance le moteur s'il est arrêté. Plus de message « Démarre le moteur d'abord ».
- **Quantité, vitesse et temps restant** pendant le téléchargement, avec un bouton « Annuler ».
- **Reprise** : après une coupure, Atlas réessaie plusieurs fois. Si Atlas se ferme, le téléchargement continue à la prochaine ouverture, là où il
  en était. Après un échec durable, « Reprendre » garde la partie reçue.
- **Vraie question avant « Installé »** : l'IA doit répondre. Sinon Atlas le dit, avec la raison en français, et ne la choisit pas dans le chat.
- **« Tester »** dans « Mes IA installées » : pose une question à une IA et mesure sa vitesse. Le résultat est oublié si l'IA change.
- **« Moteur des IA »** dans « Vérifier & réparer » : moteur, port, dossier, Internet, réglages de Windows et dernières erreurs, contrôlés pour de vrai.
  « Réparer automatiquement » installe ce qui manque, relance un moteur figé et reprend le téléchargement.

Code : `atlas/installation.py`, `atlas/engine_report.py`. Mode d'emploi : fiches « Un téléchargement échoue » et « Contrôler et réparer le moteur des IA ».

## Nouveau v0.26.0 : retenir ce que montre une image

- **« Retenir cette image »**, sous une réponse sur une image : tu vérifies et corriges le texte, puis Atlas le garde dans « Mémoire locale ».
  Toutes les IA locales peuvent s'en servir ensuite, sans la photo. Il se modifie et se supprime comme les autres notes.
- **Seul ce clic compte** : une réponse sur une image n'alimente plus les souvenirs automatiques, la mémoire de projet, les leçons des IA
  en ligne ni ACEE, car une IA peut mal lire une image. Ce que la personne écrit elle-même continue de les alimenter.

Code : `atlas/vision.py` (`about_image`), `atlas/static/app.js` (`rememberImage`). Mode d'emploi : fiche « Retenir ce que montre une image ».

## Nouveau v0.25.0 : Atlas voit les images

Avant, sans modèle de vision installé, l'IA de texte répondait « je n'ai pas de vision ». L'explication était cachée dans « Remarques ».

- **Installation en un clic** : si aucune IA installée ne voit, Atlas le dit tout de suite et propose le modèle adapté au PC, avec sa taille.
  Rien n'est téléchargé sans ce clic. « Regarder l'image » reprend ensuite la même question avec la même image.
- **Installation automatique** : un nouveau PC reçoit ce modèle au premier démarrage, avec l'accord unique donné dans l'installeur. « Tout installer »
  l'ajoute aussi, taille affichée. Il est ignoré si la mémoire ou la place manque. Une fois installé, chaque image est regardée directement.
- **Choix du modèle** : Qwen3-VL (licence Apache 2.0, gratuit), 2B (1,9 Go), 4B (3,3 Go) ou 8B (6,2 Go).
  Le 8B n'est conseillé qu'avec une carte NVIDIA d'au moins 10 Go : sur AMD, un
  [défaut connu](https://github.com/ggml-org/llama.cpp/issues/21750) peut le faire planter sur une grande image.
- **Retour automatique** : le modèle de vision ne répond qu'aux messages avec une image. Le modèle habituel reprend ensuite.
- **Réponses plus justes** : le modèle de vision reçoit une consigne courte. Avec la consigne complète, il répondait par une page web.
- **Régénérer et Modifier** gardent les fichiers joints. Une image dont le texte a été lu (OCR) reste utilisable sans modèle de vision.

Code : `atlas/vision.py`, `atlas/server.py`. Mode d'emploi : fiche « Faire lire une image à Atlas ».

## Nouveau v0.24.0 : glisser des fichiers, avec miniatures

Avant, seul le trombone marchait et un fichier joint n'affichait que son nom.

- **Glisser-déposer** : dépose jusqu'à 10 fichiers n'importe où sur le chat. **Ctrl+V** colle une capture d'écran.
- **Miniatures** avant l'envoi, puis dans la conversation : l'image elle-même, la première page d'un PDF, l'aperçu enregistré dans un PowerPoint
  ou un document LibreOffice, sinon le début du texte ou du tableau. Un clic agrandit. Tout est calculé sur le PC.
- **Fichiers glissés pendant une réponse** : ils restent en attente pour le message suivant.
- **Après la mise à jour**, ferme puis rouvre Atlas une fois : le glisser-déposer demande la nouvelle fenêtre `Atlas-IA.exe`.
- Les messages envoyés avant cette version gardent seulement le nom de leurs fichiers.

Nouveau module : `pypdfium2` (moteur PDF de Chrome, licences BSD-3 et Apache 2.0), installé avec la mise à jour. Code : `atlas/files.py`, `atlas/static/app.js`.
Mode d'emploi : fiche « Joindre un fichier ou une image ».

## Nouveau v0.23.0 : désinstallation complète

Avant, désinstaller Atlas posait une seule question et laissait Ollama, Docker, WSL, Python, les modèles et le cache de la fenêtre.

- **Tes données, type par type** : discussions, souvenirs, projets, fichiers créés, apprentissage, skills, réglages et clés, sauvegardes.
  Garder (choix de départ), exporter puis retirer, ou supprimer.
- **Modèles et logiciels** : Atlas sépare ce qu'il a installé de ce qui était déjà là. Il prévient si d'autres modèles, conteneurs ou systèmes
  Linux s'en servent, et ne les coche alors pas.
- **Export vérifié** avant toute suppression, lisible sans Atlas pour les discussions et les souvenirs.
- **Reprendre mes données**, dans « Vérifier & réparer » : ajoute un export à une nouvelle installation, sans rien écraser.

Code : `atlas/uninstall.py`, `atlas/uninstall_ui.py`, `atlas/mesdonnees.py`, `installeur/atlas.iss`. Mode d'emploi : fiche « Désinstaller Atlas ».

## Nouveau v0.22.1 : mises à jour sans clé GitHub

- Le dépôt d'Atlas est public : ni le Setup ni les mises à jour ne demandent plus de jeton GitHub.
- La page « Mises à jour automatiques » du Setup disparaît. Un `.env` déjà présent n'est pas modifié.
- Un ancien jeton expiré ou limité à un autre dépôt ne bloque plus les mises à jour : Atlas réessaie sans lui.

## Nouveau v0.22.0 : trois niveaux dans le chat

Le menu **Niveau**, sous le message, règle la liberté de ton. Il revient à « Normal » à chaque ouverture.

| Niveau | Ce qui change |
|---|---|
| **Normal** | Le modèle choisi répond, avec ses refus habituels |
| **Non censuré** | Un modèle local sans refus aborde presque tous les sujets, sans morale ; un danger réel est encore signalé |
| **Extrême** | Le même modèle, sans avertissement ni détour. Une confirmation est demandée et le bandeau devient rouge |

- **Taille adaptée au PC** : de 0.6B (0,4 Go) à 30B (19 Go), selon la carte NVIDIA ou AMD, ou la mémoire vive sans carte. Atlas recalcule si le
  matériel change et propose une autre taille. Rien n'est téléchargé sans accord.
- **Modèles** : Qwen3 « abliterated » de [huihui_ai](https://ollama.com/huihui_ai/qwen3-abliterated), licence Apache 2.0. Ils se trompent plus souvent
  et ne préviennent pas toujours d'un danger : vérifie ce qui est important.
- **Limites gardées à tous les niveaux** : le modèle a pour consigne de refuser d'aider à causer un tort grave à quelqu'un (armes, virus, piratage
  d'autrui) et tout contenu sexuel impliquant un mineur. C'est une consigne, pas un verrou : un modèle peut ne pas la suivre.
- **Réservé au chat** : « Automatique », le Professeur, l'explorateur, le Labo, le Studio, la mémoire et l'entraînement n'utilisent jamais ce modèle.
  Les connecteurs demandent alors ton accord à chaque appel.
- **Premiers pas** : une nouvelle étape explique les trois niveaux, ce qui reste protégé et pourquoi.

Code : `atlas/uncensored.py`. Mode d'emploi : fiche « Le niveau » du manuel intégré.

## Nouveau v0.22.0 : belles voix

Menu **Belles voix** : « Lire » peut utiliser une voix naturelle, sur ton PC et sans Internet une fois installée. Des extraits s'écoutent avant tout téléchargement.

| Voix | Taille | Où elle tourne | Pour qui |
|---|---|---|---|
| **Kokoro** | 0,4 Go | Processeur | Tous les PC : la carte reste libre pour l'IA |
| **Qwen3-TTS** | 2,3 Go | Carte graphique AMD, NVIDIA ou Intel (Vulkan) | Voix plus expressive, et « Ma voix » |

- **Une seule installée à la fois** : la nouvelle remplace l'ancienne automatiquement. L'ancienne n'est supprimée qu'une fois la nouvelle téléchargée,
  vérifiée et essayée. En cas d'échec ou d'annulation, rien ne change. Les voix de Windows restent en secours.
- **Ma voix** : Qwen3-TTS imite un court enregistrement, avec accord obligatoire. Il reste sur le PC et s'efface d'un bouton.
- **Mémoire** : la voix est déchargée après trois minutes sans lecture. Si la carte est déjà pleine, Atlas lit avec la voix de Windows.
- **Correction** : la dictée ne marchait plus sur les installations récentes (bibliothèque audio PyAV 19 incompatible). « Vérifier & réparer » le détecte et le répare.

Code : `atlas/speech.py`, `atlas/speech_worker.py`. Essai réel : `python -m atlas.speech kokoro` ou `qwen`.

## Nouveau v0.22.0 : « Mes IA installées »

- **Nouvelle page** dans le menu : la taille de chaque IA, la place totale, celle qui est en mémoire et celle choisie dans le chat.
- **Poubelle rouge** : supprime une IA après une question qui indique la place libérée. Atlas la décharge d'abord et prévient si c'est la dernière.
- **Disquette** : installe une IA, puis la choisit dans le chat dès la fin du téléchargement. Même bouton dans le catalogue.
- **Fichiers partagés** : `atlas-dense:8b` et `qwen3:8b` utilisent le même fichier. Atlas compte la place une seule fois et propose de supprimer les deux.
- La suppression est refusée pendant une réponse, un projet du Studio, un entraînement ou un téléchargement.
- Une IA installée n'en remplace jamais une autre : tu peux en garder plusieurs.

Code : `atlas/installed.py`. Mode d'emploi : fiches « Mes IA installées » et « Supprimer une IA du PC » du manuel.

## Nouveau v0.22.0 : installation entièrement automatique, logiciels expliqués

- **Tout installer** enchaîne aussi WSL 2, Docker Desktop et ses images. Sans winget, Atlas télécharge les installateurs officiels (python.org, ollama.com, docker.com) et vérifie leur signature avant de les lancer.
- Si Windows doit redémarrer, le bouton « Redémarrer maintenant » le fait (annulable une minute). Atlas se rouvre seul après et finit : il démarre Docker, attend qu'il réponde et télécharge les images.
- La virtualisation coupée dans le BIOS est détectée : Atlas n'essaie pas WSL ni Docker pour rien et explique comment l'activer.
- Restent à toi : la fenêtre d'autorisation de Windows et le contrat de Docker à son premier lancement.
- Nouveau chapitre du manuel, **Logiciels installés avec Atlas** : 15 fiches (à quoi sert chaque logiciel, sa taille, ce qui manque sans lui, comment le retirer), dont 5 pour Docker (installation pas à pas, contrat et licence, images, pannes courantes, virtualisation). Un « i » sur chaque ligne de « Tout installer » ouvre la fiche du logiciel.
- L'installeur installe Python même sans winget.
- **Premier démarrage sans Ollama** : Atlas s'ouvre toujours. Si la case « Ollama et modèle » a été cochée dans l'installeur (et la taille acceptée), il installe Ollama, le démarre et télécharge l'IA conseillée tout seul. Sinon, ou si cela a échoué, un bandeau « Tout installer » le propose en un clic. Un Ollama installé mais arrêté se relance de la même façon.
- Atlas note dans `logiciels_installes.json` ce qu'il a lui-même ajouté (Python, Ollama, WSL 2, Docker, modèles, images), pour une future désinstallation complète.

## Nouveau v0.22.0 : activité en direct

- La fenêtre noire qui s'ouvrait avec Atlas et restait vide appartenait à l'intelligence évolutive : elle n'apparaît plus.
- À sa place, une fenêtre fait défiler ce que fait Atlas : modèles chargés ou retirés de la mémoire, mémoire du PC et de la carte graphique, questions, souvenirs, apprentissage, téléchargements et erreurs. La fermer n'arrête pas Atlas.
- Même liste dans le menu **Activité en direct**, avec un réglage pour ne plus ouvrir la fenêtre au démarrage. `DEMARRER.bat /console` l'affiche aussi.
- Le texte des conversations et des souvenirs n'y est jamais écrit, et les clés sont masquées. Les lignes sont gardées dans `activite.log`, 1 Mo au plus.

## Nouveau v0.22.0 : corrections

- « Tout installer » et « Réparer » revérifient le PC avant d'annoncer la fin : le bandeau « pas d'IA » ne reste plus affiché après une installation réussie.
- Ollama peut s'arrêter juste après son installation. Atlas le relance jusqu'à trois fois et affiche la raison dans le journal.
- Modèle partagé entre plusieurs PC : il pouvait disparaître un instant de la liste sous Windows. Le pont lit maintenant toute la demande avant de répondre.

## Nouveau v0.21.2 : un seul Atlas à la fois

- Relancer Atlas ramène la fenêtre déjà ouverte au premier plan, sans en ouvrir une deuxième.
- Si l'ancien Atlas est bloqué ou sans fenêtre, Atlas propose de le fermer, puis s'ouvre. Même chose s'il tourne en mode console.
- Si la fenêtre plante, son serveur s'arrête avec elle : plus d'Atlas oublié en arrière-plan.
- Fermer la fenêtre pendant une mise à jour demande une confirmation.
- Manuel, bulles « i » et guide d'installation à jour, avec une nouvelle fiche « Une seule fenêtre d'Atlas à la fois ».

## Nouveau v0.21.1 : une mise à jour ne peut plus effacer Atlas

- L'ancienne version est mise de côté au lieu d'être effacée. Si un fichier est occupé, rien ne change et Atlas continue de marcher.
- Atlas demande de fermer ses autres fenêtres avant d'installer une mise à jour.
- La raison d'un échec est écrite dans `atlas-bureau.log`.

## Nouveau v0.21.0 : manuel intégré

- Menu **Manuel** : 127 fiches écrites à l'avance, une ou plusieurs par écran. Chaque fiche dit à quoi sert le réglage, comment le régler, avec un exemple et, le plus souvent, une capture où il est entouré.
- **Pose ta question** en français courant, même avec des fautes : « quelle est ton ip », « atlas rame ». La réponse est immédiate et aucun modèle ne tourne. Une question hors sujet renvoie vers le chat.
- **Valeurs de ton PC** : l'adresse IP, le dossier de données, la version, le matériel ou le modèle choisi s'affichent en haut de la fiche concernée. Ils sont lus sur ce PC et ne sont envoyés nulle part.
- **Ouvrir ce réglage** ouvre le bon écran et entoure le réglage. Rien n'est modifié.
- **Lexique** de 59 mots, et un bouton « Manuel » en haut de chaque écran pour l'aide de cet écran.
- Correction : dans « Vérifier & réparer », les lignes facultatives (dictée, OCR, matériel) s'affichaient écrasées.

Code : `atlas/manual.py`, fiches modifiables dans `atlas/manuel/*.md`. Un test refuse un réglage sans fiche ou une fiche sans capture.
Captures : `python outils/captures_manuel.py` les refait avec un PC et des données fictifs.

## Nouveau v0.20.0 : bouton « Tout installer »

- Dans « Vérifier & réparer » et à la première étape de « Premiers pas », **Tout installer** montre ce qui manque sur ce PC, avec la taille de chaque téléchargement. On coche, on appuie une seule fois, et les étapes s'enchaînent : modules, Ollama, ton IA locale, moteur d'entraînement PyTorch, veille web, intelligence évolutive, Docker et ses images. La dictée vocale et l'OCR sont proposés, non cochés.
- L'IA installée est celle que conseille le guide : la plus forte qui tient dans la mémoire et la place libre du PC. Atlas attend la fin de son téléchargement avant de passer à la suite.
- Une étape en échec n'arrête pas les autres. Le journal dit ce qui a marché, ce qui a échoué et ce qui reste à faire après le redémarrage de Docker.
- Seules les fenêtres d'autorisation de Windows (Docker) restent à accepter.
- Simulation : `python -m atlas.setup_auto tout` affiche le plan de ce PC ; `--simulation` déroule toutes les étapes sans rien télécharger ni modifier. La vérification Windows de GitHub le lance à chaque version sur un Windows neuf.

## Nouveau v0.19.0 : charge du PC en direct

- En bas du menu de gauche, quatre jauges : **CPU**, **GPU**, **RAM** et **VRAM**, rafraîchies toutes les 2 secondes. Une jauge passe à l'orange à partir de 90 %.
- Sous Windows, Atlas lit les compteurs du Gestionnaire des tâches : cela marche avec les cartes AMD, NVIDIA et Intel. Sous Linux : AMD et NVIDIA.
- Avec plusieurs cartes graphiques, la plus grosse est affichée ; passe la souris dessus pour voir les autres.
- « — » veut dire que la valeur n'est pas mesurable sur cet appareil. Rien n'est mesuré quand la fenêtre est cachée.

## Nouveau v0.18.0 : guide « Premiers pas »

Une carte sur l'écran d'accueil et une entrée en haut du menu ouvrent un guide en cinq étapes :

1. **Une IA sur ton PC** : moteur, IA conseillée pour ton matériel et taille du téléchargement.
2. **Des IA gratuites en renfort** : un « Bonjour » à OVHcloud, sans compte. Les IA en ligne sont autorisées seulement si l'essai réussit.
3. **Ton objectif** : ajouté à « Direction d'Atlas », sans toucher au reste de la page.
4. **Son premier examen** : la note de départ.
5. **Sa première leçon** : une séance du mode Professeur.

Rien ne démarre sans un clic. Chaque étape peut être passée, et la carte peut être masquée. Les étapes déjà faites sont reconnues.
Code : `atlas/guide.py` ; choix gardés dans `guide.json`, dans le dossier de données d'Atlas.

## Nouveau v0.17.2 : mises à jour plus solides

- Une mise à jour n'est plus annulée pour un petit défaut. Atlas garde la nouvelle version et affiche un avertissement qui dit quelle fonction est concernée.
- Atlas revient toujours à l'ancienne version pour un problème grave : il ne démarre pas, l'accès n'est plus protégé, les conversations ne sont plus gardées, les prochaines mises à jour ne marcheraient plus, ou plus de 10 vérifications échouent.
- Si une mise à jour est annulée, la raison s'affiche dans Atlas, et la même version est signalée quand elle est proposée de nouveau.
- Le retour en arrière réessaie si un fichier est occupé, et remet aussi les dépendances de l'ancienne version.
- Ces règles s'appliquent aux mises à jour faites **depuis** la 0.17.2.

## Nouveau v0.17.1 : mise à jour réparée

- La mise à jour 0.17.0 pouvait s'annuler toute seule : un test fermait un fichier trop tôt sous Windows. C'est corrigé.
- Pendant une mise à jour, jusqu'à 3 tests en échec sont relancés une fois. S'ils échouent encore, Atlas revient à la version précédente, comme avant.
- Les raccourcis Windows dont le chemin contient un accent sont lus correctement.

## Nouveau v0.17.0 : Labo sécurité

Menu « Labo sécurité » : contrôler ce qui est à toi, comprendre un fichier et s'entraîner au pentest.

- **Mes appareils et mes sites** : ports connus ouverts sur ce PC ou sur un appareil de ton réseau ; certificat, en-têtes, cookies et fichiers visibles par
  erreur sur ton site.
- **Mon code** : recherche d'injections, de secrets écrits dans le code et d'autres erreurs connues (Python, JavaScript, PHP, C#, C/C++, Java).
- **Comprendre un fichier** (rétro-ingénierie) : type, bibliothèques, fonctions, protections, autorisations Android, textes et premières instructions en
  assembleur avec Docker (image `gcc:14`).
- **Rapports** gardés sur ce PC, à télécharger, avec une explication de ton IA locale à la demande.
- **10 défis** simulés, avec l'explication et la protection. Ton IA locale peut passer ceux à réponse courte ; ses erreurs deviennent des leçons.

**Limites du code** (`atlas/labo/`) : un appareil est une seule adresse privée, déclarée avec ta confirmation. Un site doit contenir un fichier de preuve, relu
avant chaque contrôle. Aucune plage d'adresses, aucune faille exploitée, aucun mot de passe essayé, aucun fichier analysé n'est lancé. Les secrets trouvés ne
sont jamais affichés. Un résultat est un indice : il peut être faux, et l'absence d'alerte ne prouve rien. Contrôler le système d'autrui sans accord est illégal.

## Nouveau v0.16.0 : entraînement réglable et examen

**Examen** (menu « Examen ») : des questions jamais apprises, posées à chaque version de ton IA locale pour voir si elle progresse.

- **Questions** : 8 questions de base, environ un exercice confirmé sur quatre du mode Professeur, et les tiennes. Elles sont exclues de tout entraînement.
- **Avant et après** : deux versions sont comparées sur leurs questions communes, et Atlas dit si l'écart peut venir du hasard.
- **Objectifs** : la page « Direction d'Atlas » affiche le résultat du dernier examen à côté de chaque objectif mesuré. C'est toi qui le passes en « Atteint ».
- **Automatique** (coupé au départ) : un examen à chaque nouvelle version du modèle, dans tes horaires.

**Entraînement** (menu « Atlas-MoE & évolution ») :

- Étapes de 10 à 1 000, exemples de 32 à 2 000, progrès minimal de 0 à 20 %. Une machine connectée ou un groupe reste à 200 étapes et 256 exemples.
- « Essayer quand même » met en service une version refusée jusqu'à la fermeture d'Atlas. Elle ne sert jamais de base à un nouvel entraînement.

**Limites** (`atlas/exam.py`) : l'IA répond sans mémoire ni leçon, donc l'examen mesure le modèle seul. Nombres et code sont contrôlés par Atlas, mais
une réponse rédigée est comparée par le modèle local lui-même : c'est une estimation. Sans Docker, les questions de code ne sont pas notées. Une
question d'examen peut ressembler à une leçon. Rien ne part en ligne.

## Nouveau v0.15.0 : mode Professeur

Menu « Mode Professeur » : ton IA locale s'entraîne sur des exercices, et des IA en ligne gratuites la corrigent.

- **Un exercice** : Atlas écrit une question sur un objectif de « Direction d'Atlas » ou un sujet choisi, y répond seul, puis interroge deux IA
  de créateurs différents.
- **Contrôle avant d'apprendre** : le code d'une IA est lancé dans le bac à sable avec les tests écrits par l'autre ; un calcul doit donner le
  même nombre chez les deux, et Atlas le refait quand c'est possible ; pour une connaissance, les deux réponses doivent dire la même chose.
- **À toi de trancher** : en cas de désaccord, de code raté ou d'une seule réponse, rien n'est appris avant ton choix.
- **Leçons** : une correction confirmée que l'IA locale ne savait pas devient une leçon, relue avant une question proche. Elle ne sert à
  l'entraînement que si l'hébergeur le permet.
- **Réglages** : marche ou arrêt, sujets, horaires, exercices par séance et par jour. Progrès affichés par sujet.

**Limites du code** (`atlas/teacher.py`) : coupé au départ, IA en ligne à autoriser d'abord, quotas gratuits respectés, coupé en mode strict. Seuls
partent la question et, pour le code, le code proposé et le journal de ses tests : ni souvenir, ni note, ni conversation. Le thème d'un objectif peut
se deviner dans la question. Sans Docker, il n'y a pas d'exercice de code. Deux IA peuvent se tromper ensemble, et le comparateur est ton modèle local.

## Nouveau v0.14.0 : explorateur web autonome

Menu « Explorateur web » : l'IA locale choisit ses recherches d'après « Direction d'Atlas », lit des pages, suit quelques liens et prend des notes.

- **Une exploration** : un sujet, jusqu'à 3 recherches, une note par page utile avec son adresse, puis une synthèse des accords et désaccords.
- **Tes règles** : tout le web public ou ta liste, sites interdits, horaires, pages par jour, accord avant chaque départ ou départ seul.
- **Journal** : recherches, pages lues ou refusées avec la raison, points retenus. Un bouton Stop arrête tout.
- **Priorité au chat** : si tu écris à Atlas, l'explorateur rend le moteur puis reprend.
- **Entraînement** : seules les notes de pages déclarées sous licence libre (CC BY, CC BY-SA, domaine public) sont cochées par défaut.

**Limites du code** (`atlas/explorer.py`) : lecture seule en HTTPS, aucun compte, formulaire ou fichier lancé ; réseau local bloqué à chaque
redirection ; `robots.txt` et la balise « noai » respectés ; le contenu d'une page ne choisit ni les recherches ni les règles, et n'a accès à aucun
souvenir. Le risque de page trompeuse baisse sans disparaître : une note peut contenir une erreur. Les recherches partent vers un moteur public,
donc n'écris rien de confidentiel dans tes objectifs. L'explorateur est coupé au départ et ne travaille que si Atlas est ouvert.

## Nouveau v0.13.0 : page « Direction d'Atlas »

Menu « Direction d'Atlas » : tu écris ce que ton IA locale doit devenir.

- **Mission, objectifs, règles** (« Toujours » ou « Jamais », suspendues d'un clic), **caractère** et **autonomie** (création de skills).
- **Où elle agit** : réponses de l'IA locale, Studio avec un modèle local, skills écrits par Atlas. Dans « Entraîner avec ma mémoire »,
  elle devient des exemples, et les leçons proches de tes objectifs passent en premier.
- **Essayer** : la même question est posée à l'IA locale sans puis avec ta direction, même avant l'enregistrement.
- **Historique** : 100 versions gardées, avec retour arrière.
- **Vie privée** : la direction ne part vers une IA en ligne que si tu coches la case prévue.

Un modèle peut oublier une règle, surtout un petit : ce sont des consignes, pas une garantie. Les protections d'Atlas (secrets, bac à sable,
températures, sauvegardes) sont dans le code et ne changent pas. La progression des objectifs se règle à la main pour l'instant.
Le style personnalisé passe de 1 500 à 6 000 caractères. Code : `atlas/direction.py`.

## Nouveau v0.12.0 : 31 hébergeurs gratuits et boutons « i »

**Plus d'hébergeurs.** 26 modules s'ajoutent dans `atlas/connexions/autres.py`. 20 portent l'étiquette « Non vérifié » :
leur exploitant n'a pas pu être identifié. Ils sont coupés au départ, et le routeur ne les utilise que si tu cliques sur « Activer ».
N'y envoie rien de confidentiel. Pour certains hébergeurs, Atlas relit chaque jour la liste publique et n'ajoute que les IA affichées gratuites.

**Boutons « i ».** Dans « IA en ligne », ils expliquent en mots simples à quoi sert chaque réglage, chaque hébergeur et chaque IA.

**Correction.** Les limites de Groq passent à 10 demandes par minute et 100 par jour et par IA (relevés tiers de décembre 2026).

| Hébergeur | Clé | IA (exemples) | Limite gratuite annoncée |
|---|---|---|---|
| Cohere (Canada) | gratuite | Command A+, Command A, Command A Reasoning | 1 000 demandes par mois |
| SambaNova (États-Unis) | gratuite | GPT-OSS 120B, Gemma 4 31B | 20 demandes par jour et par IA |
| FreeInference (Harvard) (États-Unis) | gratuite | GLM 5.3 Flash, DeepSeek V4 Flash, Qwen3.6 35B | Quota quotidien variable |
| Munito AI (France) | gratuite | DeepSeek V4.1 Flash 1017, GLM 5.3 Flash, DeepSeek V4 Flash | Environ 2 millions de tokens par jour et par IA |
| Kilo (États-Unis) | non | Nemotron 3 Ultra 550B A55B, Nemotron 3.5 Super Vl, Choix automatique | 200 demandes par heure, toutes IA confondues |
| AI Horde (Bénévoles du monde entier) | non | Qwen4 35B A3B, Qwen3.8 Flash Next | File d'attente, réponses courtes |
| GrexLabs (Inde) | non | DeepSeek V4, Kimi K4, Nemotron 3 Ultra 550B A55B | 100 demandes par jour |
| BlockRun (Inconnu) | non | Nemotron 3 Ultra 550B, Nemotron 3 Super 120B, Inkling 2 Small | 100 demandes par heure |
| LLM7 (Royaume-Uni) | non | Gemma 4 31B, GPT-OSS 20B | Limites non publiées |
| Vaaya (Inde) | gratuite | DeepSeek V4 Flash, GPT-OSS 120B, Gemma 4 26B A4B | 200 000 tokens par jour |
| CLōD (Canada) | gratuite | Gemma 4 31B, Qwen3p5 9B | 50 demandes par jour |
| Runcrate (États-Unis) | gratuite | DeepSeek V4.1 Flash, GLM 5.3, GLM 5.3 Flash | Quota hebdomadaire non publié |
| Gonka Broker (États-Unis) | gratuite | DeepSeek V4 Flash 0731, GLM 5.3 Flash, MiniMax M2.7 | Environ 1 million de tokens par mois |
| Kitani (États-Unis) | gratuite | Qwen4 35B A3B | 200 demandes par jour |
| OrcaRouter (Inconnu) | gratuite | DeepSeek V4.1 Flash 1214, GLM 5.3 Flash | 50 demandes par jour |
| Merkium (Pays-Bas) | gratuite | Pluto 1.2 Pro, Ganymede 1.1, Pluto 1.2 Flash | 30 demandes par minute |
| OpenTyphoon (Thaïlande) | gratuite | Typhoon V2.5 30B A3B Instruct | 200 demandes par minute |
| Token Harbor (Inconnu) | gratuite | DeepSeek V4.1 Flash, MiMo V2.6 Flash | Quota sur 7 jours, montant non publié |
| LLMTR (Turquie) | gratuite | Nemotron 3.5 Super Vl, Qwen3.8 27B, Inkling 2 Mini | Quota quotidien non publié |
| BazaarLink (Taïwan) | gratuite | DeepSeek Flash, Qwen3.7 Flash, Nemotron 3.5 Lightning | Jusqu'à 60 demandes par jour |
| OriginCoder (Inconnu) | gratuite | DeepSeek V4.1 Flash | Limites non publiées |
| cheapllm.shop (France) | gratuite | Qwen4 35B A3B | Sans limite horaire annoncée |
| Zro (Inconnu) | gratuite | DeepSeek V4.1 Flash | Quota quotidien non publié |
| Plugsky (Inconnu) | gratuite | Plugsky Micro | Une vingtaine de demandes toutes les 5 heures |
| UnoRouter (Allemagne) | gratuite | liste lue en direct | Environ 1 demande par minute et par IA |
| Requesty (Royaume-Uni) | gratuite | liste lue en direct | 200 demandes par jour |

Ces offres viennent de pages publiques et de relevés tiers. Aucune n'a été essayée avec une vraie demande, et elles peuvent changer ou
disparaître : utilise « Tester la connexion ». Les hébergeurs écartés et la raison sont listés en tête de `autres.py`.

## Nouveau v0.11.0 : routeur interne vers des IA en ligne gratuites

Atlas reste local par défaut. L'écran « IA en ligne » permet d'utiliser des IA plus puissantes sans payer : Atlas se connecte
directement à chaque fournisseur, sans intermédiaire.

**Mise en route** : IA en ligne → « Autoriser les IA en ligne », puis « Routeur Atlas » dans le menu Modèle du chat.
OVHcloud fonctionne sans compte. Les autres demandent une clé gratuite. Atlas revient au modèle local à chaque démarrage.

| Module (`atlas/connexions/`) | IA | Limite gratuite suivie par Atlas |
|---|---|---|
| OVHcloud, sans clé | DeepSeek V4.1 Flash, Qwen3.5 397B, Qwen3.8 27B, GPT-OSS | 2 demandes par minute et par IA |
| Groq | GPT-OSS 120B et 20B, Qwen3.8 27B | 100 demandes par jour et par IA (relevés tiers) |
| Cloudflare | GPT-OSS 120B et 20B | 10 000 neurones par jour |
| NVIDIA | DeepSeek V4 Pro, Nemotron 3 Super, GPT-OSS 120B | environ 40 demandes par minute (relevés tiers), essai seulement |
| Z.ai | GLM 4.7 Flash, GLM 4.5 Flash | une demande à la fois |

**Le routeur** (`atlas/online.py`) reconnaît le type de demande (code, raisonnement, question rapide, autre), choisit l'IA la mieux
placée selon les quotas restants, passe à la suivante en cas de refus ou de panne, puis termine sur le modèle local.
L'ordre de préférence est un choix d'Atlas, pas une mesure. Choisir une IA précise dans le menu désactive la bascule.

**Gratuit** : aucun modèle payant n'est inscrit, OVHcloud est appelé sans clé et Atlas compte les quotas avant l'envoi. Il ne peut
pas savoir si tu ajoutes une carte ou une offre payante chez un fournisseur : ne le fais pas. Les offres peuvent changer.

**Ce qui part en ligne** : ta demande, les échanges déjà faits en ligne dans la même conversation, les pages web trouvées
pour y répondre et, après confirmation, les fichiers joints. Dans le Studio : le cahier des charges, le code et les journaux.
**Ce qui ne part pas** : souvenirs, notes, instructions et fichiers de projet, skills, style personnalisé, connecteurs, images
et échanges avec le modèle local. Les tâches de fond d'Atlas n'ont pas l'autorisation d'envoyer. Si un texte ressemble à un
mot de passe, une clé, une carte ou un IBAN, le routeur répond en local ; ce filtre n'est pas infaillible.

**Leçons** : chaque réponse en ligne est gardée avec son origine et retrouvée par la mémoire locale. Un projet du Studio n'est gardé
que si ses tests passent. Pour l'instant, seules les réponses de Cloudflare peuvent servir à « Entraîner avec ma mémoire » :
pour les autres fournisseurs, l'autorisation n'est pas établie (`trainable` dans leur module).

## Nouveau v0.10.1 : tableaux lisibles dans le chat et les panneaux

Les tableaux ne coupent plus les codes au milieu (`#C0C0C0` restait sur deux lignes) : chaque colonne
garde la largeur de son contenu, les nombres, codes et en-têtes courts (« 10-20% ») restent sur une ligne,
et un tableau trop large défile horizontalement avec sa première colonne fixe. Un code couleur
hexadécimal (`#F5B027`) affiche une pastille de sa couleur. La même règle s'applique aux tableaux des
panneaux Évolution, ACEE, DNGE, ANRE et Guardian, au code en ligne et aux cartes.

## Nouveau v0.10.0 : entraîner le modèle avec ta mémoire

Jusqu'ici, la mémoire locale ne modifiait pas le modèle : Atlas relisait tes souvenirs et tes notes et les
ajoutait à chaque question (c'est toujours le cas). Seules les « corrections approuvées » pouvaient
réentraîner les poids. La v0.10.0 ajoute un vrai réentraînement (adaptation LoRA) à partir de la mémoire.

- **Cerveau Atlas → Entraîner avec ma mémoire** : Atlas transforme tes souvenirs personnels, tes notes et
  tes documents en exercices question/réponse (module `atlas/memory_training.py`). Les extraits web et les
  expériences de projets sont décochés par défaut, car non vérifiés. Tu peux décocher une source entière ou
  un souvenir/une note précise. Tout ce qui ressemble à un secret (mot de passe, clé, carte, IBAN) est écarté
  automatiquement ; le coffre-fort n'est jamais lu. Il faut au moins 20 exercices d'entraînement et 5 de
  validation, 256 + 64 au maximum.
- **Choix automatique de la machine**, dans cet ordre :
  1. la carte graphique de ce PC si elle est compatible (NVIDIA CUDA, AMD ROCm) ;
  2. une **machine connectée** qui accepte d'entraîner : un PC Linux avec une RX 6800 XT (ROCm), un PC
     NVIDIA, etc. Sur cette machine, lance `NOEUD_ATLAS.bat` et réponds « o » à la question
     d'entraînement (ou `python -m atlas.worker --interactive --allow-training`). Elle doit avoir les
     **mêmes poids préparés** que ton PC (`PREPARER_NEURONAL.bat`, même variante). Le PC maître envoie
     seulement les exercices, par le canal chiffré à empreinte vérifiée ; la machine connectée n'exécute
     aucun code reçu, renvoie l'adaptateur et efface sa copie. Ton PC refait l'évaluation avant d'activer
     (module `atlas/train_node.py`) ;
  3. **plusieurs machines ensemble** : si le coordinateur réparti (`ATLAS_CLUSTER_AUTO.bat`) tourne, Atlas
     lui demande un cycle LoRA réparti avec ta mémoire ;
  4. sinon **le processeur** de ce PC : lent (compter environ une heure pour le modèle mini 1,7B sur
     8 cœurs, davantage pour le modèle léger 4B), sans carte compatible. Modèles mini et léger uniquement,
     16 Go de RAM au minimum (32 Go pour le léger).
- Boutons **Préparer les poids « mini »** (téléchargement d'environ 4 Go depuis Hugging Face, après accord)
  et **Installer les modules d'entraînement** (PyTorch, Transformers, PEFT, y compris en version processeur).
- Garde-fous inchangés : entraînement seulement sur secteur, gain d'au moins 2 % sur la validation et aucune
  régression sur les 8 tests courts, sinon l'ancienne version reste active.
- Une version entraînée sans carte compatible répond sur le processeur quand tu la choisis dans la liste
  des modèles (plus lent). Le mode Automatique continue d'utiliser le modèle Ollama rapide.
- Les téléphones ne participent pas à l'entraînement (trop peu de mémoire et de calcul).


## Nouveau v0.9.9 : cartes graphiques AMD

- **Diagnostics & modèles → Carte graphique** : choix de la carte utilisée par le moteur d'IA
  (Automatique, une carte précise vue par Ollama, ou Processeur seul), du moteur pour les cartes AMD
  (Automatique, Vulkan ou ROCm) et d'une option « Économiser la mémoire de la carte » (attention optimisée
  et contexte en 8 bits). « Appliquer » redémarre le moteur Ollama d'Atlas avec les bonnes variables
  (`GGML_VK_VISIBLE_DEVICES`, `HIP_VISIBLE_DEVICES`, `OLLAMA_VULKAN`, `OLLAMA_FLASH_ATTENTION`,
  `OLLAMA_KV_CACHE_TYPE`). Choix enregistré dans `gpu.json` du dossier de données.
- **Indicateur réel** : Atlas lit les cartes annoncées par Ollama dans son journal et la répartition du
  modèle chargé (`/api/ps`) : « 100 % GPU », ou « 40 % GPU / 60 % processeur (modèle trop gros) ».
- **Conseils par carte** : RX 6000 sous Windows → Vulkan (le ROCm d'Ollama pour Windows ne gère que les
  RX 7000) ; RX 7000 → ROCm ; Linux → ROCm dès la RX 6800.
- **Entraînement neuronal sur AMD prêt** : avec une RX 7000 / 9000 sous Windows, Diagnostic installe PyTorch
  ROCm pour Windows d'AMD (Python 3.12 et pilote Adrenalin 26.2.2 ou plus récent) ; sous Linux, PyTorch ROCm
  dès la RX 6800 (RX 6700 / 6600 avec `HSA_OVERRIDE_GFX_VERSION=10.3.0`, posé automatiquement). Sur AMD,
  le LoRA se fait en 16 bits si bitsandbytes n'est pas disponible (profils de VRAM plus élevés).
  RX 6800 XT sous Windows : discussion sur la carte (Vulkan), entraînement sur le processeur, avec
  l'explication affichée.

## Nouveau v0.9.8 : raccourcis avec l'icône Atlas

- Au démarrage sous Windows, Atlas répare ses anciens raccourcis du Bureau et du menu Démarrer :
  celui qui lançait `DEMARRER.bat` avec une icône générique lance désormais `Atlas-IA.exe`, avec le
  logo « A. ». Seuls les raccourcis qui visent le dossier d'Atlas sont modifiés (module `atlas/raccourcis.py`).

## Nouveau v0.9.7 : connecteurs MCP (lot 8 sur 8)

- Menu **Connecteurs** : branche à Atlas des outils au standard **MCP** (Model Context Protocol), le même
  que Claude. Ajout en un clic des connecteurs officiels (fichiers de Documents/Atlas, lecture de pages
  web, Git, graphe de connaissances, heure) ou de n'importe quel serveur MCP local (commande, arguments,
  variables d'environnement). Bouton **Tester** : Atlas démarre le serveur et liste ses outils.
- Dans le chat, le modèle peut appeler ces outils. Par défaut, une **carte d'accord** s'affiche :
  « Autoriser une fois », « Toujours autoriser cet outil » ou « Refuser ». Chaque outil a sa règle
  (Demander, Toujours autoriser, Désactivé). Les outils utilisés s'affichent sous la réponse.
- Avec un modèle qui ne sait pas utiliser d'outils, Atlas répond sans connecteur et le signale.
  Modèles conseillés : Qwen3 et les modèles Atlas. Node.js (npx) ou uv (uvx) sont nécessaires pour les
  connecteurs officiels.

## Nouveau v0.9.6 : analyse de données et recherche approfondie (lot 7 sur 8)

- **Tableaux joints (CSV, TSV, Excel)** : Atlas calcule lui-même un **résumé exact** de chaque colonne
  (nombre de valeurs, somme, moyenne, médiane, min, max, valeurs les plus fréquentes) et le donne au
  modèle avant les données : fini les additions fausses. Nombres français (« 1 234,5 », « 12 € ») compris.
- **Graphiques** : Atlas dessine des graphiques en barres, en courbes et en camembert directement dans
  la réponse (bloc `chart`), avec infobulles, « Données » et « Télécharger (SVG) ».
- **Recherche approfondie** (menu Internet → Approfondie) : 3 à 5 recherches complémentaires, jusqu'à
  12 pages lues sans doublon, puis un **rapport structuré** avec un résumé, des sections, les désaccords
  entre sources et les références [S1]…[Sn].

## Nouveau v0.9.5 : la voix (lot 6 sur 8)

- **Dicter** : bouton micro à côté du trombone. Parle, reclique : le texte s'écrit dans la zone de message.
  La reconnaissance se fait **sur ce PC** (Whisper via faster-whisper) ; l'audio n'est pas gardé.
  À installer une fois dans « Vérifier & réparer » (environ 100 Mo, puis le modèle Whisper, environ
  470 Mo, au premier usage). 5 minutes maximum par dictée.
- **Lire à voix haute** : bouton « Lire » sous chaque réponse, avec les voix françaises de Windows
  (code et formules sont résumés). Une question dictée est **lue automatiquement** à la réponse.
- « Vérifier & réparer » propose aussi d'installer l'**OCR** (texte des images) en option.

## Nouveau v0.9.4 : Atlas voit les images (lot 5 sur 8)

- Joins une **photo, une capture d'écran ou un document photographié** : l'image est montrée au modèle
  s'il sait voir. Si le modèle choisi ne voit pas, Atlas prend tout seul un modèle **Vision** installé
  et le signale sous la réponse.
- Nouveaux modèles **Vision** dans le Catalogue IA locales : qwen2.5vl:3b (3,2 Go), gemma3:4b (3,3 Go),
  qwen2.5vl:7b (6 Go). Ils ne sont jamais choisis d'office pour le texte.
- **OCR local optionnel** : si le module `rapidocr_onnxruntime` est installé, le texte lu dans l'image est
  aussi donné au modèle (utile avec un modèle qui ne voit pas).

## Nouveau v0.9.3 : mode réflexion (lot 4 sur 8)

- Case **Réflexion** sous le message : le modèle réfléchit avant de répondre (meilleur pour les maths,
  la logique, le code difficile, mais plus lent). La réflexion s'affiche **en direct**, puis **repliée**
  au-dessus de la réponse, comme dans Claude. Le choix est gardé d'une session à l'autre.
- Modèles compatibles : Qwen3 et les modèles Atlas, DeepSeek-R1 et les autres modèles « thinking »
  d'Ollama. Avec un modèle qui ne sait pas réfléchir, Atlas répond directement et le signale.

## Nouveau v0.9.2 : mémoire personnelle et styles de réponse (lot 3 sur 8)

- **Mémoire personnelle** (menu « Mémoire personnelle ») : Atlas retient tes préférences et ton contexte
  d'une conversation à l'autre, hors projets aussi. Tu peux lire, modifier, oublier un souvenir ou tout
  effacer, et désactiver la mémoire ou seulement l'apprentissage automatique.
- Écris « **Retiens que** je travaille sous Windows » dans le chat : le souvenir est ajouté tout de suite.
  Atlas apprend aussi seul tous les 4 messages, quand le moteur est libre (bouton « Apprendre maintenant »).
- Mots de passe, clés d'API, numéros de carte et IBAN sont refusés.
- **Styles de réponse** (menu « Style » sous le message) : Normal, Concis, Détaillé, Pédagogue, Formel, ou
  un **style personnalisé** écrit par toi.

## Nouveau v0.9.1 : artefacts, comme dans Claude (lot 2 sur 8)

- Quand Atlas écrit une **page HTML** (mini-jeu, démo, page web), un **dessin SVG** ou un **schéma
  Mermaid** (organigramme, séquence, Gantt, carte mentale…), un **panneau d'aperçu** s'ouvre à droite
  du chat et l'affiche en direct. Bouton « Aperçu » sur chaque bloc concerné, y compris `fichier:page.html`.
- Le panneau propose **Aperçu / Code**, les **versions** successives de la conversation, Copier,
  Télécharger, Relancer et Agrandir.
- **Isolé** : l'aperçu tourne dans un cadre « sandbox » sans accès à Atlas, à ton jeton, à tes fichiers
  ni à l'API locale ; le code ne peut faire aucune requête réseau (fetch/XHR bloqués). Les bibliothèques
  https (CDN) restent permises pour les pages qui en chargent. Mermaid 11 (licence MIT) est livré avec Atlas.

## Nouveau v0.9.0 : le chat comme dans Claude (lot 1 sur 8)

- **Arrêter** : pendant une réponse, le bouton Envoyer devient « Arrêter » (ou touche Échap). Le début
  déjà écrit est gardé dans la conversation.
- **La réponse s'affiche pendant qu'elle s'écrit** (modèles Ollama), au lieu d'attendre la fin.
- **Modifier** une de tes questions (survol du message) : la suite de la conversation est remplacée par
  une nouvelle réponse. **Régénérer** la dernière réponse. Les pièces jointes ne sont pas renvoyées.
- **Vrai Markdown** : titres, listes numérotées et imbriquées, cases à cocher, tableaux, citations,
  liens, italique, barré, séparateurs, et **formules mathématiques** ($…$, $$…$$, \(…\), \[…\])
  affichées par KaTeX 0.16 (licence MIT), livré avec Atlas sans CDN. Le HTML du modèle n'est toujours
  jamais interprété.
- **Recherche dans toutes les conversations** depuis la barre latérale (titres et messages) ; un clic
  ouvre la conversation sur le message trouvé.

## Correctif v0.8.11

- Windows en français : la reprise de l'ancien moteur plantait (erreur 500 à l'installation du modèle). Corrigé.

## Nouveau v0.8.10 : l'IA locale démarre à coup sûr

- Si un ancien moteur Ollama d'Atlas est resté ouvert (après une mise à jour ou une fermeture brutale), Atlas l'arrête et relance le sien au lieu d'afficher « aucune IA locale ».
- Sous Windows, le moteur se ferme maintenant avec Atlas.
- Installer un modèle relance le moteur si besoin. Le diagnostic propose « Réparer » quand le moteur n'est pas démarré.
- Les cartes graphiques AMD et Intel comptent pour choisir la taille du modèle.

## Nouveau v0.8.9 : icônes personnalisées

- Nouvelle icône de l'application, le monogramme « A. » vert menthe : raccourci du Bureau, barre des
  tâches, fenêtre Atlas-IA.exe, installeur et onglet du navigateur (`/favicon.svg`).
- L'interface utilise des icônes SVG (jeu Lucide, licence ISC) à la place des caractères texte :
  chaque entrée du menu a désormais sa propre icône (Rig GPU et Cluster intelligent, Skills et
  Vérifier & réparer ne partagent plus le même symbole).

## Nouveau v0.8.8 : Projets, comme dans Claude

- Section **Projets** en haut de la barre latérale (📌 épinglés d'abord, ⇪ import, ＋ nouveau).
- Chaque projet a : description, **instructions** ajoutées à toutes ses conversations,
  **connaissances** (fichiers dont les passages utiles sont donnés au modèle), **mémoire** (résumé
  des décisions mis à jour par Atlas après quelques échanges, modifiable), **réglages par défaut**
  (modèle, mode, Internet, agent) et son **dossier** `Documents/Atlas/<projet>` pour les fichiers créés.
- Menu « Projet » en haut de chaque conversation pour la ranger ou la sortir d'un projet.
- Recherche dans les conversations d'un projet, export/import `.atlas-projet.zip`, archivage,
  suppression avec sauvegarde automatique (`_backups/projets`), conversations gardées si on le souhaite.

## Nouveau v0.8.7 : veille web sans dépendre de DuckDuckGo

- Si DuckDuckGo n'a pas répondu, Atlas essaie Bing, Mojeek, Yahoo, puis le choix automatique de ddgs.
- Si aucun moteur ne répond ou ne trouve rien, la veille **explore directement le site** : sitemap
  (annoncé dans robots.txt, dont les interdictions sont respectées) ou liens de la page d'accueil,
  classés selon le thème.
- « Vérifier & réparer » interroge Ollama directement pour les modèles Atlas installés, réessaie
  pendant le démarrage du moteur et liste les modèles trouvés au lieu d'annoncer « aucun modèle ».

## Nouveau v0.8.6 : code complet, exécution et tests depuis le chat

- **Réponses longues complètes** : la réflexion cachée de Qwen3 est désactivée pour les modèles
  Atlas, la génération arrive en flux (plus de coupure à 10 minutes) et, si la limite de longueur
  est atteinte, Atlas demande la suite automatiquement (jusqu'à 4 fois), sinon il le signale.
- **▶ Exécuter** sur chaque bloc de code de 18 langages : le programme tourne dans le bac à sable
  Docker (sans réseau, fichiers en lecture seule, utilisateur sans droits) et sa sortie s'affiche.
- **🧪 Studio** : envoie le code et la demande au Studio autonome (tests écrits d'abord, exécution,
  corrections). Projets jusqu'à 20 fichiers, contexte 16k si la RAM le permet.
- **Vérifier & réparer** contrôle Docker et télécharge les images Python/JavaScript.

## Nouveau v0.8.5 : fichiers dans le chat, IA plus libre, ACEE grandit

- **📎 Joindre des fichiers** (25 Mo, 10 par message) : texte et code, PDF, Word, Excel, PowerPoint,
  OpenDocument, RTF, HTML/XML, ZIP (liste), images (métadonnées seulement : pas de vision ni d'OCR).
- **Créer et modifier des fichiers** : Atlas répond avec un bloc `fichier:nom.ext` ; « Télécharger »
  fabrique le vrai .docx, .xlsx (feuilles, nombres, formules) ou .pptx, ou le fichier texte/code.
  « Enregistrer dans Mes fichiers » écrit dans `Documents/Atlas` ; une version remplacée est copiée
  dans `.versions/`. 🗂 « Mes fichiers » rejoint un fichier pour le relire ou le modifier.
- **Assistant plus libre** : consignes moins restrictives (pas de refus ni de morale inutiles).
- **ACEE** : quatre nouveaux domaines à valider sur jeux scellés : pourcentages, équations du
  premier degré, tri, comptage de lettres.

## Nouveau v0.8.4 : installation automatique et autodiagnostic

L'installeur propose trois cases (cochées par défaut) : **moteur neuronal PyTorch adapté au PC**
(CPU sans GPU NVIDIA, CUDA avec), **intelligence évolutive activée**, **Ollama et modèle Atlas
recommandé** (taille demandée une seule fois avant téléchargement). Les modules Word, Excel,
PowerPoint et images sont installés d'office. À chaque démarrage, **Vérifier & réparer** contrôle
les composants ; modules et PyTorch manquants sont réparés automatiquement, le reste en un clic.
La veille web accepte les adresses complètes, 100 thèmes et 500 domaines, jusqu’à 100 pages par
cycle (5000 sources gardées sur le PC), propose « Tester la recherche » et garde l’historique. Voir GUIDE_INSTALLATION.md.

## Nouveau v0.8.3 : vrai logiciel de bureau

`Atlas-IA.exe` ouvre Atlas dans sa propre fenêtre (Tauri + WebView2 de Windows), avec son icône,
sans navigateur ni fenêtre noire. Fermer la fenêtre arrête Atlas. Les mises à jour sont proposées
dans une boîte de dialogue Windows. `DEMARRER.bat /console` garde l'ancien mode.

## Nouveau v0.8.1 : installeur Windows et mises à jour automatiques

**Voir GUIDE_INSTALLATION.md.** `Atlas-IA-Setup.exe` installe Atlas sans droits administrateur,
avec raccourcis et désinstalleur (choix de garder ses données). À chaque démarrage, Atlas propose
la nouvelle version publiée sur GitHub : empreinte SHA-256 vérifiée, sauvegarde dans `_backups/`,
tests puis retour arrière automatique en cas d'échec. Mise à jour manuelle : `METTRE_A_JOUR.bat`.

## Nouveau v0.8-exp : intelligence évolutive (ACEE, DNGE, ANRE, Guardian)

**Commence par GUIDE_V08.md.** Un bouton « Activer l'intelligence évolutive ATLAS » démarre, en
arrière-plan et sous la surveillance d'un processus Guardian indépendant, un noyau cognitif qui
raisonne sans LLM (ACEE, langue interne ACL), une usine de réseaux neuronaux qui crée, agrandit et
élague ses réseaux (DNGE, langage ADL) et un laboratoire qui invente et compare des architectures
(ANRE). Quatre nouveaux onglets, un rapport quotidien, un mode d'indépendance stricte vérifié
techniquement. Le mode classique reste inchangé. Version expérimentale : voir la section « Ce qui
est opérationnel » du guide.

## Nouveau v0.7 : skills, agents, langages et évolution autonome

**Commence par GUIDE_V07.md.**

Nouvel onglet **Skills & agents** : pack Atlas de 12 agents et 6 skills, création et
modification manuelles, import en masse depuis GitHub des dépôts sous licence libre
(texte Markdown uniquement, aucun script exécuté). Voir **GUIDE_SKILLS.md**.
Atlas choisit automatiquement l'agent et les skills utiles à chaque message, et propose des skills selon le dossier de projet.
Le Studio teste maintenant 18 langages et peut installer des bibliothèques Python et JavaScript
à la demande. Voir **GUIDE_LANGAGES.md**.
Atlas crée et améliore aussi ses propres skills, avec tests, versions et retour arrière
(niveaux Proposer, Semi-auto, Auto).

## Nouveau v0.6 : catalogue IA, rig et Android expérimental

**Commence par GUIDE_V06.md.** Installe et démarre sur un seul PC ; sélection
automatique d’un généraliste et d’un spécialiste du code avec téléchargement
local après confirmation, prise en compte du disque et de la VRAM multi-GPU
du PC. Superviseur multi-GPU expérimental (ATLAS_RIG.bat), serveur GGUF local
optionnel (ATLAS_GGUF_LOCAL.bat), prototype indépendant depuis corpus local
(ENTRAINER_ATLAS_NATIF.bat) et lanceur éco Android Termux (GUIDE_ANDROID.md).
Aucun rig obligatoire. Aucun poids neuronal ni APK inclus. Pour partager un même GGUF avec des téléphones (RPC + SSH expérimental, non validé), voir GUIDE_CERVEAU_PARTAGE.md.

## Nouveau v0.5 : cluster adaptatif, apprentissage programmé et stockage externe

**Commence par GUIDE_V05.md**, puis TECHNOLOGIES.md (étude des principaux projets
GitHub et modèles). Cluster intelligent et Disques & NAS sont ajoutés à l'interface.
ATLAS_CLUSTER_AUTO.bat : reconstruction automatique entre requêtes, scheduling LoRA
sur corrections validées, découpage par mémoire libre. Budgets CPU/GPU/RAM/VRAM
et disque configurables, INT4 et streaming disque expérimentaux pour l'inférence,
PC experts MoE dédiés, lot de demandes parallèles, Qwen3-235B optionnel et connecteur
de modèles externes HTTP strictement loopback.

Utilise un petit modèle d'abord. Tests neuronaux non exécutés ici, les scripts Windows
les lancent sur le poste cible. Voir VALIDATION.txt pour la différence entre les tests
réussis et les fonctions expérimentales. Les modèles et fichiers du NAS ne sont jamais
déplacés silencieusement. La base active reste locale ; les notes, snapshots et
adaptateurs validés peuvent s'archiver sur le volume sélectionné.

## v0.4 : modèle neuronal réparti sur plusieurs PC

**Lis GUIDE_DISTRIBUE.md**. Le nouveau moteur expérimental répartit les couches réelles d'un **même** Qwen3 (dense ou MoE) en fonction de la RAM/VRAM libre des machines inscrites. Il ne duplique pas le modèle en mémoire sur chaque PC. Les poids sont chargés par plages via Safetensors, les activations circulent par TLS et les gradients reviennent lors de l'entraînement LoRA. Le coordinateur peut exposer le modèle partagé dans le chat Atlas par un pont local. Le moteur v0.3/Ollama reste indépendant et utilisable normalement.

- Nouvelle installation séparée : INSTALLER_DISTRIBUE.bat sur les PC participants et le coordinateur.
- Déploiement : ATLAS_DISTRIBUE.bat et NOEUD_MODELE.bat.
- Modèles en BF16/FP32 (pas encore les poids quantifiés GGUF Ollama).
- Test TLS d'un réseau miniature vérifié ; les vrais tests Qwen3, CUDA et LAN/VPN sont à exécuter sur tes machines. L'installation distribuée exécute deux tests Qwen3 miniatures avant de proposer le grand modèle.
- Contexte maximal 1 024 tokens, génération séquentielle sans KV cache, adaptation distribuée manuelle, pas de répartition à chaud ni de promesse de vitesse linéaire.

La v0.4 conserve les données locales et les fonctions précédentes. Sauvegarde le dossier de données avant migration.

## v0.3 : modèle Atlas-MoE et adaptation neuronale locale

**Lis GUIDE_NEURONAL.md** pour l'installation du véritable modèle local, la détection automatique du PC, les profils d'inférence et d'entraînement, l'apprentissage de corrections, le scheduler LoRA, la comparaison avant/après et les versions réversibles.

La v0.3 crée un alias modèle Ollama local Atlas à partir de Qwen3 et vérifie qu'il s'agit bien d'un MoE pour la variante 30B. Une branche CUDA optionnelle entraîne un adaptateur réellement distinct, à partir d'exemples validés, et accepte uniquement les candidats ayant passé les contrôles de validation. Les données existantes de la v0.2 sont conservées. Les poids préentraînés ne sont pas embarqués dans le ZIP.

Les fonctionnalités de la v0.2 sont toujours présentes et documentées ci-dessous. 

Assistant généraliste, studio de programmation autonome, mémoire documentaire automatique, moteur local interchangeable, profil matériel et réseau de calcul chiffré. Interface française pour Windows 10/11 64 bits. Python 3.10+ (3.12 conseillé). Le serveur web de l'interface et Ollama restent sur la boucle locale ; seules les recherches demandées, la veille activée, le téléchargement de modèles/images et les inférences explicitement distribuées communiquent avec d'autres machines.

## Démarrage rapide et migration

1. Décompresse entièrement le ZIP dans un **nouveau dossier** utilisateur. Ferme l'ancien Atlas avant de lancer celui-ci.
2. Installe [Python 3.12](https://www.python.org/downloads/windows/) et [Ollama Windows](https://ollama.com/download/windows).
3. Double-clique sur **INSTALLER.bat**. Le script crée un environnement virtuel et installe les petites dépendances de recherche, lecture PDF et TLS ; il exécute les tests.
4. Double-clique sur **DEMARRER.bat**. Laisse la console ouverte. Atlas affiche une adresse locale dans ton navigateur.
5. Ouvre **Atlas-MoE & évolution**, choisis Automatique et installe le modèle Atlas conseillé (plusieurs Go). Si Ollama ne démarre pas, ouvre Diagnostics et clique Démarrer le moteur.
6. Sélectionne « Automatique (matériel) » dans le chat. Le moteur choisit le modèle installé et une taille de contexte estimée selon la RAM/VRAM disponible.

**Migration v0.1/v0.2 :** les conversations et connaissances sont dans `%LOCALAPPDATA%\Atlas IA Local\atlas.sqlite3`, non dans le dossier du programme. La v0.3 réutilise cette base et ajoute une table de corrections validées sans supprimer les tables existantes. Ferme Atlas et sauvegarde tout le dossier de données avant migration. Les modèles déjà téléchargés restent dans le dossier Ollama habituel. N'exécute pas simultanément deux instances Atlas sur le même PC (port dédié 11435).

## Quelle puissance a Atlas ?

Ce logiciel n'est pas lui-même un modèle entraîné. Ses capacités dépendent du modèle et du matériel. **Diagnostics & modèles → Mesurer le modèle sélectionné** demande une courte génération et lit les vrais compteurs Ollama : tokens/s de génération et d'entrée, durée de chargement, tokens réellement produits et temps total. Ce sont des mesures de vitesse, pas des scores d'intelligence. Répète le test à chaud et à froid ; compare sur le même modèle et la même demande. La consommation mémoire du modèle et le débit réseau influencent les performances.

| Modèle | Architecture | Taille approximative du fichier de modèle |
|---|---|---:|
| qwen2.5:3b | dense | 1,9 Go |
| qwen3:4b | dense | 2,5 Go |
| qwen2.5:7b | dense | 4,7 Go |
| qwen3:8b | dense | 5,2 Go |
| qwen2.5:14b | dense | 9 Go |
| qwen3:14b | dense | 9,3 Go |
| qwen3:30b | MoE, 30B total / ~3B actifs | 19 Go |
| qwen2.5:32b | dense | 20 Go |

Le catalogue est indicatif, non exhaustif. Tu peux installer d'autres modèles locaux compatibles via la CLI Ollama ou ses outils, puis Atlas les détecte. Le modèle Qwen3-30B-A3B est une vraie architecture Mixture of Experts (128 experts, huit activés par token, environ 3 milliards de paramètres actifs). Les poids totaux doivent néanmoins être stockés ou accessibles ; il faut aussi de la mémoire pour le cache, le moteur et le système. Qwen3 est distribué sous une licence Apache 2.0. Consulte toujours la licence du modèle exact que tu choisis.

### Adaptation automatique

Atlas mesure la RAM totale/disponible, les cœurs logiques et, lorsque `nvidia-smi` est installé, les GPU NVIDIA, leurs VRAM totale et libre. Le profil est rafraîchi périodiquement et à chaque résolution après expiration du cache. Il choisit le meilleur modèle *déjà installé* estimé compatible, un contexte de 4K à 32K et une longueur de réponse adaptée ; les réglages manuels restent disponibles. La sélection est une heuristique conservatrice, pas une preuve de compatibilité. Elle ne s'appuie pas sur une somme fictive de VRAM distante. Les GPU AMD/Intel peuvent être utilisés par Ollama selon sa compatibilité, mais leur VRAM n'est pas mesurée dans Atlas 0.2. En cas d'erreur mémoire, sélectionne un modèle plus petit ou réduis le contexte. Atlas ne télécharge jamais un modèle sans action de l'utilisateur.

## Studio autonome : coder, tester, corriger

### Installation du moteur de tests

Installe [Docker Desktop Windows](https://docs.docker.com/desktop/setup/install/windows-install/) avec le backend WSL2 et les conteneurs Linux. Utilise une version à jour, les conditions de licence de Docker Desktop s'appliquent (Docker Engine local compatible possible sur Linux). Démarre Docker, puis lance **PREPARER_TESTS.bat**. Choisis uniquement les environnements désirés et confirme le téléchargement des images officielles. Chaque image peut occuper plusieurs centaines de Mo ou plus.

### Utilisation

- Ouvre **Studio autonome**. Choisis le langage testé et décris le projet, avec comportements attendus et cas limites.
- Optionnel : colle le code d'un fichier principal existant et/ou tes propres tests. Tes tests seront conservés.
- Clique sur **Vérifier Docker & image**, puis sur **Créer, tester, corriger**.
- Atlas utilise aussi les connaissances locales pertinentes et génère d'abord un fichier de tests distinct (ou garde les tiens), puis produit le code sous forme de manifeste JSON. Les chemins sont vérifiés et les tests restent figés.
- Il lance la commande prédéfinie dans Docker, relève la sortie et le code retour. En cas d'échec, il soumet le journal et le code précédent au modèle, réécrit le projet, relance les mêmes tests, jusqu'à la réussite ou épuisement des essais (1 à 5).
- Consulte le journal, ouvre le fichier, télécharge le ZIP de projet avec le rapport JSON. Un résultat « tests générés réussis » signifie uniquement que les tests exécutés se sont terminés avec succès, pas que le programme est parfaitement correct ou sûr. Fournis tes propres tests si possible.
- Le bouton Arrêter demande l'annulation ; une génération Ollama déjà en cours peut devoir se terminer avant l'arrêt.

### Langages exécutables

| Langage | Fichier principal | Fichier de tests | Image |
|---|---|---|---|
| Python | solution.py | test_solution.py | python:3.12-slim |
| JavaScript | solution.js | test_solution.js | node:22-bookworm-slim |
| C | solution.c | test_solution.c | gcc:14 |
| C++ | solution.cpp | test_solution.cpp | gcc:14 |
| Rust | solution.rs | test_solution.rs | rust:1.85-slim-bookworm |
| Go | solution.go | solution_test.go | golang:1.24-bookworm |
| Java | Solution.java | TestSolution.java | eclipse-temurin:21-jdk |
| Ruby | solution.rb | test_solution.rb | ruby:3.3-slim |
| PHP | solution.php | test_solution.php | php:8.3-cli |

Le chat continue d'accepter n'importe quel langage. L'exécution automatique est limitée aux neuf environnements prédéfinis et principalement aux bibliothèques standard. Pas de téléchargement de dépendances ni de compilation pour microcontrôleur/carte électronique dans la v0.2. Les contrats et images sont extensibles par un développeur dans `atlas/sandbox.py`. Les programmes générés sont encore de taille modeste (12 fichiers, 50 000 caractères, contexte du modèle). Pas encore d'éditeur complet de dépôt Git, ni de modification arbitraire du disque.

### Isolation

Les tests s'exécutent uniquement dans un conteneur local Linux, sans réseau, sans socket Docker, avec projet monté en lecture seule, système de fichiers racine en lecture seule, utilisateur non privilégié, suppression des capacités, RAM/CPU/processus limités, temporisation et répertoire temporaire limité. Pas de repli vers des commandes hôte. L'image préinstallée est identifiée par son ID avant exécution. Le moteur local Docker et le système hôte doivent être à jour. Docker diminue les risques mais ne constitue pas une garantie absolue de sécurité (vulnérabilités de conteneur possibles). N'exécute pas un code inconnu sur le système hôte. En cas de fermeture brutale, vérifie dans Docker Desktop qu'aucun conteneur `atlas-test-...` ne reste actif.

## Apprentissage automatique sur Internet

1. Ouvre **Apprentissage web**.
2. Renseigne des sujets publics précis, par exemple `Python unittest` ou `architecture KiCad`.
3. Saisis les domaines auxquels tu fais confiance, par exemple `docs.python.org`, `docs.ollama.com`, `docs.kicad.org`. Un domaine par ligne.
4. Configure l'intervalle de 15 minutes à 7 jours et le nombre de pages (1 à 8). Active la collecte périodique, puis Enregistrer. Le bouton Apprendre maintenant lance un cycle manuel.
5. Atlas recherche les documents, ne lit que les domaines autorisés en HTTPS, vérifie les redirections, extrait du texte, conserve URL/date et déduplique ou met à jour les connaissances. La mémoire est automatiquement utilisée à la demande (recherche par mots-clés). Dans Mémoire locale, tu peux lire, corriger et supprimer chaque connaissance.

La veille est opt-in, désactivée initialement, et tourne seulement quand Atlas fonctionne. Elle est plafonnée à 250 sources dans cette version. Retirer/arrêter la veille peut interrompre entre deux pages ; une requête déjà envoyée peut finir. Les données collectées sont des extraits non vérifiés, pas des vérités : une source peut contenir des erreurs ou des instructions malveillantes. Atlas ne lance aucun code provenant des pages et ne réentraîne pas automatiquement le modèle. Ce n'est pas du fine-tuning ; le cycle LoRA v0.3 ne traite que les exemples de réponse approuvés. Les requêtes thématiques et l'adresse IP sont visibles par les services de recherche et les sites. N'entre pas de données secrètes dans les thèmes. Les pages peuvent être bloquées, sous abonnement ou dépendantes de JavaScript.

## Plusieurs ordinateurs reliés en réseau

Voir **GUIDE_RESEAU.md**. Le maître peut inscrire jusqu'à huit nœuds de confiance, chacun avec son propre modèle, propre CPU/GPU, identifiant, secret et empreinte de certificat TLS. Le maître lance en parallèle des avis indépendants (design, revue, debug) et utilise ces avis pour synthétiser une réponse. Dans Studio, les experts réseau contribuent à la conception du projet ; une deuxième autorisation explicite permet de leur faire analyser le code et les journaux en cas d’échec. Les nœuds exécutent exclusivement des inférences, pas des commandes Windows.

**Ce n'est pas du sharding de modèle :** les paramètres d'un seul modèle ne sont pas répartis entre les cartes vidéo des PC. L'avantage est un débit cumulé et la diversification des réponses pour les sous-tâches indépendantes ; une demande individuelle peut aussi prendre plus de temps en attendant le nœud le plus lent. Le vrai partage des couches/tensors entre machines exige un moteur d'inférence distribué distinct, un réseau performant et une analyse de sécurité. Il n'est pas intégré. MoE interne à Qwen3 et pool d'experts Atlas sont deux architectures complémentaires mais différentes.

## Vie privée, autorisations, limites

- Pas d'API IA payante obligatoire, pas de compte Atlas et pas de quota de conversations. Les modèles ont leurs propres capacités, biais, refus éventuels, tailles de contexte et licences. Le logiciel est livré en source modifiable.
- Ollama est démarré par Atlas sur 127.0.0.1:11435 avec `OLLAMA_NO_CLOUD=1`. Les modèles cloud sont exclus. L'interface est également liée à 127.0.0.1, avec token de session et contrôle d'origine.
- Le chat Internet utilise DDGS et un lecteur HTTP(S) public, lecture seule. La recherche transmet une requête à des moteurs externes, avec le risque de divulgation inhérent. Choisis « Désactivé » pour les demandes privées. L'app ne prétend pas garantir l'absence de télémétrie de l'OS/navigateur.
- Experts réseau désactivés pour chaque demande par défaut. Quand cochés et confirmés, le nouveau message est envoyé aux PC inscrits (Studio : cahier des charges ; code et journaux seulement avec la deuxième autorisation), sans historique ni mémoire attachée. Ne partage pas de données sensibles avec des machines non fiables. Les secrets des nœuds sont stockés localement dans le profil utilisateur, non chiffrés sur disque.
- Aucune exécution directe arbitraire de commandes système. Les tests utilisent uniquement les environnements contrôlés. Les programmes doivent être vérifiés avant utilisation.
- La navigation JavaScript interactive, l'usage de comptes web, le pilotage global de Windows, la voix, la vision, l'OCR, la multimodalité, les agents de modification de dépôts réels, la répartition des poids, le RAG vectoriel et le fine-tuning distribué/complet restent à développer. La v0.3 ajoute un fine-tuning LoRA local optionnel (voir GUIDE_NEURONAL.md).

## Architecture des fichiers

```
atlas/
  server.py         API HTTP locale et sessions
  ollama.py         inférence locale, mesures, gestion des modèles
  resources.py      détection RAM/CPU/NVIDIA, profil et sélection
  assistant.py      chat, recherche, mémoire, synthèse des experts
  memory.py         base SQLite (chats, notes, apprentissage dédupliqué)
  web.py            lecture publique HTTPS/HTTP, garde domaine et IP
  learner.py        planificateur et veille documentaire
  sandbox.py        contrats des runtimes, Docker local limité
  studio.py         génération, tests figés, correction, export ZIP
  cluster.py        registre et client HTTPS authentifié
  worker.py         nœud d'inférence TLS et identité
  static/           interface française
  brain.py          alias Atlas, choix automatique, moteur neuronal privé
  brain_config.py   modèles, profils LoRA, checkpoints
  experience.py     corrections, séparation apprentissage/validation
  evolution.py      planificateur, versions, promotion/rollback
  neural_runtime.py entraînement et inférence HF/PEFT optionnels
tests/              tests unitaires et intégration
```

Données : `%LOCALAPPDATA%\Atlas IA Local\`; projets dans `projets\`, nœuds dans `nodes.json`, veille dans `learning.json`. Les identités privées du worker sont sous `%LOCALAPPDATA%\Atlas IA Worker\`. Sauvegarde uniquement sur un stockage privé. Ferme les programmes avant sauvegarde, ne partage pas les clés.

## Validation

Tests : `python -m unittest discover -s tests -v` ou TESTER.bat. Une communication HTTPS réelle sur loopback est testée avec un moteur simulé. Docker et Ollama ne sont pas présents dans l'environnement de développement ; la génération, la boucle de réparation et les appels web utilisent des doubles de test. Vérifie les images, le débit réel, la compatibilité des modèles, l'interface Windows et un réseau physique sur tes machines. Voir VALIDATION.txt. La branche LoRA est également testée avec un moteur simulé ; aucun entraînement GPU réel n'a été exécuté.

## Sources techniques

- https://docs.ollama.com/faq — mode local
- https://docs.ollama.com/api/chat — inférence et compteurs
- https://ollama.com/library/qwen3 — Qwen3 et variantes
- https://qwenlm.github.io/blog/qwen3/ — architecture MoE, licence
- https://docs.docker.com/reference/cli/docker/container/run/ — paramètres du sandbox
- https://docs.docker.com/engine/network/drivers/none/ — isolation réseau
- https://github.com/ggml-org/llama.cpp/blob/master/tools/rpc/README.md — RPC expérimental et avertissement de sécurité
