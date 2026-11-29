"""
Les tests n'utilisent jamais la vraie base ni les vrais fichiers .env :
tout est fixé AVANT l'import de l'application.
"""
import os
import re
import sys
import tempfile

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TMP = tempfile.TemporaryDirectory(prefix="salledispo-tests-")

os.environ.update(
    SALLEDISPO_LOAD_ENV="0",
    SALLEDISPO_DB=os.path.join(_TMP.name, "test.db"),
    FLASK_SECRET_KEY="cle-de-test-uniquement-0123456789abcdef",
    EMAIL_ENABLED="false",
    COOKIE_SECURE="true",
    APP_BASE_URL="https://salles.exemple.test",
)
for _nom in ("ENT_AUTH_MODE", "ENT_SESSION_COOKIE", "ENT_API_TOKEN", "ICS_SUMMARY_MODE", "LOG_PROXY"):
    os.environ.pop(_nom, None)
sys.path.insert(0, RACINE)

import app as appli  # noqa: E402
import database as db  # noqa: E402

assert db.DB_PATH.startswith(_TMP.name), "les tests ne doivent jamais toucher la vraie base"

MDP = "motdepasse-test1"
BASE = "https://salles.exemple.test"


class Client:
    """Client HTTPS qui gère le jeton CSRF comme un navigateur."""

    def __init__(self, ip="100.64.0.1"):
        self.c = appli.app.test_client()
        self.ip = ip

    def _kw(self, kw):
        kw.setdefault("base_url", BASE)
        entetes = dict(kw.pop("headers", {}) or {})
        entetes.setdefault("X-Forwarded-For", self.ip)
        entetes.setdefault("X-Forwarded-Proto", "https")
        entetes.setdefault("Referer", BASE + "/")
        kw["headers"] = entetes
        return kw

    def get(self, url, **kw):
        return self.c.get(url, **self._kw(kw))

    def jeton(self):
        for page in ("/login", "/profil", "/changer-mon-mot-de-passe"):
            m = re.search(r'name="csrf_token" value="([^"]+)"', self.get(page).get_data(as_text=True))
            if m:
                return m.group(1)
        raise AssertionError("jeton CSRF introuvable")

    def post(self, url, data=None, csrf=True, **kw):
        kw = self._kw(kw)
        if csrf:
            kw["headers"]["X-CSRFToken"] = self.jeton()
        return self.c.post(url, data=data or {}, **kw)

    def connexion(self, username, mdp=MDP, **kw):
        return self.post("/login", {"username": username, "password": mdp}, **kw)


@pytest.fixture(autouse=True)
def donnees(monkeypatch):
    """Base vidée puis remplie avant chaque test."""
    with db.get_conn() as conn:
        conn.execute("PRAGMA foreign_keys=OFF")
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        for t in tables:
            conn.execute(f"DELETE FROM {t}")
    db.init_db()
    appli.limiteur_connexion.reinitialiser()
    appli.limiteur_mdp_oublie.reinitialiser()
    appli._ics_cache.clear()

    s1, s2 = db.create_site("Site 1"), db.create_site("Site 2")
    for u, role, site in (("root", "admin", None), ("adm1", "admin", s1), ("adm2", "admin", s2),
                          ("alice", "etudiant", None), ("bob", "etudiant", None), ("carol", "etudiant", None)):
        assert db.create_user(u, MDP, u.capitalize() + " Nom", f"{u}@exemple.test",
                              numero_etudiant=f"N-{u}", role=role, site_id=site)
    for nom, site in (("A1", s1), ("B1", s2)):
        db.create_salle(nom, f"Salle {nom}", "20")
        db.assign_salle_to_site(nom, site)
    for rid, salle in (("ra", "A1"), ("rb", "B1")):
        db.add_reservation(rid, salle, "bob", "motif-secret", "2099-01-05T10:00:00+01:00",
                           "2099-01-05T12:00:00+01:00", "2026-01-01T00:00:00+01:00", nb_personnes=2)
    return {"s1": s1, "s2": s2}


@pytest.fixture
def client():
    return Client


@pytest.fixture
def en_tant_que():
    def _f(username, ip="100.64.0.1"):
        c = Client(ip)
        assert c.connexion(username).status_code == 302
        return c
    return _f
