"""
serveur.py — Lance SalleDispo avec waitress (utilisé par scripts/lancer.ps1).

Écoute sur 127.0.0.1:5001 par défaut. HOST et PORT sont surchargeables, mais
toute autre adresse que la boucle locale contourne Tailscale Serve : à éviter.
"""
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

import config


def configurer_journaux() -> str:
    dossier = os.getenv("SALLEDISPO_LOGS") or os.path.join(config.BASE_DIR, "logs")
    os.makedirs(dossier, exist_ok=True)
    chemin = os.path.join(dossier, "salledispo.log")
    fichier = RotatingFileHandler(chemin, maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    fichier.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s : %(message)s"))
    racine = logging.getLogger()
    racine.setLevel(logging.INFO)
    racine.addHandler(fichier)
    return chemin


def main() -> int:
    journal = configurer_journaux()
    try:
        from app import app
    except Exception as e:
        logging.exception("Démarrage refusé : %s", e)
        print(f"Démarrage refusé : {e}", file=sys.stderr)
        return 1

    from waitress import serve

    hote = os.getenv("HOST") or "127.0.0.1"
    port = config.env_int("PORT", 5001)
    print(f"SalleDispo : http://{hote}:{port} - journal : {journal}")
    logging.info("Démarrage sur %s:%s", hote, port)
    # waitress supprime par défaut les X-Forwarded-* ; l'application les filtre
    # elle-même (acceptés uniquement depuis la boucle locale, voir app.py).
    try:
        serve(app, host=hote, port=port, threads=8, clear_untrusted_proxy_headers=False)
    except OSError as e:
        logging.error("Impossible d'écouter sur %s:%s : %s", hote, port, e)
        print(f"Impossible d'écouter sur {hote}:{port} (port déjà utilisé ?) : {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
