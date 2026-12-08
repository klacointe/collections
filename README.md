# Collections

Collection lists, published with GitHub Pages at https://klacointe.github.io/collections/.

## Donjon

- `donjon/albums.json`: the album list, generated from [French Wikipedia](https://fr.wikipedia.org/wiki/Liste_des_albums_de_Donjon), with an `acquis` field on each album.
- `donjon/index.html`: the page, read-only.

### Mark an album as owned

In `donjon/albums.json`, set the album's `"acquis"` field to `true`, then commit to `main`. This can be done directly on github.com (pencil icon). The page is up to date one to two minutes after the commit.

Only edit `acquis` and `to_check`: the other fields are rewritten on every refresh from Wikipedia.

### Mark an album as maybe owned

When you are not sure whether you already bought an album, keep `"acquis": false` and add `"to_check": true`. The page still counts it as missing, shows "déjà acheté ?" next to its title, and hides the Amazon link. Once checked, set `acquis` to `true` if you have it, and remove `to_check`.

### Refresh the album list

The `Refresh Donjon album list` workflow reads Wikipedia every Monday and opens a draft pull request when the list has changed. New albums are added with `"acquis": false`; existing values are never changed. To run it now: Actions tab, "Refresh Donjon album list", "Run workflow".

Locally:

```sh
python3 scripts/refresh.py
```

The script refuses to write when the Wikipedia page no longer parses as expected, when an album disappears, or when an owned album is no longer in the list.
