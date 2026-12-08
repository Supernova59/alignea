import json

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
