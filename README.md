# Collections

Listes de collections, publiées avec GitHub Pages sur https://klacointe.github.io/collections/.

## Donjon

- `donjon/albums.json` : la liste des albums, générée depuis [Wikipédia](https://fr.wikipedia.org/wiki/Liste_des_albums_de_Donjon), avec pour chaque album le champ `acquis`.
- `donjon/index.html` : la page, en lecture seule.

### Marquer un album comme acquis

Dans `donjon/albums.json`, passer le champ `"acquis"` de l'album à `true`, puis commiter sur `main`. On peut le faire directement sur github.com (icône crayon). La page est à jour une à deux minutes après le commit.

Ne modifier que `acquis` : les autres champs sont réécrits à chaque mise à jour depuis Wikipédia.

### Rafraîchir la liste des albums

Le workflow `Refresh Donjon album list` relit Wikipédia chaque lundi et ouvre une pull request en brouillon si la liste a changé. Les nouveaux albums arrivent avec `"acquis": false` ; les valeurs existantes ne sont jamais modifiées. Pour le lancer tout de suite : onglet Actions, « Refresh Donjon album list », « Run workflow ».

En local :

```sh
python3 scripts/refresh.py
```

Le script refuse d'écrire si la page Wikipédia ne se lit plus comme prévu, si un album disparaît ou si un album acquis n'est plus dans la liste.
