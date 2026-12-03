# Docker : le même serveur, de 847 Mo à 8,3 Mo

[← Tous les projets Nico Clouds](../../README.md)

Publication YouTube : à venir. Les liens des déclinaisons seront ajoutés ici après publication.

Code et essais locaux de la vidéo Nico Clouds. On garde le même petit serveur Go
et on change son emballage : contexte, cache, image finale, secrets, utilisateur
et commande de démarrage. Mesures du 3 décembre 2026 ; Docker Desktop sur Mac,
linux/arm64. Les résultats détaillés sont dans [RESULTATS.md](RESULTATS.md).

## Essayer le serveur

Prérequis : Docker Desktop démarré, ou Docker Engine avec BuildKit. Internet
pour récupérer l'image Go et le module public uuid. Aucun compte de service
ni vraie clé ne sont nécessaires. Le serveur est un exemple pédagogique :
`/identity` teste notamment une écriture dans `/`, ce n'est pas une API de production.

Depuis ce dossier (`projects/docker-images/`) :

```bash
docker build -f Dockerfile -t nico-image:final app
docker run --rm --name nico-image-demo -p 127.0.0.1:8080:8080 nico-image:final
```

Dans un autre terminal :

```bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/identity
docker stop nico-image-demo
```

Réponse `/` : `Nico Clouds : meme serveur, autre image.`
L'identité finale est `uid: 65532`, `pid: 1`, `root_write_allowed: false`.
La copie des certificats prépare les requêtes HTTPS sortantes ; l'exemple ne
fait pas de requête HTTPS vers un service tiers.

Pour retrouver la base exacte du run conservé :

```bash
docker build --build-arg GO_BASE=golang@sha256:ea47ee45f1284d60f9cc09cb2c3bb4f508c256b640bd8bb30342ff13d1adcb52 -f Dockerfile -t nico-image:measured app
```

Le tag par défaut reste lisible pour la démonstration. Un digest fixe la base,
pas à lui seul tous les téléchargements possibles d'un projet arbitraire.

## Lire les variantes

- [Dockerfile.naive](Dockerfile.naive) : copie du code avant les modules ; image Go conservée à l'exécution.
- [Dockerfile.ordered](Dockerfile.ordered) : modules puis code ; le même environnement Go reste dans l'image.
- [Dockerfile](Dockerfile) : construction puis scratch, copie du binaire et des certificats, USER non privilégié et CMD exec.
- [app/.dockerignore](app/.dockerignore) : exclusions du contexte `app/`.
- [app/main.go](app/main.go) : réponse fixe, identité et arrêt SIGTERM avec une requête lente d'une seconde.

Le laboratoire ajoute un fichier d'environnement et des logs **synthétiques**
dans ses contextes temporaires. Il peut ainsi comparer avec et sans exclusions.
Le dossier `app/` publié ne contient aucun fichier d'environnement.
Les variantes de base finale, les deux installations APT et le wrapper shell
sont générés par le laboratoire ; leur recette est dans `experiment.py`.

## Rejouer les expériences

Prérequis supplémentaire : [uv](https://docs.astral.sh/uv/).

```bash
cd experiment
uv run python -m unittest discover -s tests
uv run python experiment.py --repeat 3
```

Python utilise uniquement sa bibliothèque standard. Le protocole est dans
[experiment/protocol.md](experiment/protocol.md). Les bases sont résolues par
digest avant les essais. L'expérience démarre ses conteneurs sur un port libre
lié à `127.0.0.1`, puis les retire. Elle laisse les images `nico-imglab:*` et les
caches pour pouvoir filmer les résultats ; elle ne lance aucun prune global.

Les contextes temporaires sont créés dans le répertoire temporaire système,
pour éviter les erreurs d'attributs AppleDouble de certains disques Mac externes.
Les sorties brutes sont écrites dans un nouveau dossier `experiment/results/` ;
les résultats du tournage retenu et ses logs sont conservés dans [evidence/](evidence/).

Le coût est du calcul local et des téléchargements publics. Aucun service
payant, aucun déploiement, aucun push de registre.

## Ce que les résultats prouvent

Les tailles sont logiques, non compressées, par image et par architecture.
Elles ne mesurent ni un transfert réseau ni l'espace disque supplémentaire :
plusieurs images partagent des couches. Ce test n'évalue pas le débit du serveur.

Le cache et l'arrêt sont répétés trois fois par candidat ; les tailles et les
preuves déterministes sont vérifiées une fois par variante. Le gain de cache
est petit sur cette petite dépendance. Pour l'arrêt, le délai est explicitement
fixé à trois secondes, et le wrapper shell testé ne transmet pas les signaux.
La forme exec accompagne un serveur qui implémente réellement l'arrêt propre.

Alpine, slim et scratch sont comparés avec le même binaire statique ; les résultats
ne s'appliquent pas tels quels à une application qui demande des bibliothèques
natives. Distroless et les bots de mise à jour sont expliqués dans la vidéo,
mais ne sont pas inclus dans le comparatif mesuré.

## Références

- [Bonnes pratiques Docker](https://docs.docker.com/build/building/best-practices/)
- [Cache de build](https://docs.docker.com/build/cache/optimize/)
- [Multi-stage](https://docs.docker.com/build/building/multi-stage/)
- [Secrets de build](https://docs.docker.com/build/building/secrets/)
- [USER et CMD](https://docs.docker.com/reference/dockerfile/)
- [Arrêt du conteneur](https://docs.docker.com/reference/cli/docker/container/stop/)

Inspiration du sujet : [Velum Theory — Docker Image BEST Practices](https://www.youtube.com/watch?v=4EeDdXNdP-A).
Le code, les essais locaux et le texte français de la vidéo ont été préparés
séparément ; les mesures de cette référence ne sont pas les nôtres.
