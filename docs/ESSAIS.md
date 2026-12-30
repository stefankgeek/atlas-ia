# Ce qui a été essayé pour de vrai

L'état réel de chaque partie d'Atlas, limites comprises.

Retour au [README](../README.md).

| Partie | État |
|---|---|
| Tests automatiques | Lancés sous Linux et Windows par GitHub à chaque modification |
| Interface | Vue dans Chromium, en taille PC et mobile |
| Bac à sable Docker | Essayé avec de vrais conteneurs sous Linux, pas avec Docker Desktop sous Windows |
| Jauges CPU, GPU, RAM et VRAM | Comparées aux compteurs de Windows sur un vrai PC avec une carte AMD |
| Labo sécurité | Testé sur des ports et des sites simulés ; aucun vrai réseau ni vrai site |
| Choix de l'IA et travail à plusieurs | Essayés avec deux vraies petites IA sous Linux ; le gain de qualité n'est pas mesuré |
| Rangement des IA | Déplacement de deux vraies IA vers un autre disque sous Linux ; pas sous Windows ni vers un vrai NAS |
| Windows fluide | Attente et reprise testées avec un moteur imité ; effet sur le menu Démarrer pendant une vraie lecture non mesuré |
| Protection du PC | Coupure testée avec des mesures simulées ; température d'une vraie carte AMD sous Windows non vérifiée |
| Laboratoire neuronal | Mélange, allégement et retrait de couches exécutés sur de vraies IA de 0,6 milliard de paramètres sous Linux, sur processeur ; pas sur une grande IA ni sous Windows |
| Atelier PCB | KiCad installé par Atlas sur un Windows neuf, puis 8 circuits modèles fabriqués et simulés sans erreur sous Windows, et 12 sous Linux ; aucune carte n'a été commandée ni montée |
| Savoir technique | Trois vraies bibliothèques (iFixit FR, Electronics Stack Exchange, LibreTexts) téléchargées, contrôlées et lues sous Linux ; une petite téléchargée, mise en pause, reprise, lue et supprimée sur un Windows de GitHub. Fiches écrites d'après des sources ouvertes une par une ; aucune panne réparée pour de vrai |
| Travaux confiés et tâches | Vrais fichiers, annulation et reprise après coupure, avec une IA simulée. Avec de vraies IA locales, un petit projet de 3 erreurs : 1 ou 2 corrigées, jamais les 3 |
| Le programme d'Atlas | Copie, tests, installation et retour en arrière essayés sous Linux avec une IA simulée ; pas sous Windows |
| Navigateur et logiciels du PC | Vrai Chromium sous Linux, vrais Edge et Bloc-notes sur un Windows de GitHub ; pas sur un PC personnel |
| Google | Service simulé ; aucun vrai compte |
| Téléphone | Page essayée avec un téléphone et un Tailscale simulés ; aucun vrai téléphone |
| Réflexes | Vrais petits réseaux entraînés sur des exemples fabriqués ; gain réel inconnu avant ton usage |
| Créations d'Atlas | Chaque genre de brique éteint, supprimé, repris et effacé par des tests automatiques sous Linux ; pas sur un PC personnel, ni avec une vraie version entraînée retirée d'Ollama |
| Second moteur (llama.cpp) | Qwen4 35B installée et essayée pour de vrai sous Linux, sur processeur ; pas sur un PC Windows avec carte AMD |
| Catalogue et mises à jour des IA | Essayés avec les vrais serveurs d'Ollama et de Hugging Face sous Linux ; pas sur un PC Windows avec carte AMD |
| Installation d'une IA | Coupure, reprise, annulation et essai exécutés avec un vrai moteur sous Linux ; pas sur un PC Windows avec carte AMD |
| Installation et désinstallation | Sur un vrai Windows neuf de GitHub : Python 3.12, Ollama, une IA qui répond, l'IA de vision, la dictée, 7-Zip, Tailscale et KiCad ; Python, Ollama et ses modèles, la dictée, 7-Zip et Tailscale y sont aussi retirés pour de vrai. Docker et WSL 2 seulement simulés, redémarrage compris |
| IA en ligne | Hébergeurs simulés ; aucune vraie réponse vérifiée |
| Niveaux « Non censuré » et « Extrême » | Testés avec un modèle simulé ; vrais modèles non essayés |
| Apprendre un site | Mini-forum d'électronique fabriqué, lu par de vraies petites IA sous Linux, schéma compris ; pas de grand forum lu en entier. Une petite IA fait des erreurs dans ses fiches |
| Apprentissage web approfondi | Même mini-forum, puis un cycle de deux pages sur un vrai site : liens du thème suivis, page hors sujet écartée, fiches écrites ; pas encore de longue veille |
| Tableau de notes | Essayé avec de vraies petites IA locales sous Linux ; pas encore sur le PC Windows, ni avec une vraie IA en ligne |
| Direction, Explorateur, Professeur, Examen | Testés avec des modèles simulés ; qualité réelle inconnue |
| Entraînement LoRA | Morceau par morceau : une vraie IA de 14 milliards de paramètres entraînée puis remise dans Ollama sous Linux, sur processeur, 12 questions d'examen réussies sur 12 sans perdre les 12 connaissances contrôlées. Sur un nom qu'elle ne connaît pas, elle peut encore répondre avec une de ses leçons. Pas encore sur une carte graphique, ni sur un PC Windows, ni avec une vraie machine NVIDIA reliée |
| Petite IA dans la page d'un téléphone | Vraie IA de 1,3 Go reçue, chargée et utilisée dans Chromium, sur un ordinateur. Pas encore mesurée sur un vrai téléphone |
| Mini-datacenter | IA réellement répartie, appareil coupé en pleine réponse et petits réseaux entraînés à deux sous Windows, macOS, Linux et Linux ARM, sur des machines de GitHub où le PC et l'appareil étaient le même ordinateur. Invitation d'un clic, entraînement et apprentissage partagés, pause et reconnexion essayés entre deux machines virtuelles séparées, sans Tailscale ; reprise après la coupure brutale d'un appareil, puis du PC principal, essayée entre trois ; le passage par Tailscale est essayé avec un faux Tailscale. Pas encore entre deux vrais PC, ni sur un vrai téléphone, un Raspberry Pi, un NAS ou une carte AMD |
| Modèle réparti, rig, NAS, Android | Prototypes, non validés sur de vraies machines |

Le détail, version par version, est dans [VALIDATION.txt](../Atlas_Transfert_Claude/VALIDATION.txt).
