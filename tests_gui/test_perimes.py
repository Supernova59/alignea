"""Résultats restés à l'écran après un changement de A, B ou C : signalés, jamais effacés."""
import pytest
from PySide6.QtWidgets import QComboBox, QPushButton, QSpinBox, QStyle, QStyleOptionComboBox

from conftest import jusqu_a

S = {"sa": "ACGTACGTAC", "sb": "ACGTTCGTAC", "sc": "ACGAACGTAC", "autre": "GGGTACGTAC"}


@pytest.fixture
def abc(fenetre):
    for role, nom in zip("ABC", S):
        fenetre.definir_sequence(role, (nom, S[nom]))
    return fenetre


def poser(fenetre, role, nom):
    fenetre.definir_sequence(role, (nom, S[nom]))


# ------------------------------------------------ fenêtre principale
def test_fenetre_principale(abc, attendre):
    f = abc
    assert not f.perime.isVisible()
    f.tracer()
    attendre(f)
    f.lancer_alignement()
    attendre(f)
    assert not f.perime.isVisible()
    texte = f.sortie.toPlainText()
    poser(f, "A", "autre")
    assert f.perime.isVisible() and f.sortie.toPlainText() == texte and f.figure.axes
    for morceau in ("dotplot", "alignement", "sa", "sb", "elance"):
        assert morceau in f.perime.text()
    poser(f, "C", "autre")                                  # C ne sert pas ici
    poser(f, "A", "sa")
    assert not f.perime.isVisible()
    poser(f, "B", "autre")
    f.lancer_alignement()                                   # seul l'alignement est refait
    attendre(f)
    assert f.perime.isVisible() and "dotplot" in f.perime.text() and "alignement" not in f.perime.text()
    f.tracer()
    attendre(f)
    assert not f.perime.isVisible()
    f.definir_role("B", None)
    assert f.perime.isVisible()


def test_changement_pendant_le_calcul(abc, attendre):
    abc.lancer_alignement()
    poser(abc, "A", "autre")
    attendre(abc)
    assert abc.perime.isVisible() and "A : sa" in abc.sortie.toPlainText()


def test_exports_de_la_fenetre_principale(abc, attendre, tmp_path, monkeypatch):
    long = "un_nom_tres_long_qui_ne_doit_pas_etre_raccourci_dans_les_exports"
    abc.definir_sequence("A", (long, S["sa"]))
    abc.tracer()
    attendre(abc)
    abc.lancer_alignement()
    attendre(abc)
    poser(abc, "A", "autre")
    poser(abc, "B", "autre")
    for exporter in (abc.exporter_texte, abc.exporter_fasta, abc.exporter_alignement_csv, abc.exporter_rapport):
        chemin = tmp_path / exporter.__name__
        monkeypatch.setattr("gui.exports.choisir_sortie", lambda *a, c=chemin: str(c))
        exporter()
        contenu = chemin.read_text(encoding="utf-8")
        assert long in contenu and "sb" in contenu and "autre" not in contenu, exporter.__name__


# ------------------------------------------------ comparaison A/B/C
def test_comparaison(app, abc, attendre, tmp_path, monkeypatch):
    t = abc.ouvrir_trio()
    poser(abc, "C", "autre")
    assert not t.perime.isVisible()                         # aucun résultat affiché
    poser(abc, "C", "sc")
    t.comparer()
    attendre(t)
    attendre(t.page_regions)
    assert not t.perime.isVisible() and t.onglets.count() == 5
    for role, ancien in zip("ABC", S):
        poser(abc, role, "autre")
        assert t.perime.isVisible() and t.onglets.count() == 5, role
        assert all(nom in t.perime.text() for nom in ("sa", "sb", "sc", "elance"))
        poser(abc, role, ancien)
        assert not t.perime.isVisible(), role
    poser(abc, "B", "autre")
    chemin = tmp_path / "t.csv"
    monkeypatch.setattr("gui.exports.choisir_sortie", lambda *a: str(chemin))
    next(b for b in t.onglets.widget(0).findChildren(QPushButton) if "CSV" in b.text()).click()
    assert "sb" in chemin.read_text(encoding="utf-8") and "autre" not in chemin.read_text(encoding="utf-8")
    t.comparer()
    assert not t.perime.isVisible()                         # les anciens résultats ne sont plus affichés
    attendre(t)
    attendre(t.page_regions)
    assert not t.perime.isVisible()


def test_comparaison_changee_pendant_le_calcul(abc, attendre):
    t = abc.ouvrir_trio()
    t.comparer()
    poser(abc, "C", "autre")
    attendre(t)
    attendre(t.page_regions)
    assert t.perime.isVisible()


# ------------------------------------------------ phylogénie
def test_phylogenie(abc, attendre, tmp_path, monkeypatch):
    page = abc.ouvrir_analyse("phylogenie")._page_phylo
    page.construire()
    attendre(page)
    newick = page.newick
    assert newick and not page.perime.isVisible()
    poser(abc, "C", "autre")
    assert page.perime.isVisible() and page.newick == newick and page.figure.axes
    assert all(nom in page.perime.text() for nom in ("sa", "sb", "sc", "elance"))
    chemin = tmp_path / "a.nwk"
    monkeypatch.setattr("gui.phylo.QFileDialog.getSaveFileName", lambda *a: (str(chemin), ""))
    page.exporter()
    assert "sc:" in chemin.read_text() and "autre" not in chemin.read_text()
    poser(abc, "C", "sc")
    assert not page.perime.isVisible()
    poser(abc, "A", "autre")
    page.construire()
    attendre(page)
    assert not page.perime.isVisible() and "autre:" in page.newick


def test_phylogenie_de_la_selection(abc, attendre):
    page = abc.ouvrir_analyse("phylogenie")._page_phylo
    page.source.setCurrentIndex(2)
    abc.panneau.vue.selectAll()
    page.construire()
    attendre(page)
    assert page.newick and not page.perime.isVisible()
    abc.panneau.choisir(abc.liste.entrees[0])
    assert page.perime.isVisible()
    abc.panneau.vue.selectAll()
    assert not page.perime.isVisible()


# ------------------------------------------------ noms d'un même import, menu des ORF
def test_import_de_plusieurs_fichiers_aux_noms_proches(app, fenetre, tmp_path):
    un, deux = tmp_path / "1.fa", tmp_path / "2.fa"
    un.write_text(">x\nACGT\n>x\nGGGG\n")
    deux.write_text(">x_2\nTTTT\n>x_3\n\n")                 # x_3 est vide, donc ignorée : son nom reste pris
    fenetre.importer([str(un), str(deux)])
    assert jusqu_a(app, lambda: fenetre.imports.tache is None, 30)
    assert [e.paire for e in fenetre.liste.entrees] == [("x", "ACGT"), ("x_4", "GGGG"), ("x_2", "TTTT")]


def test_le_menu_des_proteines_montre_l_orf_en_entier(app, fenetre):
    outils = fenetre.ouvrir_analyse("orf")
    page = outils.onglets.currentWidget()
    menu = next(c for c in page.findChildren(QComboBox) if c.accessibleName().startswith("Protéine"))
    chercher = next(b for b in page.findChildren(QPushButton) if b.text() == "Chercher les ORF")
    ajouter = next(b for b in page.findChildren(QPushButton) if b.text().startswith("Ajouter la"))
    page.findChild(QSpinBox).setValue(2)

    def place():
        app.processEvents()
        option = QStyleOptionComboBox()
        menu.initStyleOption(option)
        return menu.style().subControlRect(QStyle.CC_ComboBox, option, QStyle.SC_ComboBoxEditField, menu).width()
    for decalage in (0, 1000, 100_000):                     # positions de plus en plus longues à écrire
        fenetre.definir_sequence("A", (f"gene{decalage}", "C" * decalage + "ATGAAAGTTTAA"))
        chercher.click()
        assert menu.count() == 1 and menu.currentText().startswith(f"ORF {decalage + 1}–{decalage + 12}, cadre")
        assert place() >= menu.fontMetrics().horizontalAdvance(menu.currentText()), decalage
        ajouter.click()
        assert place() >= menu.fontMetrics().horizontalAdvance(menu.currentText()), decalage
