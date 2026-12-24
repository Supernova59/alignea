"""Sessions et rapport HTML avec le mode pédagogique et les régions communes."""
from pathlib import Path

from core import session
from core.pd import Probleme
from gui.matrice import SYMBOLE

ANCIENNE = Path(__file__).parent.parent / "tests" / "donnees" / "session_v0.1.2.json"
A, C = "TTTTTGGGGGCCCCC", "AAGGGGGAA"


def enregistrer(fenetre, chemin):
    chemin.write_text(session.vers_json(*fenetre._etat_session()), encoding="utf-8")
    return chemin


def test_ancienne_session(fenetre):
    assert fenetre.charger_session(str(ANCIENNE))
    assert fenetre.seqs["A"] == ("a", "ACGT") and fenetre._cours.isVisible()
    assert fenetre._cours.page_pd.probleme == Probleme("ATT", "TTC")


def test_exercice_retrouve_dans_une_nouvelle_fenetre(app, fenetre, page, tmp_path):
    from gui.fenetre import Fenetre
    x = page.exercice
    page.exercer.setChecked(True)
    x.niveau.setCurrentText("avancé")
    x.numero.setValue(5)
    probleme = page.probleme
    x.solution("matrice")
    x.aller("chemin")
    x.marquer(1, 1)
    chemin = enregistrer(fenetre, tmp_path / "s.json")
    autre = Fenetre()
    try:
        assert autre.charger_session(str(chemin))
        p = autre._cours.page_pd
        assert p.en_exercice and p.probleme == probleme and p.exercice.partie == "chemin"
        assert p.exercice.exercice.vers_dict() == x.exercice.vers_dict()
        assert (p.exercice.niveau.currentText(), p.exercice.numero.value()) == ("avancé", 5)
        assert p.table.item(1, 1).data(SYMBOLE) == "●"          # case marquée réaffichée
    finally:
        autre.close()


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
    page.exercer.setChecked(True)
    page.b_rapport.click()
    html = sortie.read_text(encoding="utf-8")
    assert "Bilan" in html and "Retour arrière, étape" not in html
    page.definir_sequences("", "A")
    assert not page.b_rapport.isEnabled()
