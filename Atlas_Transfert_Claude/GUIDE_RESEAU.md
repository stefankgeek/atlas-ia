# Atlas Ultimate — réseau de machines privées

## Schéma

```
                              +-- PC 2 : modèle local (conception)
PC maître Atlas  -- HTTPS ----+-- PC 3 : modèle local (revue)
  synthèse locale             +-- PC 4 : modèle local (debug)
```

Chaque machine conserve son propre modèle et ses propres ressources. Des tâches indépendantes sont lancées en parallèle. Il n'y a pas de transfert de poids ou de mise en commun de VRAM.

## Étape 1 — préparer chaque PC auxiliaire

1. Installe Python et Ollama, décompresse le même ZIP, lance INSTALLER.bat.
2. Lance DEMARRER.bat sur ce PC, télécharge un modèle adapté à son matériel. Attends que le téléchargement soit achevé.
3. Ferme le programme Atlas (Ctrl+C dans sa console) avant de démarrer le nœud. Le même port Ollama privé 11435 est utilisé ; ne lance pas un second moteur Atlas simultanément.
4. Exécute NOEUD_ATLAS.bat et saisis l'adresse IPv4 privée de **ce PC auxiliaire**. Sur Windows, `ipconfig` aide à identifier la carte réseau. La valeur par défaut 127.0.0.1 ne permet qu'un test sur la même machine ; prends l'adresse de l'interface LAN ou du VPN pour une autre machine.
5. Le nœud affiche son nom, son identifiant, son secret aléatoire et l'empreinte SHA-256 du certificat TLS auto-signé. Conserve la fenêtre. Transmets ces valeurs au maître via un canal sûr (par exemple vérification en personne), surtout le secret et l'empreinte.
6. Si le pare-feu bloque la communication, configure seulement une règle d'entrée pour le port TCP 9443, depuis l'adresse privée du PC maître, sur l'interface réseau privée/VPN. Ne publie jamais 11434 ou 11435. Ne redirige pas le port depuis Internet sur ta box.

## Étape 2 — configurer le maître

1. Lance Atlas, ouvre « Réseau de calcul ».
2. Dans « Inscrire une machine de confiance », saisis son nom, l'adresse exacte (par exemple `https://192.168.1.50:9443`), le secret, l'identifiant et l'empreinte SHA-256 affichée sur le PC auxiliaire.
3. Clique Vérifier et inscrire. Le maître vérifie l'empreinte du certificat TLS avant de transmettre le secret, puis authentifie le nœud. S'il échoue, ne contourne pas cette vérification ; résous la cause ou compare l'empreinte en personne.
4. Répète pour tes PC. Le bouton Tester les connexions affiche l'état du moteur, les modèles, la RAM et les GPU détectés.
5. Coche « Experts réseau » dans le chat ou le Studio uniquement pour une demande que tu acceptes de partager avec ces ordinateurs. Le maître distribue la demande aux experts et synthétise. Dans Studio, une deuxième case permet de partager également le code et les journaux en cas d’échec. Les problèmes de disponibilité sont signalés et n'empêchent pas la génération locale si le moteur maître fonctionne.

## À distance

Utilise un VPN privé de confiance (WireGuard, Tailscale ou VPN d'entreprise) installé sur tes machines. Configure les règles d'accès du VPN pour que seul ton PC maître puisse joindre les auxiliaires. Référence les adresses IPv4 privées/VPN. Le nœud refuse une adresse d'écoute publique ou 0.0.0.0 ; n'ouvre pas le service sur Internet. Le TLS à empreinte épinglée et le secret complètent le VPN, mais ne remplacent pas un réseau privé. Cette application prototype n'est pas un service public multi-utilisateur ni une plate-forme de confiance zéro.

## Permissions et confidentialité

- Les nœuds ne reçoivent pas de commande shell, ni de demande de téléchargement, ni d'accès aux fichiers : seulement une demande d'inférence et un rôle prédéfini.
- Les avis des nœuds ne sont pas considérés comme des ordres par le maître. Un ordinateur malveillant peut toutefois générer de fausses informations et voir les demandes qu'on lui adresse. N'inscris que tes machines et celles dont tu maîtrises le système.
- L'identité et la clé TLS sont conservées dans le profil utilisateur du nœud. Le secret dans le registre maître est non chiffré sur disque. Ne partage pas ces dossiers. Pour exclure une machine, retire-la du maître. Pour révoquer un secret compromis, arrête le nœud, mets de côté en lieu privé son dossier d'identité puis recrée une identité et réinscris uniquement la nouvelle empreinte.
- Les serveurs Ollama des nœuds restent liés à 127.0.0.1. Le client HTTPS épingle le certificat (pas de certificat public nécessaire). Les connexions sont chiffrées mais le contenu est naturellement visible sur le nœud destinataire.

## Diagnostics

- « Port 11435 occupé » : ferme l'Atlas de ce même PC ; il ne doit tourner qu'en mode maître ou auxiliaire.
- « Authentification » : recopie exactement l'identifiant et le secret, vérifie l'adresse et l'empreinte.
- « Certificat différent » : l'identité a changé ou il existe une interception. Ne désactive jamais le contrôle.
- « Nœud joignable, moteur arrêté » : installe Ollama à jour et au moins un modèle local sur ce PC. Consulte le journal ollama.log dans son dossier utilisateur.
- « Nœud occupé » : une seule génération par nœud est acceptée ; attends la fin de la précédente.
- La vitesse dépend du modèle local de chaque nœud, de la latence et de la tâche : ajouter des PC augmente surtout le parallélisme, pas nécessairement la vitesse d'une réponse unique.
