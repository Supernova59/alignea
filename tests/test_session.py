import json
from pathlib import Path

import pytest

from core import session

SEQUENCES = {"A": ("é1", "ACGT"), "B": ("b", "MKV"), "C": None}
PARAMETRES = {"mode": "local", "match": 1.0, "mismatch": -1.5, "ouverture": -2.0,
              "extension": -1.0, "fenetre": 11, "seuil": 6, "complement_inverse": True}
FENETRES = {"outils": "Hydropathie", "trio": None}


def _modifier(**champs):
    d = json.loads(session.vers_json(SEQUENCES, PARAMETRES, FENETRES))
    d.update(champs)
    return json.dumps(d)


def test_aller_retour(tmp_path):
    f = tmp_path / "s.json"
    f.write_text(session.vers_json(SEQUENCES, PARAMETRES, FENETRES), encoding="utf-8")
    assert session.lire(f) == (SEQUENCES, PARAMETRES, FENETRES)


def test_fichier_versionne_et_sans_donnee_personnelle():
    d = json.loads(session.vers_json(SEQUENCES, PARAMETRES, FENETRES))
    assert (d["format"], d["version"]) == ("alignea-session", 1)
    assert set(d) == {"format", "version", "application", "sequences", "parametres", "fenetres"}


def test_session_partielle():
    sequences, parametres, fenetres = session.depuis_json(
        '{"format": "alignea-session", "version": 1, "inconnu": 3}')
    assert sequences == {"A": None, "B": None, "C": None}
    assert parametres == {} and fenetres == {}


@pytest.mark.parametrize("texte, message", [
    ("pas du json", "JSON"),
    ("[]", "pas une session"),
    ('{"format": "autre"}', "pas une session"),
    (_modifier(version=2), "plus récent"),
    (_modifier(version="1"), "version"),
    (_modifier(sequences=[]), "structure"),
    (_modifier(sequences={"A": {"id": "x", "sequence": 3}}), "séquence A"),
    (_modifier(sequences={"A": {"id": "x", "sequence": ""}}), "séquence A"),
    (_modifier(parametres={"mode": "xyz"}), "mode"),
    (_modifier(parametres={"match": "1"}), "match"),
    (_modifier(parametres={"match": float("nan")}), "match"),
    (_modifier(parametres={"fenetre": 0}), "fenetre"),
    (_modifier(parametres={"seuil": True}), "seuil"),
    (_modifier(parametres={"complement_inverse": 1}), "complement_inverse"),
    (_modifier(fenetres={"outils": 3}), "outils"),
])
def test_contenu_invalide(texte, message):
    with pytest.raises(ValueError, match=message):
        session.depuis_json(texte)


def test_fichier_binaire_ou_trop_gros(tmp_path):
    f = tmp_path / "s.json"
    f.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(ValueError, match="JSON"):
        session.lire(f)
    with pytest.raises(ValueError, match="volumineux"):
        session.lire(f, taille_max=1)


# ------------------------------------------------ v0.2 : programmation dynamique et régions communes
def test_session_ecrite_par_la_v012():
    sequences, parametres, fenetres = session.lire(
        Path(__file__).parent / "donnees" / "session_v0.1.2.json")
    assert sequences == {"A": ("a", "ACGT"), "B": ("b", "ACCT"), "C": None}
    assert parametres == PARAMETRES and fenetres == {"cours": "Programmation dynamique"}


PROBLEME = {"a": "AG", "b": "AC", "mode": "local", "match": 1, "mismatch": -1, "indel": -1}


def test_aller_retour_de_la_programmation_dynamique():
    parametres = {**PARAMETRES, "programmation_dynamique": PROBLEME, "longueur_region": 7}
    assert session.depuis_json(session.vers_json(SEQUENCES, parametres, FENETRES))[1] == parametres


def test_session_contenant_un_exercice():
    """Écrite par un exe d'essai de la v0.2, qui avait un mode exercice : il est ignoré."""
    chemin = Path(__file__).parent / "donnees" / "session_exercice.json"
    sequences, parametres, fenetres = session.lire(chemin)
    assert sequences["A"] == ("a", "ACGTT") and fenetres == {"cours": "Programmation dynamique"}
    assert "pedagogie" not in parametres and parametres["programmation_dynamique"] == PROBLEME
    assert "exercice" not in session.vers_json(sequences, parametres, fenetres)
    # même un exercice abîmé n'empêche pas d'ouvrir la session
    for ancien in ([], {"vue": "?"}, {"probleme": PROBLEME, "exercice": {"valeurs": 3}}):
        assert session.depuis_json(_modifier(parametres={"mode": "local", "pedagogie": ancien}))[1]["mode"] == "local"


@pytest.mark.parametrize("parametres, message", [
    ({"longueur_region": 1}, "longueur_region"),
    ({"programmation_dynamique": []}, "programmation dynamique"),
    ({"programmation_dynamique": {**PROBLEME, "mode": "autre"}}, "programmation dynamique"),
    ({"programmation_dynamique": {**PROBLEME, "a": "A" * 41}}, "programmation dynamique"),
])
def test_parametres_v02_invalides(parametres, message):
    with pytest.raises(ValueError, match=message):
        session.depuis_json(_modifier(parametres=parametres))


def test_session_trop_grosse_pour_etre_rouverte(tmp_path):
    f = tmp_path / "s.json"
    with pytest.raises(ValueError, match="trop volumineuse"):
        session.ecrire(f, "é" * 10, taille_max=19)
    assert not f.exists()
    session.ecrire(f, "é" * 10, taille_max=20)
    assert f.read_text(encoding="utf-8") == "é" * 10
