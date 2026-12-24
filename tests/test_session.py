import json
from pathlib import Path

import pytest

from core import session
from core.exercice import Exercice, etat, lire_etat
from core.pd import Probleme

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


# ------------------------------------------------ v0.2 : mode pédagogique et régions communes
def test_session_ecrite_par_la_v012():
    sequences, parametres, fenetres = session.lire(
        Path(__file__).parent / "donnees" / "session_v0.1.2.json")
    assert sequences == {"A": ("a", "ACGT"), "B": ("b", "ACCT"), "C": None}
    assert parametres == PARAMETRES and fenetres == {"cours": "Programmation dynamique"}


def _pedagogie():
    e = Exercice(Probleme("AG", "AC", "local"), "débutant", 4)
    e.ecrire((0, 1), 3)
    e.verifier_matrice()
    return etat(e.probleme, "exercice", "matrice", e)


def test_aller_retour_du_mode_pedagogique():
    parametres = {**PARAMETRES, "pedagogie": _pedagogie(), "longueur_region": 7}
    relus = session.depuis_json(session.vers_json(SEQUENCES, parametres, FENETRES))[1]
    assert relus == parametres
    p, vue, partie, e = lire_etat(relus["pedagogie"])
    assert (p, vue, partie) == (Probleme("AG", "AC", "local"), "exercice", "matrice")
    assert e.valeurs == {(0, 1): 3} and (e.niveau, e.graine) == ("débutant", 4)


@pytest.mark.parametrize("parametres, message", [
    ({"longueur_region": 1}, "longueur_region"),
    ({"pedagogie": []}, "programmation dynamique"),
    ({"pedagogie": {**_pedagogie(), "vue": "autre"}}, "programmation dynamique"),
    ({"pedagogie": {**_pedagogie(), "probleme": None}}, "programmation dynamique"),
    ({"pedagogie": {**_pedagogie(), "exercice": {"a": "AC"}}}, "programmation dynamique"),
])
def test_mode_pedagogique_invalide(parametres, message):
    with pytest.raises(ValueError, match=message):
        session.depuis_json(_modifier(parametres=parametres))
