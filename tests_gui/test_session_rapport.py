"""Sessions et rapport HTML avec la programmation dynamique et les régions communes."""
from pathlib import Path

from core import session
from core.pd import Probleme

ANCIENNE = Path(__file__).parent.parent / "tests" / "donnees" / "session_v0.1.2.json"
AVEC_EXERCICE = ANCIENNE.with_name("session_exercice.json")
A, C = "TTTTTGGGGGCCCCC", "AAGGGGGAA"


def enregistrer(fenetre, chemin):
    chemin.write_text(session.vers_json(*fenetre._etat_session()), encoding="utf-8")
    return chemin


def test_ancienne_session(fenetre):
    assert fenetre.charger_session(str(ANCIENNE))
    assert fenetre.seqs["A"] == ("a", "ACGT") and fenetre._cours.isVisible()
    assert fenetre._cours.page_pd.probleme == Probleme("ATT", "TTC")


def test_session_contenant_un_exercice(fenetre):
    assert fenetre.charger_session(str(AVEC_EXERCICE))
    assert fenetre.seqs["A"] == ("a", "ACGTT") and fenetre._cours.isVisible()
    page = fenetre._cours.page_pd
    assert page.probleme == Probleme("AG", "AC", "local") and page.table.item(0, 1).text() == "0"


def test_session_sans_ouvrir_la_fenetre_du_cours(fenetre, page, tmp_path):
    page.definir_probleme(Probleme("ACGT", "AGT", "semi-global", 2, -3, -2))
    fenetre._cours.close()
    chemin = enregistrer(fenetre, tmp_path / "s.json")
    page.definir_probleme(Probleme("A", "A"))
    assert fenetre.charger_session(str(chemin))
    assert page.probleme == Probleme("ACGT", "AGT", "semi-global", 2, -3, -2) and not fenetre._cours.isVisible()


def test_rapport_complet_seulement_si_les_sequences_concordent(app, fenetre, attendre, page):
    fenetre.definir_sequence("A", ("sa", A))
    fenetre.definir_sequence("B", ("sb", A))
    fenetre.lancer_alignement()
    attendre(fenetre)
    assert "Programmation dynamique" not in fenetre.construire_rapport()
    page.prendre_ab()
    trio = fenetre.ouvrir_trio()
    trio.definir_c(("sc", C))
    trio.comparer()
    attendre(trio)
    trio.page_regions.longueur.setValue(5)
    trio.page_regions.calculer()
    attendre(trio.page_regions)
    html = fenetre.construire_rapport()
    assert "<h2>Programmation dynamique</h2>" in html and "<h2>Régions communes</h2>" in html
    assert "3–7" in html and "Carte des régions communes" in html
    fenetre.definir_sequence("A", ("autre", "ACGTACGT"))
    fenetre.lancer_alignement()
    attendre(fenetre)
    html = fenetre.construire_rapport()
    assert "Programmation dynamique" not in html and "Régions communes" not in html


def test_rapport_de_la_page(page, tmp_path, monkeypatch):
    sortie = tmp_path / "r.html"
    monkeypatch.setattr("gui.exports.QFileDialog.getSaveFileName", lambda *a: (str(sortie), ""))
    page.definir_probleme(Probleme("AG", "AC"))
    page.b_rapport.click()
    assert "Retour arrière, étape par étape" in sortie.read_text(encoding="utf-8")
    page.definir_sequences("", "A")
    assert not page.b_rapport.isEnabled()
