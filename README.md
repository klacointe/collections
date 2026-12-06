# Collections

Listes de collections, publiées avec GitHub Pages sur https://klacointe.github.io/collections/.

## Donjon

- `donjon/albums.json` : la liste des albums, générée depuis [Wikipédia](https://fr.wikipedia.org/wiki/Liste_des_albums_de_Donjon). Ne pas la modifier à la main.
- `donjon/owned.json` : les albums possédés.
- `donjon/index.html` : la page, en lecture seule pour les visiteurs.

### Marquer un album comme acquis

Sur la page, cliquer sur « Modifier » en bas, puis coller un jeton GitHub à accès fin (fine-grained) limité au dépôt `collections`, avec la seule permission « Contents : Read and write ». Chaque case cochée devient un commit sur `main`. Le jeton reste dans le navigateur.

### Rafraîchir la liste des albums

Le workflow `Refresh Donjon album list` relit Wikipédia chaque lundi et ouvre une pull request en brouillon si la liste a changé. Pour le lancer tout de suite : onglet Actions, « Refresh Donjon album list », « Run workflow ».

En local :

```sh
python3 scripts/refresh.py
```

Le script refuse d'écrire si la page Wikipédia ne se lit plus comme prévu, si un album disparaît ou si un album possédé n'est plus dans la liste.
