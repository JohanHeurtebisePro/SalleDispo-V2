import app as appli
from limiteur import Limiteur
from conftest import BASE


def test_blocage_apres_cinq_echecs(client):
    c = client()
    codes = [c.connexion("alice", "faux").status_code for _ in range(5)]
    assert codes == [200, 200, 200, 200, 429]
    assert c.connexion("alice").status_code == 429            # même le bon mot de passe
    assert client("100.64.0.2").connexion("alice").status_code == 302   # une autre IP n'est pas bloquée


def test_se_connecter_a_son_compte_ne_remet_pas_a_zero(client):
    codes = []
    for i in range(8):
        codes.append(client().connexion("root", "faux").status_code)
        if i % 4 == 3:
            client().connexion("alice")
    assert 429 in codes


def test_blocage_par_compte_meme_en_changeant_d_ip(client):
    codes = [client(f"100.64.2.{i}").connexion("root", "faux").status_code for i in range(16)]
    assert codes[13] == 200 and codes[14] == 429 and codes[15] == 429


def test_succes_efface_ses_propres_echecs(client):
    c = client()
    for _ in range(4):
        c.connexion("alice", "faux")
    assert c.connexion("alice").status_code == 302
    assert client().connexion("alice", "faux").status_code == 200


def _ip_vue(entetes, pair):
    vu = {}
    def lire(environ, start_response):
        vu.update(ip=environ["REMOTE_ADDR"], schema=environ["wsgi.url_scheme"], hote=environ["HTTP_HOST"])
        start_response("200 OK", [])
        return [b""]
    from werkzeug.test import EnvironBuilder, run_wsgi_app
    env = EnvironBuilder(path="/", base_url="http://pc.reseau.ts.net", headers=entetes,
                         environ_base={"REMOTE_ADDR": pair}).get_environ()
    run_wsgi_app(appli.ProxyLocal(lire), env)
    return vu


def test_proxy_local_accepte():
    assert _ip_vue({"X-Forwarded-For": "100.70.1.2", "X-Forwarded-Proto": "https"}, "127.0.0.1") == {
        "ip": "100.70.1.2", "schema": "https", "hote": "pc.reseau.ts.net"}


def test_seule_la_derniere_valeur_compte():
    assert _ip_vue({"X-Forwarded-For": "6.6.6.6, 100.70.1.2"}, "127.0.0.1")["ip"] == "100.70.1.2"


def test_en_tetes_ignores_hors_boucle_locale():
    vu = _ip_vue({"X-Forwarded-For": "6.6.6.6", "X-Forwarded-Proto": "https", "X-Real-IP": "7.7.7.7"}, "192.168.1.20")
    assert vu["ip"] == "192.168.1.20" and vu["schema"] == "http"


def test_hote_non_remplacable():
    assert _ip_vue({"X-Forwarded-Host": "evil.test"}, "127.0.0.1")["hote"] == "pc.reseau.ts.net"


def test_x_forwarded_for_falsifie_ne_contourne_pas_le_blocage(client):
    # Serve écrase l'en-tête ; même s'il l'ajoutait, seule la dernière valeur compte.
    codes = [client(f"6.6.6.{i}, 100.64.0.1").connexion("alice", "faux").status_code for i in range(6)]
    assert codes[-1] == 429


def test_duree_croissante_puis_expiration():
    t = [0.0]
    lim = Limiteur(horloge=lambda: t[0])
    def bloquer():
        return [lim.echec("ip", "u")[0] for _ in range(5)][-1]
    assert bloquer() == 300 and lim.attente("ip", "x") == 300
    t[0] += 301
    assert lim.attente("ip", "x") == 0
    assert bloquer() == 600
    t[0] += 10_000
    assert bloquer() == 300
    t[0] += 10_000
    lim._purger(t[0])
    assert not lim._echecs and not lim._blocages
