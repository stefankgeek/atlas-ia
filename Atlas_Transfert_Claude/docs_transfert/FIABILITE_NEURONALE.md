# Fiabilité neuronale et mini-datacenter (branche de travail, non publiée)

Base : v0.63.1-exp, commit aae5e77. Aucune fonction existante, donnée utilisateur ou
version de modèle supprimée ; aucun changement de format de données ni de numéro de version.

## Corrections

- DNGE : fichier de poids préparé à part ; attribution des versions SQLite sous
  transaction, sans écrasement si deux moteurs sauvegardent en même temps.
- DNGE : activation atomique ; un candidat automatique conserve son fichier mais
  ne remplace pas un réseau actif différent de celui qui a servi de référence.
  Un réseau ou un exercice éteint reste éteint. La restauration manuelle reste disponible.
- ANRE : une expérience interrompue n'est plus marquée comme confirmée ; il faut
  au moins deux graines et le carnet de recherche ne repart pas à zéro avant la confirmation.
- Réglage matériel : un réglage périmé, invalide ou incompatible avec les limites
  revient au CPU ; un essai interrompu restaure les limites de threads.
- Mini-datacenter : vérification du bail à la réception des battements et résultats ;
  aucune performance enregistrée pour une tâche expirée, interrompue ou rejetée.
  Les poids neuronaux distants doivent être représentables en float32 et finis.
  Si tous les exercices sont désactivés, le mode continu attend.
- PyTorch : reconnaissance du Python Windows installé directement à la racine du dossier,
  en plus des environnements virtuels existants. Un test reproduit ce cas.
- CI : job additionnel PyTorch CPU Linux/Windows, bloquant la fabrication de l'installeur.
  Il ne prouve pas la compatibilité des GPU physiques, des téléphones ou du NAS.

## Validation avant fusion

Depuis Atlas_Transfert_Claude, dans un environnement isolé :

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m pip install torch==2.16.0+cpu --index-url https://download.pytorch.org/whl/cpu
python -m unittest discover -s tests -p test_evolutive.py -v
python -m unittest discover -s tests -p test_croissance.py -v
python -m unittest discover -s tests -p test_fiabilite_neuronale.py -v
python -m unittest discover -s tests -p test_parc.py -v
python -m pip install -r requirements-pipeline.txt
python -m unittest discover -s tests -p test_pipeline_neural.py -v
python -m unittest discover -s tests -p test_morceaux.py -v
```

Ne pas publier tant que la CI et les validations de la plateforme cible ne sont
pas terminées. Aucun gain de vitesse ou de capacité de raisonnement n'est revendiqué
sans mesure comparative. Le partage de modèles, l'apprentissage autonome et DNGE/ANRE
restent expérimentaux.
