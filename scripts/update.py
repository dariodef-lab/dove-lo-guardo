"""Legge la watchlist di Letterboxd e chiede a JustWatch dove si vede ogni film.

Gira da solo su GitHub ogni 3 ore e scrive docs/data.json, che la pagina mostra.
"""
import datetime as dt
import json
import pathlib
import sys
import time

from letterboxdpy.pages.movie_profile import MovieProfile
from letterboxdpy.pages.user_watchlist import extract_watchlist
from simplejustwatchapi import justwatch as jw

USER = "dariodef"
COUNTRY = "IT"
LANG = "it"

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "data.json"
CACHE = ROOT / "data" / "cache.json"

# Tipi di offerta di JustWatch -> gruppi mostrati nella pagina
KIND = {
    "FLATRATE": "stream", "FLATRATE_AND_BUY": "stream",
    "FREE": "free", "ADS": "free", "FAST": "free",
    "RENT": "rent", "BUY": "buy",
    "CINEMA": "cinema",
}


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def match_jw(title, year, tmdb):
    """Trova il film su JustWatch: prima per ID TMDB, poi per titolo + anno."""
    results = jw.search(title, COUNTRY, LANG, 8, False)
    movies = [r for r in results if r.object_type == "MOVIE"] or results
    if tmdb:
        for r in movies:
            if str(r.tmdb_id or "") == str(tmdb):
                return r
    if year:
        for r in movies:
            if r.release_year and abs(r.release_year - int(year)) <= 1:
                return r
    for r in movies:
        if (r.title or "").casefold() == (title or "").casefold():
            return r
    return None


def pack(entry):
    """Raggruppa le offerte per tipo, una per servizio, tenendo il prezzo più basso."""
    out = {}
    for o in entry.offers or []:
        kind = KIND.get(o.monetization_type)
        if not kind or not o.package:
            continue
        group = out.setdefault(kind, {})
        name = o.package.name
        old = group.get(name)
        if old is None or (o.price_value is not None and (old["_p"] is None or o.price_value < old["_p"])):
            group[name] = {"name": name, "icon": o.package.icon, "url": o.url,
                           "price": o.price_string, "_p": o.price_value}
    result = {}
    for kind, group in out.items():
        items = sorted(group.values(), key=lambda x: (x["_p"] is None, x["_p"] or 0, x["name"]))
        for x in items:
            x.pop("_p")
        result[kind] = items
    return result


def main():
    cache = load(CACHE, {})
    prev = load(OUT, {})
    prev_films = {f["slug"]: f for f in prev.get("films", [])}
    meta = cache.setdefault("_meta", {})
    today = now()[:10]
    meta.setdefault("first_run", today)
    errors = []

    try:
        wl = extract_watchlist(USER)["data"]
        # letterboxdpy numera al contrario (l'ultimo aggiunto ha il numero più alto):
        # ordino dal più recente al più vecchio, come su Letterboxd
        items = sorted(wl.values(), key=lambda m: -m.get("no", 0))
        if not items:
            errors.append("Letterboxd: la watchlist risulta vuota.")
    except Exception as e:  # Letterboxd non risponde: si riusa l'ultima lista buona
        errors.append(f"Letterboxd non ha risposto: {e}")
        items = []
    lb_ok = bool(items)
    if not items:
        items = [{"slug": f["slug"], "name": f["title"], "year": f["year"]} for f in prev.get("films", [])]

    films = []
    for m in items:
        slug = m["slug"]
        c = cache.setdefault(slug, {})
        c.setdefault("first_seen", today)
        c["title"] = m.get("name") or c.get("title") or slug
        c["year"] = m.get("year") or c.get("year")
        entry = None
        try:
            if "tmdb" not in c:
                try:
                    c["tmdb"] = MovieProfile(slug).get_tmdb_id()
                except Exception as e:
                    errors.append(f"{c['title']}: pagina Letterboxd non letta ({e})")
                time.sleep(0.6)
            if not c.get("jw") and c.get("jw_checked") != today:
                found = match_jw(c["title"], c["year"], c.get("tmdb"))
                c["jw"] = found.entry_id if found else None
                c["jw_checked"] = today
            if c.get("jw"):
                entry = jw.details(c["jw"], COUNTRY, LANG, False)
        except Exception as e:
            errors.append(f"{c['title']}: JustWatch non ha risposto ({e})")
        old = prev_films.get(slug, {})
        films.append({
            "slug": slug,
            "title": c["title"],
            "year": c["year"],
            "lb": f"https://letterboxd.com/film/{slug}/",
            "jw": entry.url if entry else old.get("jw"),
            "poster": entry.poster if entry else old.get("poster"),
            "release": entry.release_date if entry else old.get("release"),
            "offers": pack(entry) if entry else old.get("offers", {}),
            "title_it": entry.title if entry else old.get("title_it"),
            "backdrop": (entry.backdrops[0] if entry.backdrops else None) if entry else old.get("backdrop"),
            "desc": entry.short_description if entry else old.get("desc"),
            "runtime": entry.runtime_minutes if entry else old.get("runtime"),
            "genres": (entry.genres or []) if entry else old.get("genres", []),
            "imdb": (entry.scoring.imdb_score if entry.scoring else None) if entry else old.get("imdb"),
            "found": bool(c.get("jw")),
            "added": c["first_seen"],
        })
        time.sleep(0.25)

    data = {
        "user": USER,
        "country": COUNTRY,
        "updated": now(),
        "letterboxd_ok": lb_ok,
        "first_run": meta["first_run"],
        "errors": errors[:20],
        "films": films,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"{len(films)} film, {len(errors)} avvisi")
    for e in errors:
        print(" -", e)
    if not films:
        sys.exit("Nessun film: controlla che la watchlist di Letterboxd sia pubblica.")


if __name__ == "__main__":
    main()
