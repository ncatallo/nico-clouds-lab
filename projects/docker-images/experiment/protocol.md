# Protocole fixé avant les essais — 3 décembre 2026

## Questions et résultat nul

Même serveur HTTP Go, même architecture linux/arm64, même binaire : séparer
construction et exécution doit réduire la taille logique non compressée de
l'image. Résultat nul : taille inchangée ou serveur non fonctionnel.
Exclure les fichiers locaux doit empêcher le faux jeton d'entrer dans les
couches. Le supprimer dans un RUN ultérieur ne doit pas l'effacer de la couche
COPY antérieure. Ne jamais utiliser de vrai secret.
Déplacer le téléchargement de modules avant la copie du code doit préserver
cette étape en cache après une modification du code. Les temps totaux restent
exploratoires : aucune accélération minimale exigée, aucune attente ajoutée.
USER doit changer l'UID effectif et empêcher une écriture dans /.
Un wrapper shell sans transmission des signaux peut retarder l'arrêt ; la
commande exec directe doit permettre à ce serveur, qui gère SIGTERM, de
terminer une requête en cours. Aucun résultat supposé avant exécution.

## Contrôles

- Application et dépendance uuid v1.6.0 identiques ; code conservé dans ../app.
- Digests des trois bases figés dans les Dockerfiles de travail au démarrage.
- Aucun montage du Docker socket dans un conteneur, aucun mode privilégié.
- Ports publiés sur 127.0.0.1 uniquement, port libre attribué par Docker.
- BuildKit cache de compilation partagé dans les DEUX variantes de cache ;
  pas de cache mount des modules. Ce choix réduit le bruit de compilation.
- Échauffement initial des deux Dockerfiles exclu des durées comparées.
- Modification d'un commentaire unique à chaque répétition, même entrée des
  deux côtés ; ordre naïf/ordonné alterné. Dépendances inchangées.
- Le wrapper shell lance /server en arrière-plan puis wait : il ne fait pas
  exec et ne transmet pas SIGTERM. Ce cas ne représente pas tous les shells.
- Timeout d'arrêt 3 s, requête /slow de 1 s, démarrage confirmé par log avant stop.

## Mesures

Taille en octets : docker image inspect .Size, linux/arm64 ; taille logique
non compressée, couches partagées comptées par image, pas espace supplémentaire
sur disque ni octets transférés au registre. SHA-256 du binaire copié avec
docker cp, et réponse HTTP exacte pour chaque variante.
Build : durée murale monotone totale de la commande et preuve CACHED du
téléchargement des modules. Publier médiane, min/max, effectif et échecs.
Arrêt : durée monotone de docker stop, code de sortie, logs SIGTERM et résultat
de la requête en cours. Contrôles de couche : archive docker save, manifest.json
et lecture des fichiers tar des couches (faux jeton uniquement).

## Répétitions, coût et arrêt

3 répétitions de cache et d'arrêt par candidat pour limiter le temps de préparation.
Une construction par variante de taille et chaque preuve déterministe ; ce
n'est pas un benchmark de débit HTTP. 300 s par commande de build, 20 s par
commande courante, arrêt global sur erreur bloquante conservée dans result.json.
Plafond 30 min, aucune API payante, aucune machine distante, aucun push.
Coût fournisseur : 0 ; calcul et téléchargements locaux. Aucun prune global.
Nettoyage automatique des seuls conteneurs créés par ce run ; images et preuves
gardées pour le tournage. Les RUN apt auxiliaires sont de vraies installations,
mais leur taille n'est pas assimilée au gain multi-stage.

## Rejouer depuis le dépôt code/

```bash
cd experiment
uv run python -m unittest discover -s tests
uv run python experiment.py --repeat 3
```

Docker Desktop doit être démarré ; les bases publiques sont téléchargées si
absentes. Résultats bruts immuables par dossier horodaté, résumé séparé calculé.
