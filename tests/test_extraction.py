"""Extraction d'un morceau. Valeurs attendues comptées à la main sur S."""
import json

import pytest

from alignea_cli import main
from core.extraction import apercu, extraire, lire_position, remarque_type, verifier
from core.liste import Entree, ListeSequences, depuis_session
from core.session import depuis_json, vers_json

S = "AACCGGTTAC"            # 10 lettres


@pytest.mark.parametrize("debut, fin, inverse, nom, attendu", [
    (1, 1, False, "s_1-1", "A"), (10, 10, False, "s_10-10", "C"), (5, 5, False, "s_5-5", "G"),
    (1, 10, False, "s_1-10", S), (3, 6, False, "s_3-6", "CCGG"), (8, 10, False, "s_8-10", "TAC"),
    (1, 1, True, "s_1-1_rc", "T"), (8, 10, True, "s_8-10_rc", "GTA"), (1, 10, True, "s_1-10_rc", "GTAACCGGTT"),
])
def test_extraire(debut, fin, inverse, nom, attendu):
    e = extraire("s", S, debut, fin, inverse)
    assert e.paire == (nom, attendu)
    assert f"morceau de s, positions {debut} à {fin}" in e.origine and ("inverse" in e.origine) == inverse


def test_la_casse_et_l_original_sont_gardes():
    source = Entree("s", "aaCCggTT")
    assert extraire(source.nom, source.sequence, 2, 5).sequence == "aCCg" and source.paire == ("s", "aaCCggTT")
    assert extraire("s", "aaCCggTT", 2, 5, True).sequence == "cGGt"


@pytest.mark.parametrize("debut, fin, inverse, morceaux", [
    (0, 5, False, ["début 0", "première position est 1"]), (-3, 5, False, ["début -3"]),
    (2, 11, False, ["fin 11", "s'arrête à 10"]), (11, 12, False, ["début 11", "s'arrête à 10"]),
    (6, 3, False, ["début (6) est après la fin (3)", "complément inverse"]),
])
def test_positions_impossibles_expliquees(debut, fin, inverse, morceaux):
    with pytest.raises(ValueError) as e:
        extraire("s", S, debut, fin, inverse)
    assert all(m in str(e.value) for m in morceaux)


def test_proteine():
    assert extraire("p", "MKVLW", 2, 4).paire == ("p_2-4", "KVL")
    with pytest.raises(ValueError, match="que pour l'ADN"):
        verifier("MKVLW", 2, 4, True)
    with pytest.raises(ValueError) as e:
        verifier("MKVLW", 4, 2)
    assert "inverse" not in str(e.value)
    assert "traité comme de l'ADN" in remarque_type("MKGATW", "GAT") and not remarque_type("MKGATW", "KGA")
    assert not remarque_type(S, "GG")


def test_lire_position():
    assert lire_position(" 1 200 ", "début") == 1200 and lire_position("-4", "fin") == -4
    for texte, attendu in (("", "indique"), ("12a", "« 12a »"), ("1.5", "entier"), ("1,5", "entier"), ("²", "entier")):
        with pytest.raises(ValueError, match=attendu):
            lire_position(texte, "la fin")


def test_apercu():
    assert apercu("ACGT") == "ACGT" and apercu("A" * 40) == "A" * 40
    assert apercu("A" * 20 + "G" + "C" * 20) == "A" * 20 + " … " + "C" * 20


def test_noms_en_double():
    liste = ListeSequences()
    liste.ajouter([Entree("s", S)])
    un = liste.ajouter([extraire("s", S, 1, 4)])
    assert [e.nom for e in un.nouvelles] == ["s_1-4"]
    assert liste.ajouter([extraire("s", S, 1, 4)]).nouvelles == []         # le même morceau, déjà dans la liste
    autre = liste.ajouter([extraire("s", "TTTTTT", 1, 4)])                 # même nom, autres lettres
    assert [e.paire for e in autre.nouvelles] == [("s_1-4_2", "TTTT")] and len(liste) == 3


def test_un_morceau_se_retrouve_dans_une_session():
    liste = ListeSequences()
    source, = liste.ajouter([Entree("s", S)]).nouvelles
    morceau, = liste.ajouter([extraire("s", S, 8, 10, True)]).nouvelles
    liste.definir("A", source)
    liste.definir("B", morceau)
    texte = vers_json({r: e.paire if e else None for r, e in liste.roles.items()}, {"liste": liste.vers_dict()}, {})
    assert json.loads(texte)["version"] == 1
    relue = depuis_session(*depuis_json(texte)[:2])
    assert [(e.nom, e.sequence, e.origine) for e in relue.entrees] == [
        ("s", S, ""), ("s_8-10_rc", "GTA", "morceau de s, positions 8 à 10, complément inverse")]
    assert relue.roles["B"] is relue.entrees[1]


# ---------------------------------------------------------------- ligne de commande
@pytest.fixture
def fichier(tmp_path):
    chemin = tmp_path / "f.fasta"
    chemin.write_text(f">s\n{S}\n>t\n{'ACGT' * 40}\n")
    return str(chemin)


def test_commande(fichier, capsys, tmp_path):
    assert main(["extraire", fichier, "--debut", "8", "--fin", "10", "--inverse"]) == 0
    sorties = capsys.readouterr()
    assert sorties.out == ">s_8-10_rc\nGTA\n" and "seule s est utilisée" in sorties.err
    assert main(["extraire", fichier, "--nom", "t", "--debut", "1", "--fin", "61"]) == 0
    sorties = capsys.readouterr()
    assert sorties.out == ">t_1-61\n" + "ACGT" * 15 + "\nA\n" and not sorties.err
    sortie = tmp_path / "m.fasta"
    assert main(["extraire", fichier, "--nom", "s", "--debut", "1", "--fin", "1", "--out", str(sortie)]) == 0
    assert sortie.read_text() == ">s_1-1\nA\n" and "s_1-1, 1 pb" in capsys.readouterr().out


def test_commande_refusee(fichier, capsys):
    assert main(["extraire", fichier, "--nom", "s", "--debut", "3", "--fin", "11"]) == 1
    sorties = capsys.readouterr()
    assert not sorties.out and "s'arrête à 10" in sorties.err
