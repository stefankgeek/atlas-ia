# Langages, bibliothèques et documentation hors ligne (lot 3, v0.7 en cours)

## 18 langages testables dans le Studio

Chaque langage tourne dans une image Docker officielle, téléchargée seulement si tu la choisis
(`PREPARER_TESTS.bat`, qui liste automatiquement tous les langages).

| Langage | Image Docker | Fichiers |
|---|---|---|
| Python 3.12 | python:3.12-slim | solution.py, test_solution.py |
| JavaScript (Node 22) | node:22-bookworm-slim | solution.js, test_solution.js |
| TypeScript (Node 22) | node:22-bookworm-slim | solution.ts, test_solution.ts |
| C (C17), C++ (C++20) | gcc:14 | solution.c / .cpp, test_solution.c / .cpp |
| Rust | rust:1.85-slim-bookworm | solution.rs, test_solution.rs |
| Go | golang:1.24-bookworm | solution.go, solution_test.go |
| Java 21 | eclipse-temurin:21-jdk | Solution.java, TestSolution.java |
| Ruby 3.3 | ruby:3.3-slim | solution.rb, test_solution.rb |
| PHP 8.3 | php:8.3-cli | solution.php, test_solution.php |
| Dart | dart:stable | solution.dart, test_solution.dart |
| Swift 6 | swift:6.0 | solution.swift, main.swift |
| Bash 5 | bash:5.2 | solution.sh, test_solution.sh |
| Perl 5.40 | perl:5.40-slim | solution.pl, test_solution.pl |
| Julia 1.11 | julia:1.11 | solution.jl, test_solution.jl |
| Elixir 1.17 | elixir:1.17 | solution.ex, test_solution.exs |
| R 4.4 | r-base:4.4.2 | solution.R, test_solution.R |
| Haskell (GHC 9.10) | haskell:9.10 | Solution.hs, test_solution.hs |

Les 9 nouveaux langages (TypeScript à Haskell) ont été testés dans de vrais conteneurs le
20/12/2026, avec un test qui réussit et un test qui échoue. C# (.NET 8) a été essayé mais
échoue dans un conteneur sans droits root : il est reporté.

## Bibliothèques à la demande (Python et JavaScript)

Dans le Studio, coche **Autoriser les bibliothèques externes**. Le modèle peut alors déclarer
ses bibliothèques dans `requirements.txt` ou `package.json`.

1. **Vérification** : seuls des noms du registre officiel sont acceptés (pas d'URL, de git ni de
   fichier local). Environ 100 bibliothèques populaires par langage sont autorisées d'office
   (numpy, pandas, requests, flask, lodash, express, react…). Les autres doivent être approuvées
   dans « Bibliothèques approuvées », ou d'un clic quand le Studio les signale.
2. **Installation** : un conteneur séparé, sans privilège, installe les paquets depuis PyPI ou
   npm. pip n'accepte que des paquets binaires (aucun `setup.py` exécuté) et npm ne lance aucun script.
3. **Tests** : comme avant, sans réseau. Les bibliothèques sont montées en lecture seule.
4. **Cache** : un paquet téléchargé une fois est réutilisé par tous les projets
   (`cache/bibliotheques` dans le dossier de données).

Réseau d'entreprise : les variables `HTTPS_PROXY` / `HTTP_PROXY` sont transmises, et
`ATLAS_DEPS_CA` peut pointer vers un certificat d'autorité supplémentaire.

## Agent et skills dans le Studio

Le Studio ajoute à son cahier des charges l'agent et les skills choisis automatiquement
(par exemple `python-pro` pour un projet Python), et les affiche dans le rapport du projet.

## Documentation hors ligne

Dans **Apprentissage web**, le « Pack documentation officielle des langages » remplit les thèmes
et domaines officiels (docs.python.org, developer.mozilla.org, doc.rust-lang.org…) pour 8 langages
au maximum. Les pages collectées restent dans la mémoire locale et servent sans Internet.
