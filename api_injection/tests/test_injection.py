import pytest

import attaque
from app_securisee import app as app_securisee
from app_vulnerable import app as app_vulnerable

BON = {"login": "admin", "mot_de_passe": "Admin#Queen2026"}
NE_NULL = {"$ne": None}


@pytest.fixture
def vulnerable():
    return app_vulnerable.test_client()


@pytest.fixture
def securisee():
    return app_securisee.test_client()


def poster(client):
    def post(chemin, corps):
        r = client.post(chemin, json=corps)
        return r.status_code, r.get_json() or {}
    return post


# ---------- API vulnérable : l'attaque DOIT réussir ----------
def test_vulnerable_connexion_legitime(vulnerable):
    assert vulnerable.post("/login", json=BON).status_code == 200


def test_vulnerable_mauvais_mot_de_passe(vulnerable):
    assert vulnerable.post("/login", json={**BON, "mot_de_passe": "faux"}).status_code == 401


def test_vulnerable_contournement_mot_de_passe(vulnerable):
    r = vulnerable.post("/login", json={"login": "admin", "mot_de_passe": NE_NULL})
    assert r.status_code == 200 and r.get_json()["role"] == "administrateur"


def test_vulnerable_connexion_sans_compte(vulnerable):
    r = vulnerable.post("/login", json={"login": NE_NULL, "mot_de_passe": NE_NULL})
    assert r.status_code == 200 and r.get_json()["login"] == "admin"


def test_vulnerable_fuite_par_regex(vulnerable):
    ok = vulnerable.post("/login", json={"login": "admin", "mot_de_passe": {"$regex": "^A"}})
    ko = vulnerable.post("/login", json={"login": "admin", "mot_de_passe": {"$regex": "^Z"}})
    assert ok.status_code == 200 and ko.status_code == 401


# ---------- API corrigée : l'attaque DOIT échouer ----------
def test_securisee_connexion_legitime(securisee):
    r = securisee.post("/login", json=BON)
    assert r.status_code == 200 and r.get_json()["login"] == "admin"


def test_securisee_mauvais_mot_de_passe_et_login_inconnu(securisee):
    a = securisee.post("/login", json={**BON, "mot_de_passe": "faux"})
    b = securisee.post("/login", json={"login": "inconnu", "mot_de_passe": "faux"})
    assert a.status_code == b.status_code == 401
    assert a.get_json() == b.get_json()          # pas d'énumération de comptes


@pytest.mark.parametrize("corps", [
    {"login": "admin", "mot_de_passe": NE_NULL},
    {"login": NE_NULL, "mot_de_passe": NE_NULL},
    {"login": "admin", "mot_de_passe": {"$regex": "^A"}},
    {"login": "admin", "mot_de_passe": {"$gt": ""}},
    {"login": "admin", "mot_de_passe": [{"$ne": None}]},
    {"login": {"$where": "1==1"}, "mot_de_passe": "x"},
])
def test_securisee_rejette_les_operateurs(securisee, corps):
    assert securisee.post("/login", json=corps).status_code == 400


@pytest.mark.parametrize("corps", [
    {"login": 123, "mot_de_passe": "x"},
    {"login": "admin", "mot_de_passe": None},
    {"login": "", "mot_de_passe": "x"},
    {"login": "a" * 500, "mot_de_passe": "x"},
    {"login": "admin"},
    ["admin", "x"],
])
def test_securisee_rejette_les_types_invalides(securisee, corps):
    assert securisee.post("/login", json=corps).status_code == 400


def test_securisee_corps_non_json(securisee):
    assert securisee.post("/login", data="pas du json", content_type="text/plain").status_code == 400


# ---------- Le script d'attaque ----------
def test_script_attaque_sur_les_deux_api(vulnerable, securisee):
    avant = attaque.lancer(poster(vulnerable))
    apres = attaque.lancer(poster(securisee))
    assert len(attaque.reussies(avant)) == 3
    assert len(attaque.reussies(apres)) == 0
    assert all(r["verdict"] == "conforme" for r in apres if r["role"] == "normal")
