"""
Sauvegarde coherente de la base, meme si l'application tourne.
Utilise l'API de sauvegarde SQLite : copier le seul .db en mode WAL peut perdre
les dernieres ecritures.

    python scripts/sauvegarder.py [dossier] [nombre_a_conserver]
"""
import glob
import os
import sqlite3
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402


def sauvegarder(dossier: str, conserver: int) -> str:
    if not os.path.isfile(config.DB_PATH):
        raise FileNotFoundError(f"Base introuvable : {config.DB_PATH}")
    os.makedirs(dossier, exist_ok=True)
    final = os.path.join(dossier, datetime.now().strftime("salledispo_%Y%m%d_%H%M%S_%f.db"))
    temporaire = final + ".tmp"
    source = sqlite3.connect(config.DB_PATH, timeout=30)
    cible = sqlite3.connect(temporaire)
    try:
        source.backup(cible)
        cible.execute("PRAGMA journal_mode=DELETE")   # fichier unique, sans -wal
        etat = cible.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        cible.close()
        source.close()
    if etat != "ok":
        os.remove(temporaire)
        raise RuntimeError(f"Sauvegarde corrompue : {etat}")
    os.replace(temporaire, final)
    anciennes = sorted(glob.glob(os.path.join(glob.escape(dossier), "salledispo_*.db")))[:-conserver]
    for f in anciennes:
        os.remove(f)
    return final


if __name__ == "__main__":
    dossier = sys.argv[1] if len(sys.argv) > 1 else os.path.join(config.BASE_DIR, "sauvegardes")
    conserver = max(1, int(sys.argv[2])) if len(sys.argv) > 2 else 14
    try:
        print("Sauvegarde : " + sauvegarder(dossier, conserver))
    except Exception as e:
        print(f"Echec de la sauvegarde : {e}", file=sys.stderr)
        sys.exit(1)
