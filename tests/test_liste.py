"""Liste des séquences (core/liste.py) : doublons, noms répétés, rôles, retrait, fichiers abîmés, sessions."""
import json
import time
from pathlib import Path

import pytest

from core import liste as module
from core import session
from core.liste import Entree, ListeSequences, depuis_session, lire_fichier, lire_fichiers, preparer

DONNEES = Path(__file__).parent / "donnees"


def remplir(*paires):
    liste = ListeSequences()
    return liste, liste.ajouter(preparer(paires)[0])


def noms(liste):
    return [e.nom for e in liste.entrees]


# ------------------------------------------------ doublons et noms
def test_meme_nom_meme_sequence_pas_de_doublon():
    liste, _ = remplir(("x", "ACGT"), ("y", "ACGT"))
    bilan = liste.ajouter(preparer([("x", "acgt"), ("z", "GG")])[0])
    assert noms(liste) == ["x", "y", "z"]                   # même séquence sous un autre nom : gardée
    assert [e.nom for e in bilan.entrees] == ["x", "z"] and [e.nom for e in bilan.nouvelles] == ["z"]
    assert bilan.renommees == []


def test_meme_nom_sequence_differente_les_deux_sont_gardees():
    liste, bilan = remplir(("x", "ACGT"), ("x", "ACGA"), ("x", "ACGG"))
    assert noms(liste) == ["x", "x_2", "x_3"] and [e.nom for e in bilan.renommees] == ["x_2", "x_3"]
    assert "Nom d'origine : x" in liste.entrees[1].description
    # relire le même fichier n'ajoute rien, même pour les séquences renommées
    bilan = liste.ajouter(preparer([("x", "ACGG"), ("x", "ACGA"), ("x", "ACGT")])[0])
    assert [e.nom for e in bilan.entrees] == ["x_3", "x_2", "x"] and not bilan.nouvelles and len(liste) == 3


def test_le_nom_choisi_n_est_jamais_deja_pris():
    liste, _ = remplir(("x_2", "AAAA"), ("x", "ACGT"), ("x", "ACGA"), ("x_2", "CCCC"), ("x_3", "GGGG"))
    # le vrai x_3 garde son nom, même placé après : les numéros 2 et 3 sont pris, le second x devient x_4
    assert noms(liste) == ["x_2", "x", "x_4", "x_2_2", "x_3"]


def test_noms_vides_et_types_melanges():
    liste, _ = remplir(("", "ACGTN"), ("p", "MKVLW"), ("", "GGG"))
    assert noms(liste) == ["sans_nom", "p", "sans_nom_2"]
    assert [e.longueur for e in liste.entrees] == ["5 pb", "5 aa", "3 pb"]
    assert [module.TYPES[e.type] for e in liste.entrees] == ["ADN", "protéine", "ADN"]


# ------------------------------------------------ rôles et retrait
def test_roles():
    liste, bilan = remplir(("x", "ACGT"), ("y", "ACGA"))
    x, y = bilan.entrees
    liste.definir("A", x)
    liste.definir("C", x)
    liste.definir("B", y)
    assert liste.roles_de(x) == ["A", "C"] and liste.roles_de(y) == ["B"]
    assert liste.utilisees([x]) == [("A", x), ("C", x)]
    liste.definir("A", None)
    assert liste.roles_de(x) == ["C"]
    with pytest.raises(ValueError, match="rôle"):
        liste.definir("D", x)
    with pytest.raises(ValueError, match="pas dans la liste"):
        liste.definir("A", Entree("x", "ACGT"))


def test_retrait():
    liste, bilan = remplir(("x", "ACGT"), ("x", "ACGA"), ("y", "GG"))
    x, x2, y = bilan.entrees
    liste.definir("A", x)
    liste.definir("B", y)
    liste.retirer([x])
    assert noms(liste) == ["x_2", "y"] and liste.roles == {"A": None, "B": y, "C": None}
    assert liste.trouver("x") is None and liste.trouver("x_2") is x2
    liste.ajouter(preparer([("x", "ACGT")])[0])             # peut revenir, sous son nom
    assert noms(liste) == ["x_2", "y", "x"]


# ------------------------------------------------ fichiers
def ecrire(tmp_path, nom, contenu):
    chemin = tmp_path / nom
    chemin.write_bytes(contenu if isinstance(contenu, bytes) else contenu.encode())
    return str(chemin)


def test_fichier_de_plusieurs_sequences(tmp_path):
    lecture = lire_fichier(ecrire(tmp_path, "m.fasta", ">a un\nACGT\n>b\nMKV\nLW\n"))
    assert [e.paire for e in lecture.entrees] == [("a", "ACGT"), ("b", "MKVLW")] and lecture.erreur is None
    assert lecture.entrees[0].origine == "fichier m.fasta"            # le nom, jamais le chemin


@pytest.mark.parametrize("contenu, message", [
    ("", "aucune séquence trouvée"),
    ("bonjour\nACGT\n", "pas un fichier FASTA"),
    (b"\x89PNG\r\n\xff\xfe\x00", "pas un fichier texte"),
    ("LOCUS       coupe\nORI", "Premature end"),
    (">a\n>b\n", "a (séquence vide)"),
    (">a\nACGT{12}\n", "« { »"),
])
def test_fichier_vide_ou_abime(tmp_path, contenu, message):
    lecture = lire_fichier(ecrire(tmp_path, "x.fasta", contenu))
    assert not lecture.entrees and message in lecture.erreur and "\n" not in lecture.erreur


def test_un_fichier_illisible_n_empeche_pas_les_autres(tmp_path):
    bon = ecrire(tmp_path, "bon.fa", ">a\nACGT\n>vide\n>b\nAC-GT*\n>c\nAC1\n")
    lectures = lire_fichiers([str(tmp_path / "absent.fa"), bon])
    assert lectures[0].erreur and lectures[1].erreur is None
    assert [e.nom for e in lectures[1].entrees] == ["a", "b"]
    assert lectures[1].refusees == [("vide", "séquence vide"), ("c", "caractère inattendu « 1 »")]


def test_dix_mille_sequences(tmp_path):
    # la moitié des noms sont répétés avec une séquence différente : le pire cas pour les noms
    bases = "ACGT"
    sequences = ["".join(bases[(i >> 2 * k) & 3] for k in range(8)) * 20 for i in range(10_000)]
    chemin = ecrire(tmp_path, "g.fa", "".join(f">{'meme' if i % 2 else f's{i}'}\n{s}\n"
                                              for i, s in enumerate(sequences)))
    lecture = lire_fichier(chemin)
    liste = ListeSequences()
    debut = time.perf_counter()
    bilan = liste.ajouter(lecture.entrees)
    liste.ajouter(lire_fichier(chemin).entrees)
    liste.retirer(liste.entrees[:5000])
    assert time.perf_counter() - debut < 2
    assert len(bilan.nouvelles) == 10_000 and len({e.nom for e in bilan.nouvelles}) == 10_000
    assert len(bilan.renommees) == 4_999 and len(liste) == 5_000


# ------------------------------------------------ sessions
def aller_retour(liste):
    sequences = {r: e.paire if e else None for r, e in liste.roles.items()}
    texte = session.vers_json(sequences, {"liste": liste.vers_dict()}, {})
    return depuis_session(*session.depuis_json(texte)[:2])


def test_session_garde_la_liste():
    liste, bilan = remplir(("x", "ACGT"), ("x", "ACGA"), ("y", "MKV"))
    x, x2, y = bilan.entrees
    liste.definir("A", x2)
    liste.definir("C", x2)
    liste.retirer([x])
    relue = aller_retour(liste)
    assert relue.vers_dict() == liste.vers_dict()           # « x_2 » garde son nom même si « x » est parti
    assert relue.roles["A"] is relue.roles["C"] is relue.entrees[0] and relue.roles["B"] is None


@pytest.mark.parametrize("version", ["0.1.2", "0.1.3", "0.2.0"])
def test_sessions_des_anciennes_versions(version):
    sequences, parametres, _ = session.lire(DONNEES / f"session_v{version}.json")
    liste = depuis_session(sequences, parametres)
    attendu = {"0.1.2": [("a", "ACGT"), ("b", "ACCT")]}.get(
        version, [("seq1", "ACGTACGTTT"), ("seq1_2", "ACGTACGAAA"), ("seq3", "MKVLW")])
    assert [e.paire for e in liste.entrees] == attendu
    assert [liste.roles[r] for r in "ABC"] == (liste.entrees + [None])[:3]


@pytest.mark.parametrize("d", [
    [], {}, {"sequences": 3}, {"sequences": [{"nom": "x"}]}, {"sequences": [{"nom": "x", "sequence": ""}]},
    {"sequences": [{"nom": "x", "sequence": "A", "origine": 3}]},
    {"sequences": [], "roles": {"A": 0}}, {"sequences": [], "roles": []},
    {"sequences": [{"nom": "x", "sequence": "A"}], "roles": {"D": 0}},
    {"sequences": [{"nom": "x", "sequence": "A"}], "roles": {"A": True}},
    {"sequences": [{"nom": "x", "sequence": "A"}], "roles": {"A": -1}},
])
def test_session_au_contenu_invalide(d):
    texte = json.dumps({"format": "alignea-session", "version": 1, "parametres": {"liste": d}})
    with pytest.raises(ValueError, match="liste des séquences"):
        session.depuis_json(texte)


def test_session_avec_un_doublon_ajoute_a_la_main():
    x = {"nom": "x", "sequence": "ACGT"}
    liste = depuis_session({}, {"liste": {"sequences": [x, x, {"nom": "y", "sequence": "GG"}], "roles": {"B": 2}}})
    assert noms(liste) == ["x", "y"] and liste.roles["B"].nom == "y"


# ------------------------------------------------ noms réservés par le même import
def par_sequence(liste):
    return {e.sequence: e.nom for e in liste.entrees}


@pytest.mark.parametrize("place", [0, 1, 2])
def test_un_nom_du_meme_import_n_est_jamais_attribue_a_une_autre(place):
    paires = [("x", "ACGT"), ("x", "GGGG")]
    paires.insert(place, ("x_2", "TTTT"))
    liste, bilan = remplir(*paires)
    assert par_sequence(liste) == {"ACGT": "x", "GGGG": "x_3", "TTTT": "x_2"}
    assert [e.sequence for e in bilan.renommees] == ["GGGG"]
    liste.ajouter(preparer(paires)[0])                      # relire le fichier n'ajoute rien
    assert len(liste) == 3


def test_noms_reserves_en_chaine_et_face_a_la_liste():
    liste, _ = remplir(("x", "ACGT"), ("x", "GGGG"), ("x_3", "CCCC"), ("x_2", "TTTT"), ("x_2", "AAAA"), ("x_2_2", "CGCG"))
    assert par_sequence(liste) == {"ACGT": "x", "GGGG": "x_4", "CCCC": "x_3", "TTTT": "x_2", "AAAA": "x_2_3",
                                   "CGCG": "x_2_2"}
    liste, _ = remplir(("x", "ACGT"))
    liste.ajouter(preparer([("x", "GGGG"), ("x_2", "TTTT")])[0])        # x était déjà dans la liste
    assert par_sequence(liste) == {"ACGT": "x", "GGGG": "x_3", "TTTT": "x_2"}


def test_nom_d_une_sequence_ignoree_ou_d_un_autre_fichier_du_meme_import():
    liste = ListeSequences()
    liste.ajouter(preparer([("x", "ACGT"), ("x", "GGGG")])[0], reserves=["x_2"])
    assert noms(liste) == ["x", "x_3"]


def test_session_garde_les_noms_reserves():
    liste, bilan = remplir(("x", "ACGT"), ("x", "GGGG"), ("x_2", "TTTT"))
    for role, e in zip("ABC", bilan.entrees):
        liste.definir(role, e)
    relue = aller_retour(liste)
    assert relue.vers_dict() == liste.vers_dict() and [relue.roles[r].nom for r in "ABC"] == ["x", "x_3", "x_2"]


@pytest.mark.parametrize("avec_liste", [False, True])
def test_session_dont_deux_sequences_ont_le_meme_nom(avec_liste):
    """Avant la v0.3, A et B pouvaient porter le même nom."""
    sequences = {"A": ("x", "ACGT"), "B": ("x", "GGGG"), "C": ("x_2", "TTTT")}
    d = {"sequences": [{"nom": n, "sequence": s} for n, s in sequences.values()], "roles": {"A": 0, "B": 1, "C": 2}}
    liste = depuis_session(sequences, {"liste": d} if avec_liste else {})
    assert {r: liste.roles[r].paire for r in "ABC"} == {"A": ("x", "ACGT"), "B": ("x_3", "GGGG"), "C": ("x_2", "TTTT")}
