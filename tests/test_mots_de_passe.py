import re

import pytest

import app as appli
import database as db
from conftest import MDP


def test_page_oublie_annonce_l_absence_d_email(client):
    t = client().get("/mot-de-passe-oublie").get_data(as_text=True)
    assert "désactivé" in t and "administrateur" in t


def test_demande_transmise_et_reponse_identique(client):
    reponses = []
    for i, u in enumerate(("alice", "inconnu")):
        r = client(f"100.64.1.{i}").post("/mot-de-passe-oublie", {"username": u})
        assert r.status_code == 200
        t = r.get_data(as_text=True)
        assert "vient d'être envoyé" not in t and "Aucun e-mail" in t.replace("&#39;", "'")
        reponses.append(re.sub(r'value="[^"]*"', "", t))
    assert reponses[0] == reponses[1]
    assert [d["username"] for d in db.get_pwd_requests("en_attente")] == ["alice"]
    with db.get_conn() as conn:
        assert conn.execute("SELECT COUNT(*) FROM password_reset_tokens").fetchone()[0] == 0


def test_demande_limitee(client):
    c = client()
    codes = [c.post("/mot-de-passe-oublie", {"username": "alice"}).status_code for _ in range(7)]
    assert codes[0] == 200 and codes[-1] == 429
    assert c.connexion("alice").status_code == 302   # compteur distinct de la connexion


def test_avec_email_lien_base_sur_app_base_url(client, monkeypatch):
    envois = []
    monkeypatch.setattr(appli, "EMAIL_ENABLED", True)
    monkeypatch.setattr(appli, "send_password_reset", lambda **kw: envois.append(kw) or True)
    r = client().post("/mot-de-passe-oublie", {"username": "alice"})
    assert r.status_code == 200 and "lien de réinitialisation" in r.get_data(as_text=True)
    assert envois[0]["reset_url"].startswith("https://salles.exemple.test/reinitialiser/")


def test_approbation_impose_un_changement(en_tant_que, client):
    db.create_pwd_request("alice", "x")
    rid = db.get_pwd_requests()[0]["id"]
    root = en_tant_que("root")
    root.post(f"/admin/pwd_request/{rid}/traiter", {"action": "approuver", "new_password": "temporaire-1"})
    assert db.get_user("alice")["must_change_password"] == 1
    root.post(f"/admin/pwd_request/{rid}/traiter", {"action": "approuver", "new_password": "autre-mdp-22"})
    assert db.check_password("alice", "temporaire-1")   # une demande ne se traite qu'une fois


def test_reset_admin_affiche_le_mot_de_passe_sans_email(en_tant_que, client):
    c = en_tant_que("root")
    c.post("/admin/utilisateur/alice/reset-password")
    page = c.get("/admin").get_data(as_text=True)
    m = re.search(r"Mot de passe temporaire pour alice : (\w{12})", page)
    assert m and "e-mail de notification a été envoyé" not in page
    assert client("100.64.0.9").connexion("alice", m.group(1)).headers["Location"] == "/changer-mon-mot-de-passe"


def test_changement_impose_non_contournable(client):
    db.set_must_change_password("alice")
    c = client()
    assert c.connexion("alice").headers["Location"] == "/changer-mon-mot-de-passe"
    for url in ("/", "/profil", "/mes-reservations", "/salle/A1", "/tv"):
        r = c.get(url)
        assert r.status_code == 302 and r.headers["Location"] == "/changer-mon-mot-de-passe"
    assert c.get("/api/notifications").status_code == 403
    assert c.get("/changer-mon-mot-de-passe").status_code == 200
    for mdp, conf in (("court", "court"), ("assez-long-1", "different-22")):
        r = c.post("/changer-mon-mot-de-passe", {"new_password": mdp, "confirm_password": conf})
        assert r.status_code == 200 and 'role="alert"' in r.get_data(as_text=True)
    r = c.post("/changer-mon-mot-de-passe", {"new_password": "nouveau-mdp-1", "confirm_password": "nouveau-mdp-1"})
    assert r.status_code == 302
    assert c.get("/").status_code == 200 and db.check_password("alice", "nouveau-mdp-1")


def test_reinitialisation_par_jeton(client):
    c = client()
    assert "invalide" in c.get("/reinitialiser/faux").get_data(as_text=True)
    jeton = db.create_reset_token("alice")
    assert c.get(f"/reinitialiser/{jeton}").status_code == 200
    r = c.post(f"/reinitialiser/{jeton}", {"new_password": "nouveau-mdp-1", "confirm_password": "nouveau-mdp-1"})
    assert "modifié" in r.get_data(as_text=True) and db.check_password("alice", "nouveau-mdp-1")
    assert "invalide" in c.get(f"/reinitialiser/{jeton}").get_data(as_text=True)


def test_annonce_sans_email(en_tant_que):
    c = en_tant_que("root")
    c.post("/admin/annonce/envoyer", {"sujet": "Info", "corps": "Bonjour", "cible_type": "tous"})
    assert "e-mails désactivés" in c.get("/admin").get_data(as_text=True)
    assert any(n["type"] == "annonce" for n in db.get_notifications("alice"))
    assert db.get_annonces()[0]["statut"] == "envoyee"


def test_404(client, en_tant_que):
    for c in (client(), en_tant_que("alice"), en_tant_que("root")):
        r = c.get("/nexiste-pas")
        assert r.status_code == 404 and "Page introuvable" in r.get_data(as_text=True)
    r = en_tant_que("alice").get("/api/nexiste-pas")
    assert r.status_code == 404 and r.is_json
    assert en_tant_que("alice").get("/salle/ZZZ").status_code == 404


def test_403_stylise(en_tant_que):
    r = en_tant_que("alice").get("/admin")
    assert r.status_code == 403 and "Accès refusé" in r.get_data(as_text=True)


@pytest.mark.parametrize("qui,url", [("root", "/admin"), ("adm1", "/admin"), ("root", "/admin/salle/A1/edit"),
                                     ("alice", "/"), ("alice", "/salle/A1"), ("alice", "/reserver/A1"),
                                     ("alice", "/mes-reservations"), ("alice", "/tv"), ("alice", "/profil"),
                                     ("alice", "/choisir-site")])
def test_pages_principales(en_tant_que, qui, url):
    assert en_tant_que(qui).get(url).status_code == 200
