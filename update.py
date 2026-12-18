#!/usr/bin/env python3
"""Liest Spielplan, Ergebnisse und Setzliste der PDC-WM 2027 aus Wikipedia
(en.wikipedia.org, Artikel '2027 PDC World Darts Championship', CC BY-SA 4.0)
und schreibt sie als data.json. Mit --players zusätzlich players.json: Land, Geburtsdatum,
Spitzname und beste Ergebnisse der Spieler aus ihren Wikipedia-Artikeln, dazu die PDC-Weltrangliste.  Aufruf: python3 update.py [ausgabe.json] [--players]"""
import json, os, re, sys, urllib.request, datetime

TITLE = "2027_PDC_World_Darts_Championship"
URL = f"https://en.wikipedia.org/w/index.php?title={TITLE}&action=raw"
MONTHS = {m: i for i, m in enumerate(["January","February","March","April","May","June","July",
          "August","September","October","November","December"], 1)}
ROUNDS = {"1": "1. Runde", "2": "2. Runde", "3": "3. Runde", "4": "Achtelfinale",
          "QF": "Viertelfinale", "SF": "Halbfinale", "F": "Finale"}

def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": "darts-wm-app/1.0 (personal use)"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8")

def split_cells(line):
    """Zeile '| a || b || c' in Zellen zerlegen, ohne in {{...}} oder [[...]] zu trennen."""
    s = line[1:]
    cells, cur, depth, i = [], "", 0, 0
    while i < len(s):
        two = s[i:i+2]
        if two in ("{{", "[["): depth += 1; cur += two; i += 2; continue
        if two in ("}}", "]]"): depth = max(0, depth-1); cur += two; i += 2; continue
        if two == "||" and depth == 0: cells.append(cur); cur = ""; i += 2; continue
        cur += s[i]; i += 1
    cells.append(cur)
    out = []
    for c in cells:  # Attribute wie 'rowspan=4|' oder 'style="..." |' abtrennen
        depth, cut = 0, -1
        for j in range(len(c)):
            if c[j:j+2] in ("{{", "[["): depth += 1
            elif c[j:j+2] in ("}}", "]]"): depth -= 1
            elif c[j] == "|" and depth == 0: cut = j; break
        if cut >= 0 and re.fullmatch(r'\s*((rowspan|colspan|style|scope|class)\s*=\s*("[^"]*"|\S+)\s*)+', c[:cut]):
            c = c[cut+1:]
        out.append(c.strip())
    return out

def clean(t):
    t = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", t)
    t = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"\{\{(?:flagathlete|flagicon)[^}]*\}\}", "", t)
    t = re.sub(r"\{\{[^{}]*\}\}", "", t)
    t = re.sub(r"<[^>]+>", "", t).replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", t).strip()

def player(cell):
    # Neues Format: {{PDCFlag|Name|avg=96.96|b=1}}, b markiert den Sieger
    f = re.search(r"\{\{\s*PDCFlag\s*\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", cell, re.I)
    if f:
        parts = re.split(r"\|(?![^\[]*\]\])", f.group(1))
        kv = {}
        for x in parts[1:]:
            if "=" in x:
                k, v = x.split("=", 1)
                kv[k.strip()] = v.strip()
        try:
            avg = float(kv.get("avg", ""))
        except ValueError:
            avg = None
        won = bool(kv.get("b") and kv["b"] != "0") or "'''" in cell
        return clean(parts[0].replace("'''", "")), avg, won
    won = "'''" in cell
    avg = None
    m = re.search(r"(\d{2,3}\.\d{1,2})\s*\)?\s*$", re.sub(r"\{\{[^{}]*\}\}|<[^>]+>", " ", cell).strip())
    if m: avg = float(m.group(1))
    name = clean(cell.replace("'''", ""))
    name = re.sub(r"\(?\s*\d{2,3}\.\d{1,2}\s*\)?$", "", name).strip()
    return name, avg, won

def score(cell):
    m = re.search(r"dart score\s*\|\s*(\d+)\s*\|\s*(\d+)", cell)
    if not m: m = re.fullmatch(r"\s*(\d+)\s*[–\-:]\s*(\d+)\s*", clean(cell))
    return (int(m.group(1)), int(m.group(2))) if m else None

def parse(text):
    sched = text[text.index("==Schedule=="):text.index("==Draw==")]
    matches, date, time, rnd = [], None, None, None
    y0 = re.search(r"dates\s*=\s*\d+ \w+ (\d{4})", text)  # Startjahr, falls im Spielplan kein Jahr steht
    for line in sched.split("\n"):
        d = re.search(r"title=\w+day, (\d+) (\w+)(?: (\d{4}))?", line)
        if d and d.group(2) in MONTHS:
            y = d.group(3) or (str(int(y0.group(1)) + (0 if MONTHS[d.group(2)] >= 7 else 1)) if y0 else "")
            date = f"{y}-{MONTHS[d.group(2)]:02d}-{int(d.group(1)):02d}"
        t = re.search(r"(Afternoon|Evening|Morning) session \((\d+:\d+) (?:\[\[[^\]]*\|)?GMT", line)
        if t: time = t.group(2)
        if not re.match(r"^\|\s*('''\d+'''|\d+)\s*\|\|", line): continue
        c = split_cells(line)
        no = int(clean(c[0].replace("'''", "")))
        if not re.search(r"\[\[|'''|\w", c[2]) or len(c) < 5 or c[1].strip() in ROUNDS or clean(c[1]) in ROUNDS:
            pass
        # Runde steht nur in der ersten Zeile eines Blocks (rowspan)
        if clean(c[1]) in ROUNDS: rnd = clean(c[1]); c = [c[0]] + c[2:]
        else: c = [c[0]] + c[1:]
        p1, a1, w1 = player(c[1]); sc = score(c[2]); p2, a2, w2 = player(c[3])
        sets = [s for s in (score(x) for x in c[4:]) if s]
        matches.append({"no": no, "date": date, "time": time, "round": rnd, "roundName": ROUNDS.get(rnd, rnd),
                        "p1": p1, "p2": p2, "avg1": a1, "avg2": a2, "s1": sc[0] if sc else None,
                        "s2": sc[1] if sc else None, "sets": sets,
                        "winner": 1 if w1 and not w2 else 2 if w2 and not w1 else None})
    seeds = {}
    for m in re.finditer(r"RD1-seed(\d+)\s*=\s*([^\n|]*)\n\|\s*RD1-team\1\s*=\s*(.*)", text):
        sd, team = m.group(2).strip(), m.group(3)
        n = re.search(r"PDCFlag\|(?:txt=)?([^|}]+)", team) or re.search(r"txt=([^|}]+)", team)
        if n and sd and sd != "&nbsp;": seeds[clean(n.group(1))] = sd
    return matches, seeds


COUNTRIES = {"ENG":"England","NED":"Niederlande","GER":"Deutschland","SWE":"Schweden","AUS":"Australien",
  "USA":"USA","SCO":"Schottland","JPN":"Japan","WAL":"Wales","CAN":"Kanada","POL":"Polen","IRL":"Irland",
  "HKG":"Hongkong","CZE":"Tschechien","BEL":"Belgien","AUT":"Österreich","TUR":"Türkei","RSA":"Südafrika",
  "POR":"Portugal","PHL":"Philippinen","PHI":"Philippinen","NZL":"Neuseeland","NOR":"Norwegen",
  "NIR":"Nordirland","MAC":"Macau","KEN":"Kenia","IND":"Indien","HUN":"Ungarn","CHN":"China",
  "ARG":"Argentinien","LVA":"Lettland","LTU":"Litauen","ESP":"Spanien","DEN":"Dänemark","FIN":"Finnland",
  "FRA":"Frankreich","ITA":"Italien","SUI":"Schweiz","GIB":"Gibraltar","BRA":"Brasilien","SGP":"Singapur",
  "MAS":"Malaysia","THA":"Thailand","KOR":"Südkorea","TPE":"Taiwan","CRO":"Kroatien","SVK":"Slowakei",
  "SLO":"Slowenien","EST":"Estland","ISL":"Island","BRN":"Bahrain","UAE":"VAE","ROU":"Rumänien","GRE":"Griechenland"}
# Turniere aus der Infobox der Spielerartikel (Reihenfolge = Anzeige)
EVENTS = [("world_championship","WM"),("matchplay","World Matchplay"),("grand_prix","World Grand Prix"),
  ("grand_slam","Grand Slam"),("UK_open","UK Open"),("premier_league","Premier League"),
  ("pc_finals","Players Championship Finals"),("European","European Championship"),("masters","World Masters"),
  ("world_series_finals","World Series Finals"),("world_cup","World Cup"),("bdo_world","BDO/WDF-WM")]
STAGES = [("Winner","Sieger"),("Runner-up","Finale"),("Runner up","Finale"),("Semi-finals","Halbfinale"),
  ("Semi-final","Halbfinale"),("Quarter-finals","Viertelfinale"),("Quarter-final","Viertelfinale"),
  ("Last 16","Achtelfinale"),("Last 32","Letzte 32"),("Last 48","Letzte 48"),("Last 64","Letzte 64"),
  ("Last 96","Letzte 96"),("Last 128","Letzte 128"),("Group stage","Gruppenphase")]

def api_pages(titles):
    """Wikitext mehrerer Artikel (je 20) über die MediaWiki-API, Weiterleitungen aufgelöst."""
    import urllib.parse
    out = {}
    for i in range(0, len(titles), 20):
        q = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
             "redirects": 1, "format": "json", "formatversion": 2, "titles": "|".join(titles[i:i+20])})
        req = urllib.request.Request("https://en.wikipedia.org/w/api.php?" + q,
                                     headers={"User-Agent": "darts-wm-app/1.0 (personal use)"})
        import time
        d = None
        for wait in (3, 10, 30, 60, 90):  # Wikipedia drosselt bei zu vielen Anfragen (HTTP 429)
            time.sleep(wait)
            try:
                d = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))["query"]; break
            except Exception as e:
                print("API-Fehler, neuer Versuch:", e)
        if d is None: continue
        norm = {n["to"]: n["from"] for n in d.get("normalized", [])}
        back = {r["to"]: r["from"] for r in d.get("redirects", [])}
        for p in d.get("pages", []):
            if "revisions" not in p: continue
            t = back.get(p["title"], p["title"]); t = norm.get(t, t)
            out[t] = (p["title"], p["revisions"][0]["slots"]["main"]["content"])
    return out

def infobox_field(text, key):
    m = re.search(r"^\|\s*" + re.escape(key) + r"\s*=(.*)$", text, re.M | re.I)
    return m.group(1).strip() if m else ""

def event_result(raw):
    """Infobox-Eintrag wie 'Winner (2): 2025, 2026' -> {stage, count, years}"""
    t = clean(raw.replace("'" * 3, ""))
    for en, de in STAGES:
        m = re.match(re.escape(en) + r"\s*(?:\((\d+)\))?\s*:?\s*(.*)", t, re.I)
        if m:
            years = ", ".join(re.findall(r"\b(?:19|20)\d\d\b", m.group(2)))
            return {"stage": de, "count": int(m.group(1) or 1), "years": years}
    return None

def players(text):
    sec = text[text.index("===List of qualifiers==="):text.index("==Schedule==")]
    res, links = {}, {}
    for m in re.finditer(r"flagathlete\|(.*?)\|([A-Z]{3})\}\}", sec):
        cell, code = m.group(1), m.group(2)
        lk = re.match(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]", cell)
        name = clean(cell)
        res[name] = {"country": COUNTRIES.get(code, code)}
        if lk: links[lk.group(1).strip()] = name
    for title, (real, wt) in api_pages(list(links)).items():
        if title not in links: continue
        p = res[links[title]]
        bd = re.search(r"(\d{4})\|(\d{1,2})\|(\d{1,2})", infobox_field(wt, "birth_date"))
        if bd: p["born"] = f"{bd.group(1)}-{int(bd.group(2)):02d}-{int(bd.group(3)):02d}"
        nick = clean(infobox_field(wt, "nickname")).strip('"“” ')
        if nick: p["nick"] = nick
        place = clean(infobox_field(wt, "birth_place"))
        if place: p["place"] = place
        ev = []
        for key, label in EVENTS:
            r = event_result(infobox_field(wt, key))
            if r: r["event"] = label; ev.append(r)
        if ev: p["events"] = ev
        p["wiki"] = "https://en.wikipedia.org/wiki/" + real.replace(" ", "_")
    return res

def world_rankings():
    """PDC-Weltrangliste aus Wikipedias Datenmodul: {Name: (Platz, Preisgeld)} und Stand."""
    url = "https://en.wikipedia.org/w/index.php?title=Module:DartsRankings/data/PDC_Rankings&action=raw"
    req = urllib.request.Request(url, headers={"User-Agent": "darts-wm-app/1.0 (personal use)"})
    lua = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    block = lua[lua.index("data.rankings"):]
    block = block[:block.index("}\n")] if "}\n" in block else block
    ranks = {m.group(1): (int(m.group(2)), m.group(3)) for m in
             re.finditer(r'\{\s*"([^"]+)"\s*,\s*(\d+)\s*,\s*"([^"]*)"\s*\}', block)}
    up = re.search(r"data\.updated\s*=\s*\{\s*day\s*=\s*(\d+),\s*month\s*=\s*'(\w+)'\s*,\s*year\s*=\s*(\d+)", lua)
    stand = f"{up.group(3)}-{MONTHS[up.group(2)]:02d}-{int(up.group(1)):02d}" if up else None
    return ranks, stand

def add_rankings(pinfo):
    ranks, stand = world_rankings()
    import unicodedata
    norm = lambda s: unicodedata.normalize("NFD", s.replace("ł", "l").replace("ø", "o")).encode("ascii", "ignore").decode().lower().replace("’", "'").strip()
    by = {norm(k): v for k, v in ranks.items()}
    for name, p in pinfo.items():
        r = by.get(norm(name))
        if r: p["rank"], p["money"] = r
    pinfo["_meta"] = {"rankingDate": stand}
    return pinfo

def draw_order(text):
    """Die 128 Spieler in der Reihenfolge des Turnierbaums (Abschnitte 1-8, Plätze 1-16)."""
    sec = text[text.index("==Draw=="):]
    order = []
    for block in re.split(r"\{\{#invoke:bracket\|16TeamBracket", sec)[1:]:
        for i in range(1, 17):
            m = re.search(r"RD1-team%02d\s*=\s*(.*?)\s*(?=\|\s*RD1-|\n|$)" % i, block)
            t = m.group(1) if m else ""
            n = re.search(r"PDCFlag\|(?:txt=)?([^|}]+)", t)
            order.append(clean(n.group(1)) if n else clean(t))
    return order

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = args[0] if args else "data.json"
    text = fetch()
    matches, seeds = parse(text)
    draw = draw_order(text)
    assert len(draw) == 128, f"Turnierbaum: {len(draw)} statt 128 Plätze"
    if "--players" in sys.argv:  # Spielerinfos nur auf Wunsch (ändern sich im Turnier nicht)
        pinfo = add_rankings(players(text))
        pout = os.path.join(os.path.dirname(os.path.abspath(out)), "players.json")
        with open(pout, "w", encoding="utf-8") as f: json.dump(pinfo, f, ensure_ascii=False, separators=(",", ":"))
        print(f"{len(pinfo)} Spieler, {sum('born' in p for p in pinfo.values())} mit Artikel -> {pout}")
    assert len(matches) >= 120, f"nur {len(matches)} Spiele gefunden"
    data = {"updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": "https://en.wikipedia.org/wiki/" + TITLE, "seeds": seeds, "draw": draw, "matches": matches}
    with open(out, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    done = sum(1 for m in matches if m["s1"] is not None)
    print(f"{len(matches)} Spiele, {done} mit Ergebnis, -> {out}")

if __name__ == "__main__":
    main()
