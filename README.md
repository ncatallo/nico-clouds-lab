# Nico Clouds Lab

Le code, les expériences et les ressources des vidéos Nico Clouds : YouTube,
Shorts et déclinaisons sur les autres réseaux.

## Les projets

| Projet | Sujet | Contenu | Vidéo |
|---|---|---|---|
| [Images Docker](projects/docker-images/) | Alléger une image sans changer le programme | Serveur Go, Dockerfiles, essais locaux et résultats | À venir |

## Organisation

```text
projects/
  docker-images/
    README.md          # explication, démarrage et liens des publications
    app/               # programme de démonstration
    Dockerfile*        # versions comparées
    experiment/        # protocole, mesures et tests reproductibles
    evidence/          # résultats et journaux retenus pour la vidéo
    RESULTATS.md       # lecture des mesures et de leurs limites
```

Un dossier par démonstration ou sujet autonome. Un même projet peut accompagner
une vidéo longue et plusieurs formats courts : ils utilisent le même code et
leurs liens se retrouvent dans le README du projet. Les dossiers ne sont donc
pas dupliqués par plateforme.

Chaque projet garde ses propres outils et dépendances. Les projets Python
utilisent uv ; ce dépôt n'impose pas d'installation globale pour lire un exemple.
Pour commencer, ouvre le README du projet qui t'intéresse.

Les expériences distinguent leurs mesures locales des faits documentés et
précisent versions, protocole et limites. Les résultats d'une machine ne sont
pas un classement universel des outils.

## Ajouter une vidéo ou une déclinaison

1. Créer `projects/<slug-court>/` si la démonstration est nouvelle ; réutiliser
   le projet existant lorsqu'une publication explique le même code.
2. Fournir un README avec l'objectif, les prérequis, les commandes de démarrage
   et les liens des vidéos ou publications disponibles.
3. Ajouter le code et, quand la vidéo annonce des mesures, le protocole et les
   résultats nécessaires pour les reproduire.
4. Ajouter une ligne dans le catalogue ci-dessus. Mettre à jour le README du
   projet pour les déclinaisons YouTube, TikTok, Instagram ou Facebook.

Le dépôt conserve les ressources publiques utiles au spectateur. Les rushs,
exports vidéo et documents de production restent dans le pipeline de création.
