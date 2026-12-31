# Plugins
ouvre: plugins-open
fenetre: plugins-dialog

## plugins | Les plugins d'Atlas
montre: #plugins-mine
questions: c'est quoi un plugin ; atlas peut-il utiliser excel ou freecad ; éteindre un plugin ; supprimer un plugin ; mettre à jour un plugin ; revenir à l'ancienne version d'un plugin
mots: plugin extension logiciel service installer retirer version mise à jour éteint allumé clé coffre
voir: plugins-decouvrir plugins-ajouter plugins-chat connecteurs-ajouter
Un plugin apprend à Atlas à travailler avec un logiciel ou un service : un tableur, un dessin en 3D, une maison connectée…
Pourquoi: Tu demandes le résultat, et Atlas se sert du bon outil.
Comment: Ouvre « Plugins ». Les plugins installés sont en haut, avec leur état réel. Tous les autres sont dessous, prêts à installer. | Allume ou éteins un plugin avec sa case. | « Droits, outils, activité » montre ce qu'il peut faire et la règle de chaque outil. | « Chercher les mises à jour » compare avec les versions en ligne. Rien ne change sans ton clic. | « Revenir à » reprend la version d'avant. « Retirer », dans « Droits, outils, activité », enlève le plugin, et garde tes fichiers et tes savoir-faire.
Exemple: Le plugin « Excel » est en veille. Tu demandes une formule dans ton classeur : il démarre, travaille, puis s'arrête.
Conseil: Un plugin tourne avec tes droits sur ce PC. N'installe que ceux en qui tu as confiance. Un plugin ne démarre que s'il est utile, et s'arrête après dix minutes sans travail. Tes clés sont chiffrées dans le coffre de ce PC. Si une nouvelle version demande plus de droits, l'ancienne reste en service jusqu'à ta réponse. Dans Neural Live, chaque plugin a son point, qui ne s'anime que s'il travaille vraiment.

## plugins-decouvrir | Trouver et installer un plugin
reglages: plugins-query plugins-domain plugins-origin
saisie: plugins-query=modifier un classeur Excel
questions: trouver un plugin ; installer un plugin ; quels plugins existent ; je ne vois aucun plugin ; traduire la fiche d'un plugin ; que veut dire non vérifié ; pourquoi un plugin ne s'installe pas
mots: catalogue plugin chercher domaine claude cowork openai vérifié traduire anglais installer compte
voir: plugins plugins-ajouter
Le catalogue réunit plusieurs centaines de plugins, dans 25 domaines. Tu peux chercher en français, même si la fiche est en anglais.
Comment: Ouvre « Plugins » : toute la liste est là, ceux qu'Atlas a essayés en premier. | Écris ce que tu veux faire, ou choisis un domaine. | Lis la fiche : éditeur, version, compte demandé, ce qu'il lance sur ton PC. | « Traduire en français » utilise ton IA locale. « Voir l'original » revient au texte de départ. | « Voir et installer », puis « Installer et allumer », le télécharge, vérifie son empreinte et l'essaie. | « Mes domaines » fait passer devant ce qui t'intéresse.
Exemple: Tu écris « allume la lumière du salon » : Home Assistant arrive en premier.
Conseil: « Vérifié » veut dire qu'Atlas a vraiment installé ce plugin et s'en est servi pendant ses essais. « Non vérifié » veut dire que personne ne l'a essayé avec Atlas. « Inconnu » veut dire que l'éditeur ne donne pas l'information. Certains plugins ne peuvent pas être installés par Atlas : la raison est écrite. Une traduction automatique peut se tromper ; les commandes et les noms restent d'origine. Sans Internet, la liste livrée avec Atlas reste lisible.

## plugins-ajouter | Ajouter un plugin à moi
reglages: plugins-file plugins-folder plugins-url
saisie: plugins-folder=D:\Plugins\mon-plugin ; plugins-url=https://github.com/auteur/mon-plugin
montre: #plugins-add
questions: ajouter mon propre plugin ; installer un plugin depuis github ; installer un plugin en zip ; ajouter un catalogue de plugins ; plugin codex
mots: plugin zip dossier nas github catalogue codex claude ajouter manuel
voir: plugins plugins-decouvrir packs
Tu peux ajouter un plugin toi-même, au format Claude ou Codex. Atlas le trouve dès la question suivante.
Comment: Ouvre « Plugins », puis « Ajouter un plugin à moi ». | Choisis un fichier .zip, ou un dossier du PC ou du NAS, ou colle une adresse GitHub. | Lis sa fiche, puis allume-le.
Exemple: Un dossier D:\Plugins\mon-plugin qui contient un skill « Mes devis ».
Conseil: Il arrive éteint et « non vérifié ». Un fichier piégé ou abîmé est refusé, et rien n'est gardé. Les actions automatiques d'un plugin (« hooks ») sont ignorées. L'adresse d'un catalogue GitHub ajoute toute sa liste à la fenêtre « Plugins », sans rien installer.

## plugins-chat | Les plugins dans une discussion
ouvre: -
fenetre: -
montre: .plugin-used
questions: comment savoir si un plugin a servi ; atlas me propose un plugin ; refuser un plugin ; atlas a choisi le mauvais plugin ; atlas retient comment utiliser un plugin
mots: plugin utilisé proposition refuser bon mauvais choix savoir-faire actions réponse
voir: plugins connecteurs-chat reflexes
Atlas choisit lui-même le plugin utile à ta demande, et te montre lequel a servi.
Pourquoi: Tu vois ce qui a vraiment été fait, et Atlas choisit mieux avec tes réponses.
Comment: Coche « Plugins » dans « Options », sous la zone de texte. | S'il manque un plugin, Atlas te le propose : « Voir et installer » ou « Continuer sans ». Un refus vaut pour toute la discussion. | Sous la réponse, lis « Plugin utilisé » : son nom, sa version et ses actions réussies. Le détail de chaque action est dans la même réponse. | « Bon choix » ou « Mauvais choix » : Atlas s'en souvient pour une demande proche. | « Ça a marché » : Atlas garde la méthode dans une fiche de savoir-faire.
Exemple: « Plugin utilisé : Excel, version 2.6.6, 2 actions, 2 réussies ».
Conseil: Un savoir-faire n'est créé que si tu confirmes la réussite. Il ne contient ni tes clés ni le texte de ta demande. Après un changement de version, il est marqué « À revérifier ». La liste sous la réponse vient des vraies actions, pas de ce que l'IA raconte.
