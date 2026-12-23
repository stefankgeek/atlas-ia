# Atlas v0.8-exp — intelligence évolutive : ACEE, DNGE, ANRE et Guardian

Version expérimentale du 20 décembre 2026, branche `claude/project-thread-fwpgh1`.
Elle s'installe comme la v0.7 (`INSTALLER.bat` puis, pour les réseaux neuronaux,
`INSTALLER_NEURONAL.bat`). Tes données existantes ne sont pas modifiées : tout ce qui est nouveau
va dans le sous-dossier `evolutive` du dossier de données d'ATLAS.

**Le fonctionnement classique ne change pas.** Tant que tu n'as pas cliqué sur
« Activer l'intelligence évolutive ATLAS », aucun processus supplémentaire ne démarre.

## 1. Ce que font les quatre moteurs

| Moteur | Rôle | Ce qu'il fait réellement dans cette version |
|---|---|---|
| **ACEE** (noyau cognitif) | Comprendre, raisonner, apprendre, savoir ce qu'il sait | Traduit le français dans sa langue interne **ACL**, calcule exactement, déduit par règles, prolonge des suites (y compris par recherche d'hypothèses de récurrence), mémorise faits et règles avec provenance et confiance, détecte les contradictions, oublie de façon contrôlée, s'entraîne sur des exercices vérifiables, se valide sur des **jeux de test scellés**, calibre sa confiance, choisit lui-même quoi étudier (curiosité). |
| **DNGE** (croissance neuronale) | Créer, entraîner, agrandir et réduire ses réseaux | Usine : conçoit 3 architectures **ADL** différentes, les entraîne sur des octets bruts (sans tokenizer), garde la meilleure si elle ne régresse pas. Croissance : élargir (Net2Net), approfondir (bloc résiduel initialisé à l'identité), élaguer. Chaque version est sauvegardée et restaurable. |
| **ANRE** (laboratoire) | Inventer et comparer des architectures | Neuroévolution : mutations d'architectures ADL, dont des **fonctions d'activation inventées** (formules), évaluation multiobjectif (précision, paramètres, temps), front de Pareto, généalogie, mémoire de ce qui a déjà été testé, stratégie de mutation apprise, confirmation sur plusieurs graines contre des références. Compare aussi un modèle de langage **par octets** et un modèle **à tokenizer**. |
| **Guardian** (protection) | Protéger ton PC et tes données | Processus séparé qui lance et surveille les moteurs : budget CPU appliqué par suspension mesurée, threads limités, GPU masqué sauf autorisation, arrêt si la RAM des moteurs dépasse le budget, pause si la RAM système, le disque, la température ou la batterie passent sous les seuils, pause pendant que tu utilises le chat, arrêt d'urgence. |

## 2. Les deux langages d'ATLAS

**ACL (Atlas Concept Language)**, la langue de pensée d'ACEE. Exemples :

```
(fait est-un chat mammifère)
(règle (si (est-un ?x mammifère)) (alors (a ?x poil)))
(calc (* 17 23))
(question (est-un chat ?quoi))
(suite 2 4 8 16)
```

Tu peux lui parler en français dans l'onglet ACEE (« Parler à ACEE ») : il affiche la traduction
ACL, la voie de raisonnement, sa confiance et le temps de calcul. Le bouton « Enseigner »
ajoute un fait ou une règle à sa mémoire, en français ou directement en ACL.

**ADL (Atlas Design Language)**, le langage dans lequel DNGE et ANRE décrivent leurs réseaux.
Un document ADL est validé puis compilé en PyTorch à partir d'opérations autorisées. Il n'exécute
jamais de code généré. Chaque architecture a une empreinte et une explication en français. Quand
ANRE invente une fonction d'activation qui gagne une confirmation, elle devient un **nouveau mot**
du langage (par exemple `atlas_act_0e2263`, f(x) = x × tanh(−x)).

## 3. Mise en route

1. Lance `INSTALLER.bat` (installe aussi `psutil`, nécessaire à Guardian).
2. Pour DNGE et ANRE : lance `INSTALLER_NEURONAL.bat` (PyTorch dans `.venv_neural`). Sans PyTorch,
   ACEE et Guardian fonctionnent, et DNGE/ANRE indiquent qu'ils attendent PyTorch.
3. Démarre ATLAS (`DEMARRER.bat`), puis clique sur **✺ Activer l'intelligence évolutive ATLAS**
   en haut de la barre latérale. Le mode par défaut est « Évolution permanente ».
4. Ouvre les onglets ACEE, DNGE, ANRE et Guardian depuis la barre latérale.
5. Facultatif : dans l'onglet ACEE, coche « Autoriser ACEE à observer mes conversations ». Les
   courriels, téléphones, IBAN, cartes, clés et mots de passe sont masqués avant enregistrement ; un
   message contenant « confidentiel » ou « ne pas enregistrer » est ignoré. Tu peux supprimer une
   expérience, toutes celles d'une conversation, ou tout.

Limites par défaut de Guardian (prudentes, ton matériel n'étant pas encore connu) : 40 % du CPU,
moitié des threads, 25 % de la RAM, 2 Gio laissés à Windows, 10 Gio de disque réservés, GPU masqué,
pause sur batterie et pendant que tu utilises ATLAS, pause à 85 °C et arrêt à 95 °C pour le CPU
(80/90 °C pour le GPU). Tout se règle dans l'onglet Guardian.

## 4. Les modes

| Mode | Effet |
|---|---|
| Classique | ATLAS comme avant, moteurs arrêtés. |
| Observation | ACEE analyse les conversations autorisées, sans intervenir. |
| Élève | ACEE étudie ; les modèles locaux d'Ollama servent de professeurs, réponses toujours vérifiées. |
| Hybride | L'assistant répond, ACEE ajoute sa vérification sans LLM quand il sait répondre. |
| Autonomie partielle | ACEE répond seul aux demandes de ses compétences **validées** ; sinon l'assistant répond. |
| Indépendance stricte | Aucun LLM : le chat ne répond qu'avec ACEE (ou dit qu'il ne sait pas), les moteurs tournent avec une garde qui bloque toute connexion réseau et tout import d'un client LLM. |
| Recherche | DNGE et ANRE seulement. |
| Évolution permanente | ACEE, DNGE et ANRE ensemble, en continu. |

Changer de mode redémarre proprement les moteurs ; les tâches en cours reprennent ensuite.

## 5. Propositions d'expériences

ATLAS propose lui-même des tests dans l'onglet ANRE, avec le pourquoi, le coût, le risque et le
critère de réussite : octets contre tokenizer, nouveaux experts (parité, inversion de chiffres),
recherche longue de 20 générations. Les expériences « courtes » sont préautorisées par défaut ;
décoche la case pour tout valider toi-même.

## 6. Résultats réels mesurés (environnement de test, CPU 4 threads, sans GPU, 20/12/2026)

Ces chiffres viennent d'une session réelle de quelques minutes en mode Évolution permanente,
limite CPU 40 %. Ils sont modestes et ne prouvent aucune intelligence générale.

- **ACEE** : arithmétique (5 niveaux), suites (5 niveaux) et logique (4 niveaux) validées sur jeux
  scellés de 50 exercices, sans professeur. Important : ces compétences reposent sur des méthodes
  symboliques programmées (calcul exact, inférence, recherche de récurrence) ; la réussite
  mesure leur fiabilité, pas un apprentissage neuronal.
- **Observation** : « 17 fois 23 » avec une réponse d'assistant fausse (392) : ACEE a trouvé 391 et
  journalisé le désaccord. Un message avec mot de passe et courriel a été enregistré masqué.
- **DNGE, addition lue en octets** : 3 architectures entraînées (dense 88 %, convolution 75 %,
  récurrente 10 % en validation). La dense a été retenue (88 % sur le test scellé), puis
  élargie (91 %), élaguée de 35 614 à 22 660 paramètres (91 %), ré-élargie (93 %). Deux
  approfondissements ont été rejetés car le test scellé n'était pas meilleur.
- **DNGE, experts proposés** : inversion de 5 chiffres 100 % sur le test scellé ; parité de 12 bits
  48 % (le hasard vaut 50 %) : expert créé mais **non compétent**, ce que l'interface montre.
- **ANRE** : 111 architectures évaluées, aucune répétée. Les références à 300 pas d'entraînement
  atteignent 52,7 % ± 3,5 % sur le test scellé ; la meilleure candidate confirmée sur 3 graines
  atteint 91,0 % ± 2,4 %, au même nombre de pas (mais pas au même nombre de paramètres).
- **Octets contre tokenizer** (guides d'ATLAS, 400 pas) : octets 3,23 bits/octet, tokenizer 2,40
  bits/octet. Le tokenizer gagne sur ce petit essai, avec 4 fois plus de paramètres : ce n'est pas
  une comparaison à budget de paramètres égal.
- **Guardian** : limite CPU de 30 % tenue (mesures 23 à 47 %, moyenne proche de 30 %) ; processus
  dépassant 0,1 Gio arrêté ; pause pendant l'utilisation ; arrêt d'urgence effectif.
- **Indépendance stricte** : dans le chat, « 21 fois 3 » → 63 sans LLM, « écris un poème » →
  ACEE dit qu'il ne sait pas. Dans les moteurs, connexion au port Ollama et import d'`atlas.ollama`
  bloqués et comptés (test automatique).

## 7. Ce qui est opérationnel, expérimental, ou reste à faire

**Opérationnel et testé** (151 tests automatiques, dont 25 nouveaux) : bouton d'activation, 8
modes, file persistante reprise après redémarrage, observation filtrée et supprimable, ACL et
moteur de langage à motifs, mémoire cognitive (provenance, confiance, historique, contradictions,
oubli réversible), exercices et jeux scellés, autonomie par compétence, curiosité, calibration,
usine DNGE, croissance et élagage, sauvegarde et restauration des réseaux, neuroévolution ANRE,
confirmation multi-graines, Guardian (CPU, RAM, pause, urgence), garde d'indépendance stricte,
4 onglets et rapport quotidien.

**Expérimental** : compréhension du français limitée à des formes simples (affirmations, règles
« tous les… », questions oui/non, calculs, suites) ; professeurs Ollama (non testés ici avec un
vrai modèle) ; températures (Linux et GPU NVIDIA seulement, Windows non mesurable sans outil
constructeur) ; un « mot inventé » ADL est crédité à une architecture entière, sans étude
d'ablation qui isolerait la contribution de l'activation.

**Pas encore développé** : répartition d'un même réseau entre plusieurs appareils et NAS
(phases 11-12), moteur de langage neuronal génératif, recherche bibliographique automatique,
études d'ablation, comparaisons à budget de paramètres égal, Rust/CUDA, mesure de consommation
électrique hors GPU NVIDIA. Rien n'a été testé sur Windows réel.

## 8. Sauvegarde, restauration, migration

- Sauvegarde de la v0.7.0 avant ce développement : `_backups/atlas_v0.7.0_avant_v0.8_2026-12-20.zip`.
- Revenir à la v0.7 : choisis « Revenir au mode classique » (les moteurs s'arrêtent), ou réinstalle
  l'archive. Le dossier `evolutive` peut être supprimé sans toucher au reste.
- Restaurer un réseau : onglet DNGE, « Historique des générations », bouton Restaurer.
- Migration : aucune. La v0.8 ajoute le dossier `evolutive` et ne modifie aucune donnée existante.

## 9. Fichiers

`atlas/evolutive/` : `controller.py` (pilotage), `guardian.py`, `sensors.py`, `worker.py`
(ordonnanceur), `store.py` (base et file), `strict.py` (garde stricte), `privacy.py`, `acl.py`,
`language.py`, `cogmem.py`, `exercises.py`, `acee.py`, `teacher.py`, `adl.py`, `tasks_data.py`,
`dnge.py`, `anre.py`, `report.py`. Tests : `tests/test_evolutive.py`.
