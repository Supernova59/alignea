"""Écran « Programmation dynamique » : pas à pas et exercice, à la souris et au clavier."""
import sys

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest

from core.pd import GLOBAL, LOCAL, SEMI, Probleme
from gui.matrice import BLEU, CADRE, ORANGE, POINTILLE, ROUGE, SYMBOLE, VERT
from gui.pd import MODES
from conftest import jusqu_a

P = Probleme("AG", "AC")            # matrice posée à la main dans tests/test_exercice.py
MATRICE = [["0", "-1", "-2"], ["-1", "1", "0"], ["-2", "0", "0"]]


def lire(table):
    return [[table.item(i, j).text() for j in range(table.columnCount())] for i in range(table.rowCount())]


def symbole(table, i, j):
    return table.item(i, j).data(SYMBOLE)


def taper(app, table, *textes):
    """Écrit chaque valeur à partir de la case courante ; Entrée passe à la suivante."""
    for texte in textes:
        for touche in texte:
            QTest.keyClicks(app.focusWidget(), touche)
        QTest.keyClick(app.focusWidget(), Qt.Key_Return)
        app.processEvents()


def cliquer(table, i, j):
    QTest.mouseClick(table.viewport(), Qt.LeftButton, pos=table.visualItemRect(table.item(i, j)).center())


# ------------------------------------------------ comprendre
def test_vue_d_ensemble(page):
    page.definir_probleme(P)
    assert lire(page.table) == MATRICE
    assert [symbole(page.table, k, k) for k in range(3)] == ["•"] * 3
    assert page.alignement.toPlainText() == "A  AG\n   | \nB  AC"
    assert page.deroule.texte_chemin.text() == "Un seul chemin optimal"


def test_pas_a_pas_complet(page):
    page.definir_probleme(P)
    d, t = page.deroule, page.table
    d.b_suivant.click()
    assert lire(t) == [["0", "-1", "-2"], ["", "", ""], ["", "", ""]]
    d.b_suivant.click()
    d.b_suivant.click()
    assert lire(t)[1] == ["-1", "1", ""] and symbole(t, 1, 1) == "●"
    assert t.item(0, 1).data(CADRE) == t.item(1, 0).data(CADRE) == POINTILLE
    assert "On garde le plus grand : 1, par la diagonale" in page.texte.toPlainText()
    etapes = 3
    while d.b_suivant.isEnabled():
        d.b_suivant.click()
        etapes += 1
    assert etapes == len(d.etapes) == 2 + 4 + 3          # deux bords, quatre cases, trois du retour arrière
    assert page.alignement.toPlainText().startswith("A  AG")
    d.b_debut.click()
    assert d.etape == 0 and not d.b_precedent.isEnabled()


def test_clavier_du_pas_a_pas(page):
    page.definir_probleme(P)
    page.table.setFocus()
    page.table.setCurrentCell(0, 0)
    QTest.keyClick(page.table, Qt.Key_Right)             # vue d'ensemble : on change de case
    assert page.table.case() == (0, 1) and page.deroule.etape is None
    page.deroule.aller(0)
    for touche, etape in ((Qt.Key_Right, 1), (Qt.Key_Right, 2), (Qt.Key_Left, 1), (Qt.Key_End, 8), (Qt.Key_Home, 0)):
        QTest.keyClick(page.table, touche)
        assert page.deroule.etape == etape
    QTest.keyClick(page.table, Qt.Key_Space)
    assert page.deroule.minuteur.isActive()
    QTest.keyClick(page.table, Qt.Key_Space)
    assert not page.deroule.minuteur.isActive()


def test_les_fleches_restent_au_curseur_dans_un_champ(page):
    page.definir_probleme(P)
    page.deroule.aller(3)
    page.a.setFocus()
    page.a.setCursorPosition(1)
    QTest.keyClick(page.a, Qt.Key_Left)
    assert page.a.cursorPosition() == 0 and page.deroule.etape == 3


def test_lecture_automatique(app, page):
    page.definir_probleme(P)
    d = page.deroule
    d.vitesse.setCurrentText("rapide")
    d.minuteur.setInterval(1)
    d.b_lecture.click()
    d.minuteur.setInterval(1)
    assert d.b_lecture.text() == "Pause"
    assert jusqu_a(app, lambda: not d.minuteur.isActive())
    assert d.etape == len(d.etapes) - 1 and d.b_lecture.text() == "Lecture"
    d.b_lecture.click()                                  # à la fin : repart du début
    assert d.etape == 0
    page.exercer.setChecked(True)                        # changer d'écran arrête la lecture
    assert not d.minuteur.isActive()


def test_choix_du_chemin(page):
    page.definir_probleme(Probleme("A", "AA"))           # deux placements du gap
    d, vus = page.deroule, set()
    for _ in range(2):
        vus.add(page.alignement.toPlainText())
        d.b_chemin_apres.click()
    assert len(vus) == 2 and "sur 2" in d.texte_chemin.text()
    d.aller(d.debut_retour + 1)
    d.b_chemin_apres.click()
    assert d.etape == d.debut_retour
    page.definir_probleme(Probleme("A" * 20, "A" * 40))
    assert "Limite atteinte" in d.texte_chemin.text() and "137 846 528 820" in d.texte_chemin.text()


@pytest.mark.parametrize("mode", [GLOBAL, SEMI, LOCAL])
def test_trois_modes(page, mode):
    page.definir_probleme(Probleme("TTACG", "ACGCC", mode))
    assert page.mode.currentData() == mode
    d = page.deroule
    d.aller(len(d.etapes) - 1)
    la, lb = page.probleme.alignement(d.chemin)
    texte = page.alignement.toPlainText()
    assert texte.startswith(f"A  {la}\n") and texte.endswith(f"B  {lb}")


def test_sequences_impossibles(page):
    for a, extrait in (("", "Écris la séquence A"), ("A1", "« 1 »"), ("A" * 41, "maximum")):
        page.definir_sequences(a, "AC")
        assert extrait in page.texte.toPlainText() and page.table.rowCount() == 0
        assert not page.deroule.isEnabled()
    page.definir_sequences("AG", "AC")
    assert page.deroule.isEnabled() and lire(page.table) == MATRICE


def test_pyside_ne_libere_pas_none(app, page):
    """Avec PySide6 6.12.0 et Python < 3.12, chaque appel qui renvoie None lui retirait une référence :
    après quelques milliers d'étapes, « Fatal Python error: deallocating None ». Corrigé en 6.12.1."""
    page.definir_probleme(Probleme("ACGTACG", "ACTACG"))
    def tour():
        for k in range(20):
            page.deroule.aller(k)
        app.processEvents()
    tour()
    avant = sys.getrefcount(None)
    for _ in range(5):
        tour()
    assert sys.getrefcount(None) > avant - 500     # la fuite en perdait plus de 20 000


# ------------------------------------------------ s'exercer
def exercer(page, p=P):
    page.definir_probleme(p)
    page.exercer.setChecked(True)
    return page.exercice


def test_exercice_complet_au_clavier(app, page):
    x, t = exercer(page), page.table
    assert lire(t) == [["0", "", ""]] + [["", "", ""]] * 2
    t.setFocus()
    t.setCurrentCell(0, 1)
    taper(app, t, "-1", "-2", "-1", "1", "0", "-2", "0", "0")
    assert lire(t) == MATRICE
    x.b_verifier.click()
    assert page.annonce.text() == "Bravo, les 8 cases sont justes."
    x.onglets["chemin"].click()
    t.setFocus()
    t.setCurrentCell(2, 2)
    QTest.keyClick(t, Qt.Key_Space)
    for _ in range(2):
        QTest.keyClick(t, Qt.Key_Up)
        QTest.keyClick(t, Qt.Key_Left)
        QTest.keyClick(t, Qt.Key_Space)
    x.b_verifier_chemin.click()
    assert page.annonce.text() == "Chemin juste."
    x.onglets["réponse"].click()
    for champ, texte in ((x.score, "0"), (x.ligne_a, "ag"), (x.ligne_b, "ac")):
        QTest.keyClicks(champ, texte)
    QTest.keyClick(x.ligne_b, Qt.Key_Return)
    assert page.annonce.text() == "Score et alignement justes."
    x.onglets["bilan"].click()
    assert "8 cases sur 8" in page.texte.toPlainText() and "Rien à revoir" in page.texte.toPlainText()
    assert all("✓" in x.onglets[c].text() for c in ("matrice", "chemin", "réponse"))


def test_erreur_report_indice_correction(page):
    x, t = exercer(page), page.table
    for (i, j), v in {(0, 1): -1, (0, 2): 5, (1, 0): -1, (1, 1): 1, (1, 2): 4}.items():
        t.item(i, j).setText(str(v))
    x.b_verifier.click()
    assert [symbole(t, *c) for c in ((0, 1), (0, 2), (1, 2))] == ["✓", "✗", "↯"]
    assert t.case() == (0, 2) and "tu as écrit 5" in page.texte.toPlainText()
    assert "−2" not in page.texte.toPlainText()          # la réponse n'est pas donnée
    cliquer(t, 1, 2)
    assert "ton calcul est bon" in page.texte.toPlainText()
    x.b_indice.click()
    assert "Indice 1 sur 3" in page.texte.toPlainText()
    t.choisir(0, 2)
    x.b_correction.click()
    assert t.item(0, 2).text() == "-2" and symbole(t, 0, 2) == "i"


def test_chemin_a_la_souris_et_etapes_protegees(page):
    x, t = exercer(page), page.table
    x.onglets["chemin"].click()
    assert x.partie == "matrice" and "Termine d'abord la matrice" in page.texte.toPlainText()
    x.b_solution.click()
    assert lire(t) == MATRICE
    cliquer(t, 1, 1)
    assert "On garde le plus grand" in page.texte.toPlainText()     # case donnée : expliquée
    x.onglets["chemin"].click()
    for case in ((2, 2), (1, 2), (0, 1), (0, 0)):
        cliquer(t, *case)
    assert x.b_annuler_2.isHidden()                      # annuler ici effacerait le chemin
    x.b_verifier_chemin.click()
    assert "ne vient pas du haut" in page.texte.toPlainText() and t.case() == (1, 2)
    cliquer(t, 1, 2)
    cliquer(t, 0, 1)
    cliquer(t, 1, 1)
    x.b_verifier_chemin.click()
    assert page.annonce.text() == "Chemin juste."


def test_annuler_rend_la_copie(page):
    x, t = exercer(page), page.table
    t.item(0, 1).setText("7")
    for bouton in (x.b_solution, x.b_recommencer):
        bouton.click()
        assert t.item(0, 1).text() != "7" and not x.b_annuler.isHidden()
        x.b_annuler.click()
        assert t.item(0, 1).text() == "7" and x.b_annuler.isHidden()
        assert x.exercice.solutions == set()
    page.comprendre.setChecked(True)                     # la copie survit au changement d'écran
    assert lire(t) == MATRICE
    page.exercer.setChecked(True)
    assert t.item(0, 1).text() == "7"


def test_tirage_reproductible(page):
    x = exercer(page)
    assert "libres" in x.origine.text()
    x.niveau.setCurrentText("avancé")
    x.numero.setValue(12)
    premier = page.probleme
    assert x.origine.text() == "" and x.exercice.graine == 12 and 6 <= len(premier.a) <= 8
    x.au_hasard()
    assert x.numero.value() != 12
    x.numero.setValue(12)
    assert page.probleme == premier


def test_sequence_trop_longue_puis_au_hasard(page):
    x = exercer(page, Probleme("A" * 20, "AC"))
    assert "Au hasard" in page.texte.toPlainText() and not x.actions.isEnabled()
    x.au_hasard()
    assert x.actions.isEnabled() and page.table.rowCount() > 1


# ------------------------------------------------ lisibilité
def _contraste(c1, c2):
    def luminance(c):
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
             for x in (c.redF(), c.greenF(), c.blueF())]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    a, b = sorted((luminance(QColor(c1)), luminance(QColor(c2))), reverse=True)
    return (a + 0.05) / (b + 0.05)


def test_contraste_des_cases_colorees():
    for fond in (VERT, ORANGE, ROUGE, BLEU):
        assert _contraste(fond, "#ffffff") >= 4.5, fond


@pytest.mark.parametrize("theme", ["clair", "sombre"])
def test_rien_n_est_coupe_a_la_taille_par_defaut(app, fenetre, page, theme):
    fenetre.changer_theme(theme)
    page.definir_probleme(Probleme("ACGTACG", "ACTACG"))
    for exercice in (False, True):
        page.exercer.setChecked(exercice)
        app.processEvents()
        panneau = page.panneaux.currentWidget()
        assert page.table.height() > 150
        for w in panneau.findChildren(type(page.exercice.b_verifier)):
            if w.isVisible():
                assert w.width() >= w.sizeHint().width() and w.height() >= w.sizeHint().height(), w.text()
                assert page.rect().contains(w.mapTo(page, QPoint(w.width() - 1, w.height() - 1))), w.text()
    assert len(MODES) == 3
    assert page.separateur.handle(1).width() <= 12
