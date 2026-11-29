import io
import os

import pytest

import app as appli
import database as db
from conftest import MDP


def _toutes(prefixe):
    for regle in appli.app.url_map.iter_rules():
        if regle.rule.startswith(prefixe):
            args = {n: (1 if "Integer" in type(c).__name__ else "x") for n, c in regle._converters.items()}
            for m in sorted(regle.methods & {"GET", "POST"}):
                yield m, appli.app.url_map.bind("localhost").build(regle.endpoint, args, method=m)


@pytest.mark.parametrize("methode,url", sorted(_toutes("/admin")))
def test_etudiant_refuse_sur_toute_l_administration(en_tant_que, methode, url):
    c = en_tant_que("alice")
    assert (c.get(url) if methode == "GET" else c.post(url)).status_code == 403


PUBLIQUES = {"login", "forgot_password", "reset_password", "static"}


def test_anonyme_renvoye_vers_la_connexion(client):
    c = client()
    for regle in appli.app.url_map.iter_rules():
        if regle.endpoint in PUBLIQUES:
            continue
        args = {n: (1 if "Integer" in type(x).__name__ else "x") for n, x in regle._converters.items()}
        for m in regle.methods & {"GET", "POST"}:
            url = appli.app.url_map.bind("localhost").build(regle.endpoint, args, method=m)
            r = c.get(url) if m == "GET" else c.post(url)
            assert r.status_code == 302 and "/login" in r.headers["Location"], (m, url)


# ── Étudiants ────────────────────────────────────────────────────────────────

def test_etudiant_ne_peut_annuler_que_ses_reservations(en_tant_que):
    en_tant_que("alice").post("/annuler/ra")
    assert db.get_reservation("ra")["statut"] == "confirmee"
    en_tant_que("bob").post("/annuler/ra")
    assert db.get_reservation("ra")["statut"] == "annulee"


def test_notifications_cloisonnees(en_tant_que):
    nid = db.create_notification("bob", "system", "pour bob")
    c = en_tant_que("alice")
    c.post(f"/api/notifications/read/{nid}")
    assert db.get_unread_count("bob") == 1
    assert "pour bob" not in c.get("/api/notifications").get_data(as_text=True)


@pytest.fixture
def resa_en_cours():
    from datetime import datetime, timedelta
    now = datetime.now(appli.TZ_PARIS)
    db.add_reservation("now", "A1", "bob", "motif-secret", (now - timedelta(hours=1)).isoformat(),
                       (now + timedelta(hours=1)).isoformat(), now.isoformat(), nb_personnes=20)
    db.add_participants("now", ["carol"])


@pytest.mark.parametrize("capacite", ["20", "40", "?"])   # RÉSERVÉ, PARTIEL, capacité inconnue
def test_details_masques_aux_tiers(en_tant_que, resa_en_cours, capacite):
    db.update_salle("A1", places=capacite)
    secrets = ("motif-secret", "Bob Nom", "Carol Nom", '"bob"', "N-bob", "par bob")
    c = en_tant_que("alice")
    for url in ("/", "/salle/A1", "/tv", "/reserver/A1", "/mes-reservations", "/api/creneaux/A1"):
        texte = c.get(url).get_data(as_text=True)
        assert not [s for s in secrets if s in texte], url


@pytest.mark.parametrize("qui", ["bob", "carol", "adm1", "root"])
def test_details_visibles_aux_concernes(en_tant_que, resa_en_cours, qui):
    assert "motif-secret" in en_tant_que(qui).get("/salle/A1").get_data(as_text=True)


@pytest.mark.parametrize("capacite", ["20", "40", "?"])
def test_ecran_tv_toujours_anonyme(en_tant_que, resa_en_cours, capacite):
    db.update_salle("A1", places=capacite)
    page = en_tant_que("root").get("/tv").get_data(as_text=True)
    assert "motif-secret" not in page and "Carol Nom" not in page and "Bob Nom" not in page


def test_admin_d_un_autre_site_ne_voit_pas_les_details(en_tant_que, resa_en_cours):
    assert "motif-secret" not in en_tant_que("adm2").get("/salle/A1").get_data(as_text=True)


def test_recherche_sans_numero_etudiant_ni_admin(en_tant_que):
    c = en_tant_que("alice")
    assert c.get("/api/users/search?q=bob").get_json() == [
        {"username": "bob", "nom_complet": "Bob Nom", "promotion": ""}]
    assert c.get("/api/users/search?q=N-bob").get_json() == []
    assert c.get("/api/users/search?q=adm").get_json() == []


def _jour_ouvre():
    from datetime import date, timedelta
    j = date.today() + timedelta(days=1)
    while j.weekday() > 4:
        j += timedelta(days=1)
    return j.isoformat()


def test_reservation_filtre_les_participants(en_tant_que):
    r = en_tant_que("alice").post("/reserver/A1", {
        "date": _jour_ouvre(), "heure_debut": "10:00", "heure_fin": "11:00", "motif": "projet",
        "participants[]": ["bob", "bob", "alice", "adm1", "inconnu"]})
    assert r.status_code == 302
    resa = db.get_all_reservations_user("alice")[0]
    assert resa["nb_personnes"] == 2
    assert [p["username"] for p in db.get_participants(resa["id"])] == ["bob"]


def test_creneaux_parametre_invalide(en_tant_que):
    assert en_tant_que("alice").get("/api/creneaux/A1?nb_personnes=abc").status_code == 200


# ── Admin de site ────────────────────────────────────────────────────────────

def _interdits(s1):
    dates = {"date_debut": "2099-01-05", "heure_debut": "10:00", "date_fin": "2099-01-05", "heure_fin": "11:00", "motif": "x"}
    return [
        ("/admin/annuler_reservation/rb", {}),
        ("/annuler/rb", {}),
        ("/admin/reserver_manuel", {"salle": "B1", "user_cible": "bob", "date": "2099-01-06",
                                    "heure_debut": "10:00", "heure_fin": "11:00", "motif": "x"}),
        ("/admin/bloquer_salle", {"salle": "B1", **dates}),
        ("/admin/debloquer_salle/blocB", {}),
        ("/admin/salle/B1/edit", {"action": "update_infos", "nom_complet": "pirate"}),
        ("/admin/salle/B1/refresh-ics", {}),
        ("/admin/salle/B1/toggle", {}),
        ("/admin/salle/B1/supprimer", {}),
        ("/admin/salle/B1/photo/upload", {}),
        ("/admin/salle/B1/photo/1/delete", {}),
        ("/admin/salle/B1/photo/1/edit", {"legende": "pirate"}),
        ("/admin/sites/assigner-salle", {"nom_salle": "B1", "site_id": str(s1)}),
        ("/admin/sites/assigner-salle", {"nom_salle": "B1", "site_id": ""}),
        ("/admin/sites/assigner-admin", {"username": "adm1", "site_id": ""}),
        ("/admin/sites/2/modifier", {}),
        ("/admin/admin-compte/creer", {"username": "z", "password": MDP, "nom_complet": "z"}),
        ("/admin/utilisateur/ajouter", {"username": "z", "password": MDP, "nom_complet": "z"}),
        ("/admin/utilisateur/modifier/root", {"new_password": "pirate-pirate"}),
        ("/admin/utilisateur/modifier/bob", {"new_password": "pirate-pirate"}),
        ("/admin/utilisateur/toggle/adm2", {}),
        ("/admin/utilisateur/root/reset-password", {}),
        ("/admin/pwd_request/1/traiter", {"action": "refuser"}),
        ("/admin/annonce/envoyer", {"sujet": "x", "corps": "x"}),
        ("/admin/parametres/etablissement", {}),
        ("/admin/promotions/ajouter", {"nom": "x"}),
    ]


@pytest.mark.parametrize("i", range(len(_interdits(1))))
def test_admin_de_site_limite_a_son_site(en_tant_que, donnees, i):
    db.add_blocage("blocB", "B1", "2099-01-05T10:00:00+01:00", "2099-01-05T11:00:00+01:00", "m", "adm2", "x")
    url, data = _interdits(donnees["s1"])[i]
    url = url.replace("/sites/2/", f"/sites/{donnees['s2']}/")
    assert en_tant_que("adm1").post(url, data).status_code == 403
    assert db.get_reservation("rb")["statut"] == "confirmee"
    assert db.get_blocage("blocB")
    salle = db.get_salle("B1")
    assert salle["actif"] == 1 and salle["nom_complet"] == "Salle B1" and salle["site_id"] == donnees["s2"]
    for u in ("root", "bob", "adm2"):
        assert db.check_password(u, MDP) and db.get_user(u)["actif"]
    assert db.get_user("z") is None


def test_admin_de_site_agit_sur_son_site(en_tant_que):
    c = en_tant_que("adm1")
    assert c.post("/admin/salle/A1/toggle").status_code == 302 and db.get_salle("A1")["actif"] == 0
    assert c.post("/admin/annuler_reservation/ra").status_code == 302
    assert db.get_reservation("ra")["statut"] == "annulee"
    assert any(n["type"] == "annulation" for n in db.get_notifications("bob"))


def test_photo_d_une_autre_salle_non_modifiable(en_tant_que):
    pid = db.add_photo_salle("B1", "b.png", "origine")
    en_tant_que("adm1").post(f"/admin/salle/A1/photo/{pid}/edit", {"legende": "pirate"})
    assert db.get_photos_salle("B1")[0]["legende"] == "origine"


def test_signalements_et_commentaires_cloisonnes(en_tant_que):
    rid = db.add_report("B1", "Panne", "desc")
    cid = db.add_report_comment(rid, "adm2", "texte")
    c = en_tant_que("adm1")
    assert c.get(f"/admin/api/signalement/{rid}").status_code == 403
    for url in (f"/admin/signalement/commentaire/{cid}/modifier", f"/admin/signalement/commentaire/{cid}/supprimer",
                f"/admin/signalement/{rid}/priorite", f"/admin/signalement/{rid}/affecter",
                f"/admin/signalement/{rid}/commentaire", f"/admin/signalement_statut/B1/{rid}",
                f"/admin/supprimer_signalement/B1/{rid}"):
        assert c.post(url, {"texte": "pirate"}).status_code == 403, url
    assert db.get_report_comments(rid)[0]["texte"] == "texte"


def test_lecture_cloisonnee(en_tant_que):
    db.add_blocage("blocB", "B1", "2099-01-05T10:00:00+01:00", "2099-01-05T11:00:00+01:00", "motif-blocage-b", "adm2", "x")
    db.create_pwd_request("carol", "demande-carol")
    c = en_tant_que("adm1")
    page = c.get("/admin?semaine=2099-01-05").get_data(as_text=True)
    for secret in ("motif-blocage-b", "demande-carol", "carol@exemple.test", "adm2@exemple.test", '"B1"'):
        assert secret not in page, secret
    csv = c.get("/admin/export_reservations").get_data(as_text=True)
    assert "A1" in csv and "B1" not in csv
    assert "B1" in en_tant_que("root").get("/admin/export_reservations").get_data(as_text=True)


def test_export_neutralise_les_formules(en_tant_que):
    with db.get_conn() as conn:
        conn.execute("UPDATE reservations SET motif='=cmd()' WHERE id='ra'")
    assert ";'=cmd();" in en_tant_que("root").get("/admin/export_reservations").get_data(as_text=True)


# ── Super-admin ──────────────────────────────────────────────────────────────

def test_suppression_site_refusee_si_admins(en_tant_que, donnees):
    c = en_tant_que("root")
    c.post(f"/admin/sites/{donnees['s2']}/supprimer")
    assert db.get_site(donnees["s2"]) and db.get_user("adm2")["site_id"] == donnees["s2"]
    vide = db.create_site("Vide")
    c.post(f"/admin/sites/{vide}/supprimer")
    assert db.get_site(vide) is None


def test_site_inexistant_ne_cree_pas_de_super_admin(en_tant_que):
    c = en_tant_que("root")
    for site in ("999", "abc", "²"):
        c.post("/admin/admin-compte/creer", {"username": "z", "password": MDP, "nom_complet": "z", "site_id": site})
        assert db.get_user("z") is None
        c.post("/admin/sites/assigner-admin", {"username": "adm1", "site_id": site})
        assert db.get_user("adm1")["site_id"] is not None


def test_super_admin_ne_peut_se_neutraliser(en_tant_que, donnees):
    c = en_tant_que("root")
    c.post("/admin/utilisateur/toggle/root")
    c.post("/admin/sites/assigner-admin", {"username": "root", "site_id": str(donnees["s1"])})
    u = db.get_user("root")
    assert u["actif"] and u["site_id"] is None


def test_compte_desactive_perd_sa_session(en_tant_que):
    c = en_tant_que("alice")
    db.toggle_user_actif("alice")
    assert c.get("/").status_code == 302


# ── Fichiers, redirections, injection ────────────────────────────────────────

@pytest.mark.parametrize("nom", ["../app.py", "../secrets.env", "/etc/passwd", "C:\\x.ics", "..\\x.ics",
                                 "../x.ics", "a/b.ics", "x.txt", "..", "C:x.ics", "x.ics\n"])
def test_fichier_ics_confine(en_tant_que, nom):
    assert appli._chemin_ics_local(nom) is None
    en_tant_que("adm1").post("/admin/salle/A1/edit", {"action": "update_infos", "nom_complet": "A", "ical_file": nom})
    if nom.strip() == nom:
        assert db.get_salle("A1")["ical_file"] is None


def test_ics_deja_en_base_ne_fuit_pas(en_tant_que):
    db.update_salle("A1", ical_file="../app.py")
    assert b"Flask" not in en_tant_que("alice").get("/ics/A1.ics").data


def test_ics_filtre_les_titres(en_tant_que, tmp_path, monkeypatch):
    (tmp_path / "A1.ics").write_text(
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nBEGIN:VEVENT\r\nUID:1\r\nDTSTAMP:20260101T000000Z\r\n"
        "DTSTART:20990105T090000Z\r\nDTEND:20990105T100000Z\r\nSUMMARY:TD Reseaux - Dupont (G1)\r\n"
        "DESCRIPTION:prive\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
    monkeypatch.setattr(appli, "DOSSIER_CIBLE", str(tmp_path))
    texte = en_tant_que("alice").get("/ics/A1.ics").get_data(as_text=True)
    assert "TD Reseaux" in texte and "Dupont" not in texte and "prive" not in texte


EXTERNES = ["https://evil.test", "//evil.test", "/\\evil.test", "\\\\evil.test", "javascript:alert(1)",
            "/\t/evil.test", "http:evil.test", "evil.test"]


@pytest.mark.parametrize("cible", EXTERNES)
def test_redirections_externes_refusees(en_tant_que, client, cible):
    assert not appli.is_safe_url(cible)
    c = en_tant_que("alice")
    for url, data in (("/choisir-site", {"site_id": "all"}), ("/annuler/zz", {})):
        assert c.post(url, {**data, "next": cible}).headers["Location"] == "/"
    from urllib.parse import quote
    c2 = client()
    r = c2.post("/login?next=" + quote(cible), {"username": "alice", "password": MDP})
    assert r.headers["Location"] == "/"


def test_redirection_interne_acceptee(client):
    r = client().post("/login?next=/mes-reservations", {"username": "alice", "password": MDP})
    assert r.headers["Location"] == "/mes-reservations"


def test_le_formulaire_de_connexion_conserve_next(client):
    assert 'action="/login?next=/tv"' in client().get("/login?next=/tv").get_data(as_text=True).replace("%2F", "/")


def test_donnees_echappees_dans_le_javascript():
    from conftest import RACINE
    lire = lambda f: open(os.path.join(RACINE, "templates", f), encoding="utf-8").read()
    for f, bruts in {"detail.html": ["</i>${cours.motif}", "</i>${cours.nom_org}"],
                     "base.html": [">${n.titre}", ">${n.message}"],
                     "admin.html": [">${ev.motif}", "${ev.user}", "${ev.summary}"],
                     "reserver.html": ["<span>${p.nom_complet}", "onclick=\"removeParticipant"]}.items():
        for brut in bruts:
            assert brut not in lire(f), (f, brut)


def test_logo_svg_refuse(en_tant_que):
    en_tant_que("root").post("/admin/parametres/logo", {"logo": (io.BytesIO(b"<svg onload='x'/>"), "l.svg")},
                             content_type="multipart/form-data")
    assert not db.get_setting("etablissement_logo")
