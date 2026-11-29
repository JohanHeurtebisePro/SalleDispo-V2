import os
import subprocess
import sys

import pytest

import app as appli
from conftest import RACINE, BASE


def _importer(tmp_path, cle):
    env = {**os.environ, "SALLEDISPO_DB": str(tmp_path / "x.db")}
    env.pop("FLASK_SECRET_KEY", None)
    if cle is not None:
        env["FLASK_SECRET_KEY"] = cle
    return subprocess.run([sys.executable, "-W", "ignore", "-c", "import app"], cwd=RACINE, env=env, capture_output=True, text=True)


@pytest.mark.parametrize("cle", [None, "", "   ", "cle_par_defaut_dev_a_changer_en_prod"])
def test_refuse_de_demarrer_sans_cle(tmp_path, cle):
    r = _importer(tmp_path, cle)
    assert r.returncode != 0 and "FLASK_SECRET_KEY" in r.stderr


def test_demarre_avec_cle(tmp_path):
    assert _importer(tmp_path, "x" * 40).returncode == 0


def test_chiffrement_ics_refuse_sans_cle(monkeypatch):
    import ics_crypto
    jeton = ics_crypto.encrypt_url("https://ent.exemple.test/a.ics")
    assert jeton.startswith("ENC:") and ics_crypto.decrypt_url(jeton) == "https://ent.exemple.test/a.ics"
    monkeypatch.delenv("FLASK_SECRET_KEY")
    with pytest.raises(RuntimeError):
        ics_crypto.encrypt_url("https://ent.exemple.test/a.ics")


def test_smtp_vide_ne_bloque_pas(tmp_path):
    env = {**os.environ, "SMTP_PORT": "", "SMTP_TLS": "", "EMAIL_ENABLED": ""}
    r = subprocess.run([sys.executable, "-c", "import email_service as e; assert e.SMTP_PORT == 587 and not e.EMAIL_ENABLED"],
                       cwd=RACINE, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_cookie_de_session(client):
    r = client().get("/login")
    cookie = r.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Secure" in cookie


def test_en_tetes(client):
    r = client().get("/login")
    csp = r.headers["Content-Security-Policy"]
    assert "cdn.jsdelivr.net" in csp and "frame-ancestors 'none'" in csp
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "Strict-Transport-Security" in r.headers


def test_http_local_sans_redirection_ni_hsts():
    r = appli.app.test_client().get("/login", base_url="http://127.0.0.1:5001")
    assert r.status_code == 200 and "Strict-Transport-Security" not in r.headers


def test_debug_desactive():
    assert appli.app.debug is False
