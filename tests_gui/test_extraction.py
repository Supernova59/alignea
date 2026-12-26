"""Extraction d'un morceau depuis la liste, un ORF ou une région commune."""
import json
from random import Random

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu, QMessageBox, QPushButton, QSpinBox

from conftest import jusqu_a

S = "AACCGGTTAC"            # 10 lettres


@pytest.fixture
def ouvrir(app, fenetre):
    def _ouvrir(comment="bouton", nom="s"):
        panneau = fenetre.panneau
        panneau.choisir(fenetre.liste.trouver(nom), focus=True)
        if comment == "bouton":
            QTest.mouseClick(panneau.b_extraire, Qt.LeftButton)
        elif comment == "clavier":
            QTest.keyClick(panneau.vue, Qt.Key_E)
        else:
            panneau._menu(QPoint(5, 5))
            menu, = [m for m in panneau.findChildren(QMenu) if m.isVisible()]
            next(a for a in menu.actions() if a.text() == "Extraire un morceau…").trigger()
            menu.close()
        return fenetre._extraction
    return _ouvrir


def saisir(champs, debut, fin):
    for champ, texte in ((champs.debut, debut), (champs.fin, fin)):
        champ.selectAll()
        QTest.keyClicks(champ, texte)


@pytest.mark.parametrize("comment", ["bouton", "clavier", "menu"])
def test_depuis_la_liste(app, fenetre, ouvrir, comment):
    fenetre.definir_sequence("A", ("s", S))
    d = ouvrir(comment)
    champs, = d.champs
    assert not d.b_ajouter.isEnabled() and "Indique la position de début" in champs.resume.text()
    saisir(champs, "3", "6")
    assert champs.resume.text() == "s_3-6 : 4 pb" and champs.lettres.text() == "CCGG" and d.b_ajouter.isEnabled()
    champs.inverse.click()
    assert champs.resume.text() == "s_3-6_rc : 4 pb"
    QTest.keyClick(champs.fin, Qt.Key_Return)
    assert [e.paire for e in fenetre.liste.entrees] == [("s", S), ("s_3-6_rc", "CCGG")]
    assert fenetre.panneau.selection() == [fenetre.liste.entrees[1]] and "s_3-6_rc" in fenetre.panneau.note.text()
    assert fenetre.seqs["A"] == ("s", S) and fenetre._extraction is None


@pytest.mark.parametrize("debut, fin, attendu", [
    ("0", "5", "première position est 1"), ("2", "11", "s'arrête à 10"), ("6", "3", "après la fin"),
    ("a", "3", "nombre entier"), ("2", "", "Indique la position de la fin")])
def test_position_impossible_expliquee_jamais_corrigee(fenetre, ouvrir, debut, fin, attendu):
    fenetre.definir_sequence("A", ("s", S))
    d = ouvrir()
    champs, = d.champs
    saisir(champs, debut, fin) if fin else (champs.debut.setText(debut), champs.fin.clear())
    assert attendu in champs.resume.text() and not d.b_ajouter.isEnabled()
    assert (champs.debut.text(), champs.fin.text()) == (debut, fin)
    QTest.keyClick(champs.fin, Qt.Key_Return)
    assert len(fenetre.liste) == 1 and d.isVisible()
    QTest.keyClick(d, Qt.Key_Escape)
    assert fenetre._extraction is None


def test_proteine_et_selection_multiple(app, fenetre, ouvrir):
    fenetre.definir_sequence("A", ("p", "MKGATW"))
    fenetre.definir_sequence("B", ("s", S))
    d = ouvrir(nom="p")
    champs, = d.champs
    assert not champs.inverse.isVisible()
    saisir(champs, "3", "5")
    assert champs.lettres.text() == "GAT" and "traité comme de l'ADN" in champs.remarque.text()
    fenetre.panneau.vue.selectAll()
    assert not fenetre.panneau.b_extraire.isEnabled()
    QTest.keyClick(fenetre.panneau.vue, Qt.Key_E)
    assert "une seule séquence" in fenetre.panneau.note.text()


def test_nom_deja_pris_et_doublon(fenetre, ouvrir):
    fenetre.ajouter_calculee("s", S, "")
    fenetre.ajouter_calculee("s_1-2", "GGGG", "")           # une autre séquence porte déjà ce nom
    for _ in range(2):
        d = ouvrir()
        saisir(d.champs[0], "1", "2")
        d.b_ajouter.click()
    assert [e.paire for e in fenetre.liste.entrees[2:]] == [("s_1-2_2", "AA")]
    assert "Déjà dans la liste : s_1-2_2" in fenetre.panneau.note.text()


def test_session(app, fenetre, ouvrir, tmp_path):
    from core import session
    fenetre.definir_sequence("A", ("s", S))
    d = ouvrir()
    saisir(d.champs[0], "8", "10")
    d.champs[0].inverse.setChecked(True)
    d.b_ajouter.click()
    fenetre.panneau.utiliser("B")
    chemin = tmp_path / "s.json"
    chemin.write_text(session.vers_json(*fenetre._etat_session()), encoding="utf-8")
    assert json.loads(chemin.read_text(encoding="utf-8"))["version"] == 1
    fenetre.retirer_sequences(list(fenetre.liste.entrees))
    assert fenetre.charger_session(str(chemin))
    assert fenetre.seqs["B"] == ("s_8-10_rc", "GTA")
    assert "morceau de s, positions 8 à 10, complément inverse" in fenetre.liste.entrees[1].origine


def bouton(page, texte):
    return next(b for b in page.findChildren(QPushButton) if b.text().startswith(texte))


@pytest.mark.parametrize("sequence, debut, fin, nom, inverse", [
    ("CCATGAAAGTTTAACC", "3", "14", "g_3-14", False),       # ATG AAA GTT TAA en 3 à 14
    ("GGTTAAACTTTCATGG", "3", "14", "g_3-14_rc", True)])    # la même, sur l'autre brin
def test_orf(fenetre, sequence, debut, fin, nom, inverse):
    fenetre.definir_sequence("A", ("g", sequence))
    page = fenetre.ouvrir_analyse("orf").onglets.currentWidget()
    page.findChild(QSpinBox).setValue(2)
    assert not bouton(page, "Extraire").isEnabled()
    bouton(page, "Chercher").click()
    bouton(page, "Extraire").click()
    champs, = fenetre._extraction.champs
    assert (champs.debut.text(), champs.fin.text(), champs.inverse.isChecked()) == (debut, fin, inverse)
    fenetre._extraction.b_ajouter.click()
    assert fenetre.liste.entrees[-1].paire == (nom, "ATGAAAGTTTAA")
    bouton(page, "Traduire").click()
    assert not bouton(page, "Extraire").isEnabled()         # un cadre entier n'est pas un morceau


def test_region_commune(app, fenetre, attendre):
    # GATTACA : 3 à 9 dans A, 1 à 7 puis 11 à 17 dans B, 5 à 11 dans C
    for role, s in (("A", "CCGATTACACC"), ("B", "GATTACATTTGATTACA"), ("C", "AAAAGATTACAG")):
        fenetre.definir_sequence(role, (f"s{role}", s))
    trio = fenetre.ouvrir_trio()
    trio.longueur_region = 7
    trio.comparer()
    attendre(trio)
    page = trio.page_regions
    attendre(page)
    assert not page.btn_extraire.isEnabled()
    page.table.selectRow(next(i for i, r in enumerate(page.regions) if r["mot"] == "GATTACA"))
    page.btn_extraire.click()
    d = fenetre._extraction
    assert [(c.debut.text(), c.fin.text()) for c in d.champs] == [("3", "9"), ("1", "7"), ("5", "11")]
    assert "11" in d.champs[1].remarque.text() and "17" in d.champs[1].remarque.text()
    d.champs[2].setChecked(False)                           # on peut en écarter
    assert d.champs[2].resume.text() == "Non extraite."
    d.b_ajouter.click()
    assert [e.paire for e in fenetre.liste.entrees[3:]] == [("sA_3-9", "GATTACA"), ("sB_1-7", "GATTACA")]


def test_sequences_trop_longues_dans_la_comparaison(app, fenetre, attendre):
    for role, n in (("A", 10_001), ("B", 10_000), ("C", 50)):
        fenetre.definir_sequence(role, (role.lower(), ("ACGTT" * 2_001)[:n]))
    trio = fenetre.ouvrir_trio()
    trio.longueur_region = 40
    trio.comparer()
    attendre(trio.page_regions)
    bouton(trio.onglets.widget(0), "Extraire une région").click()
    d = fenetre._extraction
    assert [c.demande.nom for c in d.champs] == ["a", "b", "c"]
    assert [c.isChecked() for c in d.champs] == [True, False, False]        # 10 001 dépasse 10 000, pas B
    saisir(d.champs[0], "2", "10")
    d.b_ajouter.click()
    assert [fenetre.seqs[r][0] for r in "ABC"] == ["a_2-10", "b", "c"]


def refuser(fenetre, calcul):
    """Lance un calcul refusé, puis ouvre l'extraction depuis le message."""
    getattr(fenetre, calcul)()
    boite, = [b for b in fenetre.findChildren(QMessageBox) if b.isVisible()]
    next(b for b in boite.buttons() if b.text() == "Extraire une région…").click()
    return fenetre._extraction


def au_hasard(n, graine):
    return "".join(Random(graine).choices("ACGT", k=n))


def test_refus_du_dotplot_une_seule_sequence_puis_relance(app, fenetre, attendre):
    """60 000 × 20 000 : seule A est à raccourcir. Le morceau prend sa place, et le dotplot est accepté."""
    a, b = au_hasard(60_000, 1), au_hasard(20_000, 2)
    fenetre.definir_sequence("A", ("genome", a))
    fenetre.definir_sequence("B", ("contig", b))
    d = refuser(fenetre, "tracer")
    ca, cb = d.champs
    assert (ca.isChecked(), cb.isChecked()) == (True, False) and not d.b_ajouter.isEnabled()
    assert d.focusWidget() is ca.debut and cb.debut.isEnabled() and cb.resume.text() == "Gardée entière."
    saisir(ca, "40001", "60000")
    assert d.b_ajouter.isEnabled()
    d.b_ajouter.click()
    assert fenetre.seqs["A"] == ("genome_40001-60000", a[40_000:]) and fenetre.seqs["B"] == ("contig", b)
    assert [e.paire for e in fenetre.liste.entrees[:2]] == [("genome", a), ("contig", b)] and len(fenetre.liste) == 3
    for texte in (fenetre.panneau.note.text(), fenetre.statusBar().currentMessage()):
        assert "A est maintenant genome_40001-60000" in texte and "genome reste entière dans la liste" in texte
    fenetre.tracer()
    attendre(fenetre)
    assert fenetre.contexte_dot["id_a"] == "genome_40001-60000" and fenetre.canvas.resultat.a == a[40_000:]


def test_remplir_une_sequence_decochee_la_coche(fenetre):
    fenetre.definir_sequence("A", ("genome", au_hasard(60_000, 1)))
    fenetre.definir_sequence("B", ("contig", au_hasard(20_000, 2)))
    d = refuser(fenetre, "tracer")
    ca, cb = d.champs
    saisir(cb, "5", "")                                     # vraies touches dans un champ non coché
    assert cb.isChecked() and not d.b_ajouter.isEnabled() and "position de la fin" in cb.resume.text()
    saisir(cb, "5", "6000")
    assert d.b_ajouter.isEnabled()                          # A est cochée mais vide : gardée entière
    cb.setChecked(False)
    assert not d.b_ajouter.isEnabled() and cb.debut.isEnabled() and cb.debut.text() == "5"
    cb.setChecked(True)
    d.b_ajouter.click()
    assert fenetre.seqs["A"][0] == "genome" and fenetre.seqs["B"][0] == "contig_5-6000"


def test_refus_de_l_alignement_les_deux_sont_trop_longues(fenetre, attendre):
    """60 000 × 20 000 à aligner : les deux dépassent 10 000 lettres, mais en remplir une seule reste possible."""
    fenetre.definir_sequence("A", ("genome", au_hasard(60_000, 1)))
    fenetre.definir_sequence("B", ("contig", au_hasard(20_000, 2)))
    d = refuser(fenetre, "lancer_alignement")
    assert [c.isChecked() for c in d.champs] == [True, True]
    saisir(d.champs[0], "101", "200")
    assert d.b_ajouter.isEnabled() and d.champs[1].resume.text() == "Gardée entière."
    d.b_ajouter.click()
    assert [fenetre.seqs[r][0] for r in "AB"] == ["genome_101-200", "contig"]
    fenetre.lancer_alignement()                             # 100 × 20 000 : accepté sans question
    attendre(fenetre)
    assert fenetre.dernier[0] == ("genome_101-200", "contig")


def test_les_deux_remplacees_et_role_change_entre_temps(fenetre):
    a = au_hasard(30_000, 1)
    fenetre.definir_sequence("A", ("s", a))                 # la même séquence en A et en B
    fenetre.definir_sequence("B", ("s", a))
    d = refuser(fenetre, "tracer")
    for c in d.champs:
        saisir(c, "1", "10")
    d.champs[1].inverse.setChecked(True)
    d.b_ajouter.click()
    assert [fenetre.seqs[r][0] for r in "AB"] == ["s_1-10", "s_1-10_rc"]
    fenetre.definir_sequence("A", ("s", a))
    fenetre.definir_sequence("B", ("s", a))
    d = refuser(fenetre, "tracer")
    fenetre.definir_sequence("A", ("autre", "ACGTACGT"))
    saisir(d.champs[0], "1", "20")
    d.b_ajouter.click()
    assert fenetre.seqs["A"][0] == "autre" and "A a changé entre-temps" in fenetre.panneau.note.text()


def test_les_autres_extractions_ne_changent_aucun_role(fenetre, ouvrir):
    fenetre.definir_sequence("A", ("s", S))
    d = ouvrir()
    saisir(d.champs[0], "1", "4")
    d.b_ajouter.click()
    assert fenetre.seqs["A"] == ("s", S) and fenetre.panneau.note.text() == "Ajouté : s_1-4."


def test_une_seule_fenetre_et_fermeture(app, fenetre, ouvrir):
    fenetre.definir_sequence("A", ("s", S))
    premiere = ouvrir()
    assert ouvrir() is not premiere
    assert jusqu_a(app, lambda: fenetre._extraction.isVisible())
    fenetre.close()
    assert fenetre._extraction is None
