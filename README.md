# Darts-WM 2027

Schlichte Handy-Web-App zur PDC-Weltmeisterschaft 2026/27: Spiele von heute, Ergebnisse, anstehende Spiele, Turnierbaum und Infos zu den Spielern. Spiele mit deutscher Beteiligung sind weiß hinterlegt.

- `index.html`: die App (eine Seite, kein Build nötig); fragt Wikipedia jede Minute direkt nach neuen Ergebnissen
- `wiki.js`: liest Spielplan und Ergebnisse aus dem Wikipedia-Artikel (gleiche Logik wie `update.py`)
- `data.json`: Spielplan, Ergebnisse und Turnierbaum, wird automatisch aktualisiert
- `players.json`: Land, Alter, Spitzname und Erfolge der Spieler
- `update.py`: holt die Daten von Wikipedia (`python3 update.py data.json`, mit `--players` auch `players.json`)
- `.github/workflows/update.yml`: GitHub Actions führt `update.py` während der WM alle 30 Minuten aus (Rückfall, falls Wikipedia im Browser nicht erreichbar ist)

Daten: Wikipedia, „2027 PDC World Darts Championship“ und die Artikel der Spieler, Lizenz CC BY-SA 4.0.
