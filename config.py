"""
config.py — Configuration commune de SalleDispo.

Charge mail.env et secrets.env depuis le dossier de l'application (et non depuis
le dossier courant), puis expose les réglages lus dans l'environnement.
Une variable déjà présente dans l'environnement n'est jamais écrasée.
"""
import os

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# SALLEDISPO_LOAD_ENV=0 : ne lit aucun fichier .env (utilisé par les tests).
if os.getenv("SALLEDISPO_LOAD_ENV", "1") != "0":
    for _fichier in ("mail.env", "secrets.env"):
        # utf-8-sig : tolère le BOM que Windows ajoute parfois en début de fichier.
        load_dotenv(os.path.join(BASE_DIR, _fichier), encoding="utf-8-sig")

# Ancienne valeur par défaut, publique car présente dans l'historique du dépôt.
_CLE_INTERDITE = "cle_par_defaut_dev_a_changer_en_prod"


def env_bool(nom: str, defaut: bool) -> bool:
    """Lit un booléen ; une variable absente ou vide vaut la valeur par défaut."""
    valeur = (os.getenv(nom) or "").strip().lower()
    if not valeur:
        return defaut
    return valeur in ("1", "true", "yes", "oui", "on")


def env_int(nom: str, defaut: int) -> int:
    """Lit un entier ; une variable absente ou vide vaut la valeur par défaut."""
    valeur = (os.getenv(nom) or "").strip()
    return int(valeur) if valeur else defaut


def get_secret_key() -> str:
    """
    Retourne FLASK_SECRET_KEY ou lève RuntimeError : aucune valeur par défaut.
    La clé signe les sessions ET chiffre les URL ICS : la changer rend
    illisibles les URL ICS déjà enregistrées.
    """
    cle = (os.getenv("FLASK_SECRET_KEY") or "").strip()
    if not cle:
        raise RuntimeError(
            "FLASK_SECRET_KEY est absente. Renseignez-la dans secrets.env "
            '(python -c "import secrets; print(secrets.token_hex(32))").'
        )
    if cle == _CLE_INTERDITE:
        raise RuntimeError(
            "FLASK_SECRET_KEY utilise l'ancienne valeur par défaut, qui est publique. "
            "Générez une nouvelle clé."
        )
    return cle


DB_PATH = (os.getenv("SALLEDISPO_DB") or "").strip() or os.path.join(BASE_DIR, "salledispo.db")
