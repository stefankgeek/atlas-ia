# Atlas apprend de ses erreurs
ouvre: mistakes-open
fenetre: mistakes-dialog

## corriger-atlas | Corriger Atlas dans la discussion
reglages: mistakes-learn
montre: .mistake-card
questions: atlas s'est trompé ; comment corriger atlas ; il refait la même erreur ; retenir ma correction ; ne plus se tromper
mots: erreur corriger correction tromper faux retenir fiche exercice apprendre
voir: reviser-erreurs correction-verifiee retiens-le comprendre-demande
Quand tu dis à Atlas qu'il s'est trompé et que tu donnes la bonne réponse, il en tire une fiche et un exercice.
Pourquoi: Il relit la fiche quand la même question revient. S'il redit quand même l'erreur, Atlas l'écrit sous la réponse.
Comment: Écris ta correction comme tu parles : « non, c'est 3,3 V, pas 5 V » ou « c'est faux, la capitale est Canberra ». | Une carte montre ce qu'Atlas a retenu. « Modifier » et « Oublier » restent disponibles. | S'il hésite, il demande d'abord : appuie sur « Retenir ». | Si tu as seulement écrit « c'est faux », appuie sur « Donner la bonne réponse ».
Exemple: « Quelle est la tension d'un ESP32 ? », il répond 5 V, tu écris « non, c'est 3,3 V, pas 5 V ». La prochaine fois, il a ta correction sous les yeux.
Conseil: Atlas garde tes mots, sans vérifier s'ils sont vrais. Une conversation éphémère, exclue, avec un fichier joint, sans la case « Mémoire » ou avec un modèle sans refus n'apprend rien. Les fiches ne partent jamais vers une IA en ligne. Décoche la case pour ne plus rien retenir.

## reviser-erreurs | Refaire les exercices tirés de tes corrections
reglages: mistakes-enabled mistakes-find
montre: #mistakes-sum
questions: réviser les erreurs ; atlas a-t-il retenu ma correction ; exercices de mes corrections ; combien d'erreurs corrigées
mots: réviser révision exercice erreur retenue progrès répétition
voir: corriger-atlas correction-verifiee examen-passer
Atlas repose à ton IA les questions sur lesquelles tu l'as corrigée, pour voir si elle répond juste.
Comment: Ouvre « Erreurs corrigées ». | « Réviser maintenant » lance les exercices en attente. « Essayer » n'en lance qu'un. | « Su sans la fiche » : ton IA répond juste toute seule. « Juste avec la fiche » : elle a besoin de ta correction. « Encore faux » : réécris la bonne réponse plus clairement.
Exemple: Un exercice réussi revient après 1, 3, 7, 21, 60 puis 120 jours. Un exercice raté revient le lendemain.
Conseil: Atlas compare lui-même les nombres et les mots précis. Pour une phrase, ton IA compare les deux réponses : c'est une estimation. Au plus 5 exercices partent tout seuls par heure, et le chat passe toujours avant.

## correction-verifiee | « C'est vérifié »
montre: #mistakes-list
questions: entraîner avec mes corrections ; à quoi sert c'est vérifié ; ma correction change-t-elle l'ia
mots: vérifié vérifier entraînement correction approuver poids
voir: corriger-atlas entrainer-memoire enseigner-correction savoir-partage
La fiche aide Atlas tout de suite, sans changer ton IA. « C'est vérifié » ajoute la correction aux exemples du prochain entraînement.
Comment: Relis la bonne réponse. Écris-la comme Atlas devrait la dire. | Appuie sur « C'est vérifié », sous la réponse ou dans « Erreurs corrigées ».
Exemple: « c'est 3,3 V, pas 5 V » devient « Un ESP32 s'alimente en 3,3 V », puis « C'est vérifié ».
Conseil: Ne valide que ce dont tu es sûr. « Oublier » retire aussi l'exemple, mais un entraînement déjà fait ne se désapprend pas.
