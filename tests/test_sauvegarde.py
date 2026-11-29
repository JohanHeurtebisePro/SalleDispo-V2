import os
import re
import sqlite3
import sys

import config
from conftest import RACINE

sys.path.insert(0, os.path.join(RACINE, "scripts"))
import sauvegarder as sv  # noqa: E402


def test_sauvegarde_complete_et_rotation(tmp_path):
    ouverte = sqlite3.connect(config.DB_PATH)      # application en cours d'utilisation (WAL)
    fichiers = [sv.sauvegarder(str(tmp_path), 2) for _ in range(3)]
    ouverte.close()
    assert sorted(os.listdir(tmp_path)) == sorted(os.path.basename(f) for f in fichiers[1:])
    c = sqlite3.connect(fichiers[-1])
    assert c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 6
    c.close()


def test_scripts_powershell_en_ascii():
    dossier = os.path.join(RACINE, "scripts")
    for f in os.listdir(dossier):
        if f.endswith(".ps1"):
            contenu = open(os.path.join(dossier, f), "rb").read()
            assert contenu.isascii(), f
            assert not re.search(rb"tailscale\s+\w+|Set-ExecutionPolicy|New-NetFirewallRule|netsh", contenu), f
