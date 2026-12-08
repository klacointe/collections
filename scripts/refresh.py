#!/usr/bin/env python3
"""Rebuild donjon/albums.json from the French Wikipedia list of Donjon albums.

Usage:
    python3 scripts/refresh.py                 # fetch Wikipedia, rewrite donjon/albums.json
    python3 scripts/refresh.py --input FILE    # parse a saved wikitext file instead
    python3 scripts/refresh.py --summary FILE  # also write a Markdown summary of the changes

Each album keeps its "acquis" value (true when owned) across refreshes; new
albums start at false. A "to_check": true flag (not owned, but maybe already
bought) is kept too.

The script refuses to write (exit code 1) when the page no longer parses as
expected: a row it cannot read, an album that disappears, or an owned album
missing from the new list.
"""
import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALBUMS = ROOT / "donjon" / "albums.json"
SOURCE = "https://fr.wikipedia.org/wiki/Liste_des_albums_de_Donjon"
RAW_URL = "https://fr.wikipedia.org/w/index.php?title=Liste_des_albums_de_Donjon&action=raw"

CODES = {"DPM": "dpm", "DZ": "dz", "DC": "dc", "DP": "dp", "DM": "dm", "DB": "db"}
ANTIPODES_COLOURS = {"d0ecf3": "dam", "bddae2": "dap"}
MONTHS = {"janvier": 1, "février": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
          "août": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12}
MINUS = "−"


class ParseError(Exception):
    pass


def fetch():
    req = urllib.request.Request(RAW_URL, headers={"User-Agent": "collections-refresh/1.0 (GitHub Actions)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def table_after(text, marker):
    start = text.find(marker)
    if start < 0:
        raise ParseError(f"table not found: {marker!r}")
    start = text.find("{|", start)
    end = text.find("\n|}", start)
    if start < 0 or end < 0:
        raise ParseError(f"table not closed after {marker!r}")
    return text[start:end]


def rows(table):
    for chunk in table.split("\n|-")[1:]:
        cells = []
        for line in chunk.split("\n"):
            if line.startswith("!"):
                cells = None
                break
            if line.startswith("|"):
                cells.append(line[1:])
            elif cells and line.strip():
                cells[-1] += "\n" + line
        if cells:
            yield cells


def strip_attrs(cell):
    m = re.match(r'\s*style="([^"]*)"\s*\|(?!\|)', cell)
    if m:
        return cell[m.end():], m.group(1)
    return cell, ""


def formatnum(m):
    n = int(m.group(1).replace("−", "-"))
    digits = f"{abs(n):,}".replace(",", " ")
    return (MINUS if n < 0 else "") + digits


def clean(s):
    s = re.sub(r"<ref[^>]*/>", "", s)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\{\{tri\|[^|}]*\}\}", "", s)
    s = re.sub(r"\{\{formatnum:\s*([+\-−]?\d+)\s*\}\}", formatnum, s)
    s = re.sub(r"\{\{abbr\|([^|}]*)\|[^}]*\}\}", r"\1", s)
    s = re.sub(r"\{\{n/a\}\}", "", s)
    for _ in range(3):
        s = re.sub(r"\{\{nobr\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", r"\1", s)
    s = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]*)\]\]", r"\1", s)
    s = s.replace("'''", "").replace("''", "")
    s = s.replace("&nbsp;", " ").replace(" ", " ")
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", s).strip()


def to_number(text):
    m = re.search(r"[+\-−]?\d[\d ]*(?:,\d+)?", text or "")
    if not m:
        return None
    return float(m.group(0).replace(MINUS, "-").replace(" ", "").replace(",", "."))


def parse_level(raw):
    raw = re.sub(r"<ref[^>]*/>", "", raw)
    raw = re.sub(r"<ref[^>]*>.*?</ref>", "", raw, flags=re.S)
    key = None
    m = re.search(r"\{\{tri\|([^|}]*)\|([^}]*)\}\}", raw)
    if m:
        key = to_number(m.group(1))
        raw = m.group(2)
    display = clean(raw)
    if display in ("", "?"):
        return None, None
    if key is None:
        key = to_number(display)
    return display, key


def parse_date(raw):
    announced = "paraître" in raw or "paraitre" in raw
    m = re.search(r"\{\{date-\|([^|}]*)", raw)
    text = m.group(1) if m else clean(raw)
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{4})\s*", text)
    if m:
        return f"{m.group(2)}-{int(m.group(1)):02d}", announced
    m = re.fullmatch(r"\s*\d{1,2}/(\d{1,2})/(\d{4})\s*", text)
    if m:
        return f"{m.group(2)}-{int(m.group(1)):02d}", announced
    m = re.search(r"(?:(\d{1,2}(?:er)?)\s+)?([a-zéû]+)\s+(\d{4})", text.lower())
    if m and m.group(2) in MONTHS:
        return f"{m.group(3)}-{MONTHS[m.group(2)]:02d}", announced
    m = re.search(r"\d{4}", text)
    if m:
        return m.group(0), announced
    raise ParseError(f"unreadable date: {raw!r}")


def slug(text):
    import unicodedata
    s = unicodedata.normalize("NFD", text.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def parse_tome(raw, style):
    text = clean(raw)
    m = re.fullmatch(r"(DPM|DZ|DC|DP|DM|DB|DA)\s*(.*)", text)
    if not m:
        raise ParseError(f"unreadable tome: {text!r}")
    code, num = m.group(1), m.group(2).strip()
    num = num.replace("-", MINUS)
    if code == "DA":
        if num.startswith(MINUS):
            series = "dam"
        elif num.startswith("+"):
            series = "dap"
        else:
            colour = re.search(r"#([0-9a-fA-F]{6})", style)
            series = ANTIPODES_COLOURS.get(colour.group(1).lower() if colour else "")
            if not series:
                raise ParseError(f"cannot tell Antipodes − from + for {text!r}")
    else:
        series = CODES[code]
    return series, num


def make_id(series, num, title):
    if not num:
        return f"{series}-{slug(title)}"
    compact = num.replace(" ", "").replace(MINUS, "-").replace("+", "")
    return series + compact


def parse(text):
    albums = []
    for cells in rows(table_after(text, '{|class="wikitable sortable"')):
        if len(cells) < 6:
            raise ParseError(f"main table row with {len(cells)} cells: {cells!r}")
        level_raw, _ = strip_attrs(cells[0])
        tome_raw, tome_style = strip_attrs(cells[1])
        series, num = parse_tome(tome_raw, tome_style)
        title = clean(strip_attrs(cells[2])[0]).replace("'", "’")
        artist = clean(strip_attrs(cells[3])[0])
        date, announced = parse_date(strip_attrs(cells[5])[0])
        level, level_key = parse_level(level_raw)
        if series == "dap" and level and not level.startswith(("+", MINUS)):
            level = "+" + level
        albums.append(dict(id=make_id(series, num, title), series=series, num=num, title=title,
                           artist=artist, date=date, level=level, levelKey=level_key,
                           announced=announced))
    for cells in rows(table_after(text, "== Donjon Bonus ==")):
        if len(cells) < 5:
            raise ParseError(f"bonus table row with {len(cells)} cells: {cells!r}")
        tome_raw, tome_style = strip_attrs(cells[0])
        series, num = parse_tome(tome_raw, tome_style)
        title = clean(strip_attrs(cells[1])[0]).replace("'", "’")
        note = clean(strip_attrs(cells[2])[0]).replace("'", "’")
        artist = clean(strip_attrs(cells[3])[0])
        date, announced = parse_date(strip_attrs(cells[4])[0])
        albums.append(dict(id=make_id(series, num, title), series=series, num=num, title=title,
                           artist=artist, date=date, level=None, levelKey=None,
                           announced=announced, note=note))
    for a in albums:
        if not a["title"]:
            raise ParseError(f"album without title: {a!r}")
    ids = [a["id"] for a in albums]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ParseError(f"duplicate ids: {sorted(dupes)}")
    return albums


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def describe(a):
    return f"{a['series'].upper()} {a['num']} « {a['title']} »".replace("  ", " ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", help="saved wikitext instead of fetching Wikipedia")
    ap.add_argument("--summary", help="write a Markdown summary of the changes to this file")
    ap.add_argument("--allow-removal", action="store_true", help="accept albums that left the list")
    args = ap.parse_args()

    text = Path(args.input).read_text(encoding="utf-8") if args.input else fetch()
    try:
        albums = parse(text)
    except ParseError as e:
        print(f"Wikipedia page did not parse: {e}", file=sys.stderr)
        return 1

    old = load(ALBUMS, {"albums": []})
    old_by_id = {a["id"]: a for a in old["albums"]}
    new_by_id = {a["id"]: a for a in albums}
    owned = {i for i, a in old_by_id.items() if a.get("acquis")}
    for a in albums:
        a["acquis"] = bool(old_by_id.get(a["id"], {}).get("acquis", False))
        if old_by_id.get(a["id"], {}).get("to_check"):
            a["to_check"] = True

    missing_owned = sorted(owned - new_by_id.keys())
    if missing_owned:
        print(f"Owned albums missing from the new list: {missing_owned}", file=sys.stderr)
        return 1
    removed = [old_by_id[i] for i in old_by_id if i not in new_by_id]
    if removed and not args.allow_removal:
        print("Albums would disappear: " + ", ".join(describe(a) for a in removed), file=sys.stderr)
        return 1

    added = [a for a in albums if a["id"] not in old_by_id]
    changed = []
    for a in albums:
        b = old_by_id.get(a["id"])
        fields = [k for k in a if k not in ("acquis", "to_check") and b and a.get(k) != b.get(k)]
        if fields:
            changed.append((a, fields))

    published = sum(not a["announced"] for a in albums)
    print(f"{len(albums)} albums ({published} published, {len(albums) - published} announced); "
          f"{len(added)} added, {len(changed)} changed, {len(removed)} removed")

    out = {"source": SOURCE, "albums": albums}
    ALBUMS.parent.mkdir(parents=True, exist_ok=True)
    ALBUMS.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    if args.summary:
        lines = [f"Liste relue sur [Wikipédia]({SOURCE}) : {published} albums parus, "
                 f"{len(albums) - published} annoncés.", ""]
        if added:
            lines += ["**Nouveaux albums**", ""] + [f"- {describe(a)}, {a['date']}" for a in added] + [""]
        if changed:
            lines += ["**Albums modifiés**", ""] + [f"- {describe(a)} : {', '.join(f)}" for a, f in changed] + [""]
        if removed:
            lines += ["**Albums retirés**", ""] + [f"- {describe(a)}" for a in removed] + [""]
        Path(args.summary).write_text("\n".join(lines), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
