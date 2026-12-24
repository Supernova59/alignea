"""Comparaison A/B/C : onglet « Régions communes »."""
import csv
import random

import pytest
from PySide6.QtWidgets import QLabel

from conftest import jusqu_a
from gui.regions import NOMS, STYLES

# cas construit à la main dans tests/test_regions.py
A, C = "TTTTTGGGGGCCCCC", "AAGGGGGAA"


@pytest.fixture
def trio(app, fenetre, attendre):
    fenetre.definir_sequence("A", ("sa", A))
    fenetre.definir_sequence("B", ("sb", A))
    t = fenetre.ouvrir_trio()
    t.definir_c(("sc", C))
    t.longueur_region = 5
    t.comparer()
    attendre(t)
    attendre(t.page_regions)
    return t


def lignes(page):
    return [[page.table.item(i, j).text() for j in range(6)] for i in range(page.table.rowCount())]


def test_tableau_des_positions(trio):
    assert [trio.onglets.tabText(i) for i in range(trio.onglets.count())] == [
        "Résumé", "A–B", "A–C", "B–C", "Régions communes"]
    assert lignes(trio.page_regions) == [
        [NOMS["ABC"], "5", "6–10", "6–10", "3–7", "GGGGG"],
        [NOMS["AB"], "9", "1–9", "1–9", "—", "TTTTTGGGG"],
        [NOMS["AB"], "9", "7–15", "7–15", "—", "GGGGCCCCC"]]
    assert "1 région(s) commune(s) aux trois, 2 à deux séquences" in trio.page_regions.resume.text()
    trio.page_regions.table.selectRow(1)
    assert "Positions 6–9 en A" in trio.page_regions.detail.text()
    assert "Positions 6–9 en A" in trio.page_regions.table.item(1, 0).toolTip()
    assert NOMS["AB"] == "A et B, segment absent de C"
    assert "5 lettres" in trio.page_regions.resume.toolTip()


def test_ligne_choisie_encadree_et_hachures(app, trio):
    page = trio.page_regions
    avant = len(page.figure.axes[0].collections)
    page.table.selectRow(0)
    app.processEvents()
    assert len(page.figure.axes[0].collections) == avant + 3      # une position dans chaque séquence
    assert len({hachure for _, hachure in STYLES.values()}) == 4


def test_changer_la_longueur(app, trio, attendre):
    page = trio.page_regions
    page.longueur.setValue(9)
    assert jusqu_a(app, lambda: "9 lettres" in page.resume.toolTip())
    attendre(page)
    # à 9 lettres, A et B entières (15) n'ont aucun mot commun avec C
    assert lignes(page) == [[NOMS["AB"], "15", "1–15", "1–15", "—", A]]
    page.longueur.setValue(20)
    assert jusqu_a(app, lambda: "20 lettres" in page.resume.toolTip())
    attendre(page)
    assert lignes(page) == [] and "plus petite" in page.resume.text() and not page.btn_csv.isEnabled()
    trio.comparer()                                           # la longueur choisie est gardée
    attendre(trio)
    assert trio.page_regions.longueur.value() == 20


def test_export_csv(trio, tmp_path, monkeypatch):
    sortie = tmp_path / "r.csv"
    monkeypatch.setattr("gui.exports.QFileDialog.getSaveFileName", lambda *a: (str(sortie), ""))
    trio.page_regions.btn_csv.click()
    with open(sortie, encoding="utf-8", newline="") as f:
        r = list(csv.reader(f))
    assert r[1] == ["A, B et C", "sa + sb + sc", "5", "6-10", "6-10", "3-7", "GGGGG", ""] and len(r) == 4


def test_unite_de_c(trio):
    assert trio.label_c.text() == "C : sc — 9 pb"
    trio.definir_c(("p", "MKVLW"))
    assert trio.label_c.text() == "C : p — 5 aa"


def test_le_tableau_des_regions_a_de_la_place(app, trio):
    page = trio.page_regions
    trio.onglets.setCurrentWidget(page)
    app.processEvents()
    assert (trio.width(), trio.height()) == (760, 640)
    assert page.table.height() >= 0.45 * page.height()
    textes = [w for w in page.findChildren(QLabel) if w.isVisible()]
    assert sum(w.height() for w in textes) <= 0.2 * page.height()
    assert "mots de 5 lettres" in page.resume.toolTip()          # le critère reste consultable


def test_sequences_trop_longues_pour_etre_alignees(app, fenetre, attendre):
    """12 000 × 12 000 dépasse la limite d'alignement : les régions communes restent possibles."""
    h = random.Random(1)
    x = "".join(h.choice("ACGT") for _ in range(12_000))
    x = x[:5999] + "CC" + x[6001:]            # autour du A inséré : aucune ressemblance ne se prolonge
    fenetre.definir_sequence("A", ("sa", x))
    fenetre.definir_sequence("B", ("sb", x[:6000] + "A" + x[6000:]))
    t = fenetre.ouvrir_trio()
    t.definir_c(("sc", x[3000:]))
    t.comparer()
    attendre(t.page_regions)
    assert [t.onglets.tabText(i) for i in range(t.onglets.count())] == ["Résumé", "Régions communes"]
    assert "trop longues" in t.onglets.widget(0).text() and t.onglets.currentWidget() is t.page_regions
    assert t.btn_go.isEnabled()
    # C = x[3000:], coupé en B par l'insertion après 6000 : 3001-6000 et 6001-12000 de A
    trois = [r for r in t.page_regions.regions if r["categorie"] == "ABC"]
    assert [r["positions"]["A"] for r in trois[:2]] == [[(6001, 12000)], [(3001, 6000)]]


def test_recalcul_en_cours_aucun_resultat_perime(trio, attendre):
    """Le rapport lit `regions` et `longueur_calculee` : ils doivent toujours aller ensemble."""
    page = trio.page_regions
    assert page.regions
    page.longueur.setValue(9)
    page.calculer()                     # le résultat n'est pas encore arrivé
    assert page.longueur_calculee == 9
    assert page.regions == [] and page.table.rowCount() == 0
    attendre(page)
    # le seul mot de 9 lettres de C (C entier) n'est pas dans A, et A = B : une région, A et B en entier
    assert [(r["categorie"], r["positions"]["A"]) for r in page.regions] == [("AB", [(1, 15)])]


def test_calcul_en_echec_aucun_resultat_perime(trio, attendre, monkeypatch):
    def echec(*_):
        raise ValueError("essai")
    monkeypatch.setattr("gui.regions.regions_communes", echec)
    monkeypatch.setattr("gui.regions.executer", lambda _cout, fonction, *args: fonction(*args))
    page = trio.page_regions
    page.calculer()
    attendre(page)
    assert "essai" in page.resume.text()
    assert page.regions == [] and page.table.rowCount() == 0
