# Résultats locaux — 3 décembre 2026

Run `20261203T151419Z` : **aucune erreur**. Docker Desktop 4.93.0, Docker Engine 29.8.1, Go 1.26.11, linux/arm64 sur Mac. Les builds préliminaires qui ont échoué sur des attributs de disque externe puis un go.sum incomplet sont conservés localement ; ils ne constituent pas des essais de performance et ne sont pas mélangés à ce run.

## Même serveur, différentes images

| Variante | Octets non compressés | Mo décimaux | UID | HTTP |
|---|---:|---:|---:|---|
| naive | 846,869,560 | 846.870 | 0 | réponse attendue |
| ignored | 846,799,553 | 846.800 | 0 | réponse attendue |
| ordered | 846,799,805 | 846.800 | 0 | réponse attendue |
| debian | 105,539,736 | 105.540 | 65532 | réponse attendue |
| alpine | 16,948,687 | 16.949 | 65532 | réponse attendue |
| scratch | 8,291,510 | 8.292 | 65532 | réponse attendue |

Le même binaire SHA-256 est présent dans les six variantes : `afd1b71b6b8d82003359c0a67b55b9a785b2d34116c4caa9b7ca6e04954c4118` ; 8,069,437 octets. Vérification par copie depuis chaque conteneur puis hash SHA-256. Une requête HTTP réelle par image vérifie la réponse fixe ; ce n’est pas un test de charge.

Rapport des tailles naïve/finale : **102.14 fois** ; réduction **99.02 %**. Calcul : 846869560/8291510 et 100 × (1 − 8291510/846869560). Arrondis de présentation seulement.

La baisse de poids vient principalement de la séparation build/runtime. Le choix de USER accompagne aussi les images finales : cette comparaison ne sert pas à attribuer un gain de taille aux permissions. Le nom `ordered` est une branche qui réorganise le cache ; elle ne prétend pas réduire le poids.

## Cache après modification du code

Même source modifiée et dépendances inchangées, trois essais par candidat après échauffement, ordre alterné. Même cache de compilation BuildKit pour les deux variantes.

| Variante | Médiane (s) | Min–max (s) | Téléchargement des modules |
|---|---:|---:|---|
| naive | 1.061 | 1.019–1.080 | relancé 3/3 |
| ordered | 0.793 | 0.754–0.804 | CACHED 3/3 |

Le gain de temps est de quelques dixièmes ici ; petit projet et petite dépendance uuid. La conclusion principale est la conservation de l’étape modules, pas un facteur de vitesse général. Aucun délai artificiel n’a été ajouté au build.

## Couches, exclusions et secrets

Le faux jeton copié puis supprimé n’est plus visible dans le conteneur, mais il est retrouvé dans une couche exportée. Le montage BuildKit a été utilisé avec ce même faux jeton : fichier accessible pendant le RUN, absent ensuite, contenu non retrouvé dans les fichiers des couches exportées. Cette preuve ne dispense pas de contrôler ce qu’une commande copie ou écrit dans ses logs.

Contrôle complémentaire [ignore-proof.json](evidence/ignore-proof.json) : `/app/.env` présent dans l’image naïve, absent des images `ignored` et `ordered`. Trois commandes, trois codes de sortie zéro. `dockerignore` retire 70 007 octets dans ce petit contexte synthétique ; ce gain n’est pas présenté comme celui d’un gros dépôt réel.

## Nettoyage APT, essai distinct

Même base Debian et même paquet `ca-certificates`. Nettoyage dans une instruction ultérieure : 126,139,522 octets. Update/install/nettoyage dans le même RUN : 106,478,672 octets. Écart : **19.661 Mo**. Une construction par variante ; aucune comparaison de temps APT. Cet essai ne fait pas partie des six images du serveur.

## Utilisateur

`/identity` confirme UID 0 et écriture autorisée dans `/` au départ, puis UID 65532 et écriture refusée dans les images finales. Le programme continue de répondre. Ce contrôle ne teste ni une évasion de conteneur ni une résistance générale aux attaques.

## Arrêt pendant une requête

Même serveur et base Debian, même USER, requête /slow d’une seconde dont le début est confirmé dans les logs. Délai de `docker stop` explicitement fixé à trois secondes. Seul le lancement change : wrapper `/bin/sh -c "/server & wait"` contre exec direct.

| Lancement | Médiane (s) | Min–max (s) | SIGTERM reçu par le serveur | Code de sortie |
|---|---:|---:|---|---:|
| exec | 1.218 | 1.197–1.221 | oui, 3/3 | 0 |
| shell | 3.160 | 3.153–3.169 | non, 3/3 | 137 |

La requête en cours termine dans **les deux variantes**. Le wrapper testé ne transmet pas SIGTERM et finit tué après le délai ; aucune requête perdue n’est observée ici. Le serveur exec gère le signal et termine proprement. Ce résultat ne décrit pas tous les shells ; les crochets ne remplacent pas le traitement des signaux par l’application.

## Sources des mesures et reproduction

[Données brutes](evidence/result.json), [commandes et temps](evidence/commands.jsonl), journaux numérotés dans evidence/. [Protocole](experiment/protocol.md), [runner](experiment/experiment.py). Les tailles viennent de `.Size` dans `docker image inspect` : logique non compressée, par image et architecture. Ce n’est ni le transfert compressé ni l’espace additionnel sur disque. Les logs des bases sont ceux de la machine locale, pas des sorties simulées.

Les tags des bases sont résolus par digest dans les résultats. Un rejeu ultérieur peut choisir une version de tag plus récente ; reprendre les digests conservés pour une comparaison historique. Distroless, scanners et bots de mises à jour sont documentés, pas mesurés dans ce run. Aucun coût fournisseur ni publication.
