# Essais locaux

Depuis ce dossier :

```bash
uv run python -m unittest discover -s tests
uv run python experiment.py --repeat 3
```

Lire [protocol.md](protocol.md) pour les variables contrôlées et les limites.
Les résultats retenus sont dans [../RESULTATS.md](../RESULTATS.md) et
[../evidence/](../evidence/). Chaque nouvelle exécution conserve ses sorties
dans un nouveau dossier results/ ; les échecs ne sont pas supprimés.
Le code utilise uniquement la bibliothèque standard de Python.
