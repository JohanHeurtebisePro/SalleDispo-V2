import glob
import os
import re

import pytest

import app as appli
import database as db
from conftest import RACINE, BASE, MDP


def _routes_post():
    for regle in appli.app.url_map.iter_rules():
        if "POST" in regle.methods:
            args = {n: (1 if "Integer" in type(c).__name__ else "x") for n, c in regle._converters.items()}
            yield appli.app.url_map.bind("localhost").build(regle.endpoint, args, method="POST")


@pytest.mark.parametrize("url", sorted(_routes_post()))
def test_toute_route_post_exige_un_jeton(en_tant_que, url):
    assert en_tant_que("root").post(url, csrf=False).status_code == 400


def test_jeton_invalide_refuse(en_tant_que):
    c = en_tant_que("bob")
    r = c.post("/annuler/ra", {"csrf_token": "faux"}, csrf=False)
    assert r.status_code == 400 and db.get_reservation("ra")["statut"] == "confirmee"


def test_connexion_par_le_champ_du_formulaire(client):
    c = client()
    r = c.post("/login", {"username": "alice", "password": MDP, "csrf_token": c.jeton()}, csrf=False)
    assert r.status_code == 302


def test_referer_externe_refuse_en_https(en_tant_que):
    c = en_tant_que("bob")
    assert c.post("/annuler/ra", headers={"Referer": "https://evil.test/"}).status_code == 400


def test_ajax_notifications(en_tant_que):
    c = en_tant_que("alice")
    nid = db.create_notification("alice", "system", "titre")
    assert c.post(f"/api/notifications/read/{nid}").status_code == 200
    r = c.post("/api/notifications/read-all", csrf=False)
    assert r.status_code == 400 and r.is_json


def test_tous_les_formulaires_post_ont_un_jeton():
    manquants = []
    for f in glob.glob(os.path.join(RACINE, "templates", "*.html")):
        texte = open(f, encoding="utf-8").read()
        for bloc in re.findall(r"<form\b.*?</form>", texte, re.S | re.I):
            if re.search(r'method="post"', bloc, re.I) and "csrf_token()" not in bloc:
                manquants.append((os.path.basename(f), bloc[:80]))
    assert not manquants
