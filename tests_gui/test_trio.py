"""Comparaison A/B/C : onglet « Régions communes »."""
import csv

import pytest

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
    assert "A 6–10, B 6–10" in trio.page_regions.resume.text()
    assert "Positions 6–9 en A" in trio.page_regions.table.item(1, 0).toolTip()
    assert NOMS["AB"] == "A et B, segment absent de C"
    assert "5 lettres" in trio.page_regions.explication.text()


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
    assert jusqu_a(app, lambda: "9 lettres" in page.explication.text())
    attendre(page)
    # à 9 lettres, A et B entières (15) n'ont aucun mot commun avec C
    assert lignes(page) == [[NOMS["AB"], "15", "1–15", "1–15", "—", A]]
    page.longueur.setValue(20)
    assert jusqu_a(app, lambda: "20 lettres" in page.explication.text())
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
