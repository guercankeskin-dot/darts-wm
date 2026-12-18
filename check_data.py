"""Prüft neue Daten gegen die bisherigen, bevor sie gespeichert werden.

Ändert Wikipedia sein Format, liefert der Parser plötzlich Spiele ohne Namen oder
weniger Ergebnisse. Dann bricht dieses Skript mit Fehler ab: Die alte data.json bleibt,
der Lauf wird in GitHub rot markiert und GitHub schickt eine Fehler-E-Mail.

Aufruf: python3 -I check_data.py data.json new.json
"""
import json
import sys


def quality(ms):
    has = lambda m: m.get("s1") is not None or m.get("sets")
    return {
        "Spiele": len(ms),
        "mit Namen": sum(1 for m in ms if m.get("p1") and m.get("p2")),
        "mit Sieger": sum(1 for m in ms if m.get("winner")),
        "Ergebnis ohne Namen": sum(1 for m in ms if has(m) and not (m.get("p1") and m.get("p2"))),
    }


def main(old_path, new_path):
    old = quality(json.load(open(old_path))["matches"])
    new = quality(json.load(open(new_path))["matches"])
    problems = []
    if new["Spiele"] < 120:
        problems.append(f"nur {new['Spiele']} Spiele gefunden")
    if new["Ergebnis ohne Namen"]:
        problems.append(f"{new['Ergebnis ohne Namen']} Spiele mit Ergebnis, aber ohne Spielernamen")
    if new["mit Namen"] < old["mit Namen"] - 2:
        problems.append(f"Spiele mit Namen: {old['mit Namen']} -> {new['mit Namen']}")
    if new["mit Sieger"] < old["mit Sieger"] - 2:
        problems.append(f"Spiele mit Sieger: {old['mit Sieger']} -> {new['mit Sieger']}")
    print("bisher:", old)
    print("neu:   ", new)
    if problems:
        print("::error title=Wikipedia-Daten nicht lesbar::" + "; ".join(problems)
              + ". Die bisherige data.json bleibt erhalten. Vermutlich hat Wikipedia das Format geändert.")
        sys.exit(1)
    print("Daten plausibel.")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
