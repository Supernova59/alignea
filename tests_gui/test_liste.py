"""Liste des séquences : à la souris, au clavier, par dépôt, depuis les outils et les sessions."""
import json
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QComboBox, QMessageBox, QPushButton

from conftest import jusqu_a

DONNEES = Path(__file__).parent.parent / "tests" / "donnees"


@pytest.fixture
def lire(app, fenetre):
    """Attend la fin de toutes les lectures en arrière-plan."""
    def _lire():
        assert jusqu_a(app, lambda: fenetre.imports.tache is None, 60)
        app.processEvents()
    return _lire


@pytest.fixture
def fasta(tmp_path):
    def _fasta(nom, *entrees):
        chemin = tmp_path / nom
        chemin.write_text("".join(f">{i}\n{s}\n" for i, s in entrees))
        return str(chemin)
    return _fasta


def noms(fenetre):
    return [e.nom for e in fenetre.liste.entrees]


def colonne(fenetre, c):
    f = fenetre.panneau.filtre
    return [f.index(i, c).data() for i in range(f.rowCount())]


def boite_ouverte(fenetre):
    return [b.text() for b in fenetre.findChildren(QMessageBox) if b.isVisible()]


# ------------------------------------------------ le chemin simple reste simple
def test_un_fichier_d_une_sequence_va_directement_dans_a_puis_b(app, fenetre, fasta, lire, monkeypatch):
    fichiers = iter([fasta("a.fa", ("x", "ACGT")), fasta("b.fa", ("y", "MKVLW"))])
    monkeypatch.setattr("gui.fenetre.QFileDialog.getOpenFileName", lambda *a: (next(fichiers), ""))
    fenetre.charger("A")
    assert not fenetre.btn_align.isEnabled()
    fenetre.charger("B")
    lire()
    assert fenetre.seqs == {"A": ("x", "ACGT"), "B": ("y", "MKVLW"), "C": None}
    assert fenetre.labels["A"].text() == "x — 4 pb" and fenetre.btn_align.isEnabled()
    assert [colonne(fenetre, c) for c in range(4)] == [["A", "B"], ["x", "y"], ["4 pb", "5 aa"], ["ADN", "protéine"]]
    assert "fichier a.fa" in fenetre.panneau.filtre.index(0, 1).data(Qt.ToolTipRole)
    assert not boite_ouverte(fenetre)


def test_plusieurs_sequences_jamais_de_choix_silencieux(app, fenetre, fasta, lire):
    fenetre.definir_sequence("A", ("avant", "GGGG"))
    fenetre.replier_liste(True)
    fenetre.charger_chemin("A", fasta("m.fa", ("x", "ACGT"), ("y", "ACGA"), ("z", "MKV")))
    lire()
    assert fenetre.seqs["A"] == ("avant", "GGGG") and noms(fenetre) == ["avant", "x", "y", "z"]
    assert fenetre.panneau.isVisible() and "Choisis A" in fenetre.panneau.note.text()
    # le clavier suffit : la liste a le focus sur la première nouvelle ligne
    assert jusqu_a(app, fenetre.panneau.vue.hasFocus)
    QTest.keyClick(fenetre.panneau.vue, Qt.Key_Down)
    QTest.keyClick(fenetre.panneau.vue, Qt.Key_Return)
    assert fenetre.seqs["A"] == ("y", "ACGA") and fenetre.panneau.attendu is None


def test_fichier_avec_une_seule_sequence_utilisable_sur_deux(fenetre, fasta, lire):
    fenetre.charger_chemin("B", fasta("m.fa", ("x", ""), ("y", "ACGA")))
    lire()
    assert fenetre.seqs["B"] is None and noms(fenetre) == ["y"] and "x (séquence vide)" in fenetre.panneau.note.text()


# ------------------------------------------------ choix à la souris et au clavier
def test_choix_au_clavier_et_a_la_souris(app, fenetre):
    for i in range(3):
        fenetre.definir_sequence("A", (f"s{i}", "ACGT" * (i + 1)))
    vue, panneau = fenetre.panneau.vue, fenetre.panneau
    panneau.choisir(fenetre.liste.entrees[0], focus=True)
    QTest.keyClick(vue, Qt.Key_B)
    QTest.keyClick(vue, Qt.Key_Down)
    QTest.keyClicks(vue, "c")                                   # minuscule aussi
    assert [fenetre.seqs[r][0] for r in "ABC"] == ["s2", "s0", "s1"]
    centre = vue.visualRect(panneau.filtre.index(2, 1)).center()
    QTest.mouseClick(vue.viewport(), Qt.LeftButton, pos=centre)
    QTest.mouseClick(panneau.b_roles["C"], Qt.LeftButton)
    assert colonne(fenetre, 0) == ["B", "", "AC"]
    # deux lignes choisies : rien n'est deviné
    vue.selectAll()
    assert not panneau.b_roles["A"].isEnabled()
    QTest.keyClick(vue, Qt.Key_A)
    assert fenetre.seqs["A"][0] == "s2" and "une seule" in panneau.note.text()


def test_recherche(app, fenetre):
    for nom in ("contig1", "contig2", "TP53", "autre"):
        fenetre.definir_sequence("A", (nom, "ACGT"))
    panneau = fenetre.panneau
    fenetre.actions["chercher"].trigger()
    assert jusqu_a(app, panneau.recherche.hasFocus)
    QTest.keyClicks(panneau.recherche, "tp5")
    assert colonne(fenetre, 1) == ["TP53"] and "1 sur 4" in panneau.titre.text()
    panneau.choisir(fenetre.liste.entrees[0])                   # masquée par la recherche : on la montre
    assert panneau.recherche.text() == "" and panneau.selection() == [fenetre.liste.entrees[0]]


def test_c_est_la_meme_partout(app, fenetre):
    trio = fenetre.ouvrir_trio()
    phylo = fenetre.ouvrir_analyse("phylogenie")._page_phylo
    trio.definir_c(("sc", "ACGTA"))
    assert "C : sc" in phylo.etat.text() and "C : sc" in trio.label_c.text() and fenetre.seqs["C"][0] == "sc"
    fenetre.definir_role("C", None)
    assert "(rien)" in trio.label_c.text() and "C : —" in phylo.etat.text()


# ------------------------------------------------ retrait
def test_retirer_une_sequence_utilisee_demande_confirmation(app, fenetre, monkeypatch):
    fenetre.definir_sequence("A", ("x", "ACGT"))
    fenetre.definir_sequence("B", ("y", "ACGA"))
    fenetre.ajouter_calculee("libre", "MKV", "")
    panneau, demandes = fenetre.panneau, []
    QTest.keyClick(panneau.vue, Qt.Key_Delete)                  # inutilisée : sans question
    assert noms(fenetre) == ["x", "y"]

    def repondre(reponse):
        monkeypatch.setattr(panneau, "confirmer_retrait", lambda u: demandes.append(u) or reponse)
    panneau.choisir(fenetre.liste.entrees[0])
    repondre(False)
    panneau.b_retirer.click()
    assert noms(fenetre) == ["x", "y"] and [(r, e.nom) for r, e in demandes[0]] == [("A", "x")]
    repondre(True)
    panneau.b_retirer.click()
    assert noms(fenetre) == ["y"] and fenetre.seqs["A"] is None and fenetre.labels["A"].text() == "(rien chargé)"
    assert not fenetre.btn_align.isEnabled() and fenetre.seqs["B"][0] == "y"


# ------------------------------------------------ dépôt, fichiers abîmés, taille
def deposer(app, fenetre, chemins):
    donnees = QMimeData()
    donnees.setUrls([QUrl.fromLocalFile(c) for c in chemins])
    fenetre.dropEvent(QDropEvent(QPointF(5, 5), Qt.CopyAction, donnees, Qt.LeftButton, Qt.NoModifier))
    for _ in range(3):
        app.processEvents()


def test_glisser_deposer(app, fenetre, fasta, lire):
    un, deux, trois = (fasta(f"{n}.fa", (n, s)) for n, s in (("un", "ACGT"), ("deux", "ACGA"), ("trois", "ACGC")))
    deposer(app, fenetre, [un])
    lire()
    deposer(app, fenetre, [deux])
    lire()
    assert [e and e[0] for e in fenetre.seqs.values()] == ["un", "deux", None]
    deposer(app, fenetre, [trois])                              # A et B prises : la liste, sans rien remplacer
    lire()
    assert [e and e[0] for e in fenetre.seqs.values()] == ["un", "deux", None] and noms(fenetre)[-1] == "trois"
    assert not boite_ouverte(fenetre)


def test_deposer_beaucoup_de_fichiers(app, fenetre, fasta, lire):
    deposer(app, fenetre, [fasta(f"f{i}.fa", (f"s{i}", "ACGT")) for i in range(25)])
    lire()
    assert len(fenetre.liste) == 25 and set(fenetre.seqs.values()) == {None}


def test_fichiers_vides_ou_abimes(app, fenetre, fasta, lire, tmp_path):
    vide, abime = fasta("vide.fa"), tmp_path / "abime.fa"
    abime.write_bytes(b"\x89PNG\xff\xfe")
    fenetre.importer([vide, str(abime), fasta("bon.fa", ("x", "ACGT"))])
    lire()
    assert noms(fenetre) == ["x"]
    (texte,) = boite_ouverte(fenetre)
    assert "vide.fa : aucune séquence trouvée" in texte and "abime.fa : ce n'est pas un fichier texte" in texte
    assert str(tmp_path) not in texte
    fenetre.definir_sequence("A", ("x", "ACGT"))
    fenetre.charger_chemin("A", vide)                           # un échec ne vide pas A
    lire()
    assert fenetre.seqs["A"] == ("x", "ACGT") and fenetre.imports.tache is None


def test_noms_en_double(fenetre, fasta, lire):
    chemin = fasta("d.fa", ("x", "ACGT"), ("x", "ACGA"), ("x", "ACGT"))
    fenetre.importer([chemin])
    lire()
    assert noms(fenetre) == ["x", "x_2"] and "renommée" in fenetre.panneau.note.text()
    assert "Nom d'origine : x" in fenetre.panneau.filtre.index(1, 1).data(Qt.ToolTipRole)
    fenetre.importer([chemin])
    lire()
    assert noms(fenetre) == ["x", "x_2"] and "2 déjà dans la liste" in fenetre.panneau.note.text()


def test_dix_mille_sequences_sans_figer(app, fenetre, fasta):
    chemin = fasta("g.fa", *((f"sequence_{i}", "ACGT" * 75) for i in range(10_000)))
    pire, panneau = 0, fenetre.panneau

    def tourner():
        nonlocal pire
        debut = time.perf_counter()
        app.processEvents()
        pire = max(pire, time.perf_counter() - debut)
    fenetre.importer([chemin])
    while fenetre.imports.tache is not None:
        tourner()
        time.sleep(0.001)
    assert len(fenetre.liste) == 10_000
    for texte in ("9999", "", "sequence_5"):
        debut = time.perf_counter()
        panneau.recherche.setText(texte)
        pire = max(pire, time.perf_counter() - debut)
        tourner()
    for action in (panneau.vue.selectAll, panneau.vue.scrollToBottom, lambda: panneau.utiliser("A"),
                   lambda: fenetre.definir_role("A", fenetre.liste.entrees[5000])):
        debut = time.perf_counter()
        action()
        pire = max(pire, time.perf_counter() - debut)
        tourner()
    print(f"plus long blocage : {pire:.3f} s")
    assert pire < 0.5


# ------------------------------------------------ depuis les outils
def cliquer(page, texte):
    next(b for b in page.findChildren(QPushButton) if b.text().startswith(texte)).click()


def test_proteine_d_un_orf_ou_d_un_cadre(fenetre):
    # brin + : ATG AAA GTT TAA, soit M K V stop, en 3–14
    fenetre.definir_sequence("A", ("gene", "CCATGAAAGTTTAACC"))
    page = fenetre.ouvrir_analyse("orf").onglets.currentWidget()
    from PySide6.QtWidgets import QSpinBox
    page.findChild(QSpinBox).setValue(2)
    cliquer(page, "Chercher")
    cliquer(page, "Ajouter la protéine")
    (e,) = fenetre.panneau.selection()
    assert e.paire == ("gene_ORF_3-14_cadre3", "MKV") and "traduction de gene, ORF 3–14, brin +" in e.origine
    next(c for c in page.findChildren(QComboBox) if c.count() == 6).setCurrentText("3")
    cliquer(page, "Traduire")
    cliquer(page, "Ajouter la protéine")
    cliquer(page, "Ajouter la protéine")                        # deux clics : pas de doublon
    assert [e.paire for e in fenetre.liste.entrees[2:]] == [("gene_cadre3", "MKV*")]
    assert fenetre.seqs["A"][0] == "gene"


@pytest.mark.parametrize("cible, role", [("la liste", None), ("B", "B"), ("C", "C")])
def test_resultat_blast_et_ncbi(app, fenetre, fasta, lire, cible, role):
    chemin = fasta("P1.fasta", ("P1.1", "MKVLW"))
    blast = fenetre.ouvrir_blast()
    assert blast.cible_hit.currentText() == "la liste"
    blast.hit = "P1.1", cible
    blast._liberer = lambda: None
    blast._hit_charge(chemin)
    lire()
    assert noms(fenetre) == ["P1.1"] and "BLAST (blastp), NCBI P1.1" in fenetre.liste.entrees[0].origine
    assert {r for r, e in fenetre.seqs.items() if e} == ({role} if role else set())
    ncbi = fenetre.ouvrir_analyse("recherche_ncbi")._page_ncbi
    ncbi.accession, chemin = "P2.1", fasta("P2.fasta", ("P2.1", "MKVLA"))
    ncbi.cible.setCurrentText(cible)
    ncbi._charge(chemin)
    lire()
    assert noms(fenetre) == ["P1.1", "P2.1"] and fenetre.liste.entrees[1].origine == "NCBI P2.1"


def test_alignement_multiple_depuis_la_selection(app, fenetre, attendre, fasta, lire, monkeypatch):
    recues = []
    monkeypatch.setattr("gui.outils2.aligner_et_decrire", lambda s: recues.append(s) or (s, "essai"))
    for i, s in enumerate(("ACGT", "ACGA", "ACGC")):
        fenetre.definir_sequence("AB"[i % 2], (f"s{i}", s))
    page = fenetre.ouvrir_analyse("msa")._page_msa
    fenetre.panneau.vue.selectAll()
    assert "3 séquences" in page.etat.text()
    page.avec_ab.setChecked(True)                               # A et B sont déjà dans la sélection
    page.aligner()
    attendre(page)
    assert recues == [[("s0", "ACGT"), ("s1", "ACGA"), ("s2", "ACGC")]]
    page.avec_ab.setChecked(False)
    page.charger_fichier(fasta("m.fa", ("s0", "ACGT"), ("t", "MKVLW")))     # ouverture directe d'un multi-FASTA
    lire()
    assert not page.avec_selection.isChecked() and "mélangés" in page.etat.text()
    page.aligner()
    attendre(page)
    assert recues[1] == [("s0", "ACGT"), ("t", "MKVLW")] and noms(fenetre) == ["s0", "s1", "s2", "t"]


def test_phylogenie_depuis_la_selection(app, fenetre, attendre, fasta, lire):
    page = fenetre.ouvrir_analyse("phylogenie")._page_phylo
    for i, s in enumerate(("ACGTACGT", "ACGTACGA", "ACGTTCGA", "ACGTTCCC")):
        fenetre.definir_sequence("A", (f"s{i}", s))
    page.source.setCurrentIndex(2)
    fenetre.panneau.vue.selectAll()
    page.construire()
    attendre(page)
    assert page.newick and all(f"s{i}:" in page.newick for i in range(4))
    page.charger_fichier(fasta("aln.fa", ("a", "AC-T"), ("b", "ACGT"), ("c", "ACGA")))
    lire()
    assert page.source.currentIndex() == 1 and page.alignees.isChecked() and page.newick is None
    # 4 colonnes dont une à gap : le bootstrap, tiré au hasard, refuse environ une fois sur trois (voulu,
    # voir core.phylo.bootstrap). Ce test porte sur l'ouverture du fichier, pas sur le bootstrap.
    page.bootstrap.setValue(0)
    page.construire()
    attendre(page)
    assert page.newick and "a:" in page.newick


# ------------------------------------------------ sessions et disposition
@pytest.mark.parametrize("version, attendus", [
    ("0.1.2", ["a", "b"]), ("0.1.3", ["seq1", "seq1_2", "seq3"]), ("0.2.0", ["seq1", "seq1_2", "seq3"])])
def test_anciennes_sessions(fenetre, version, attendus):
    fenetre.definir_sequence("C", ("reste", "ACGT"))
    assert fenetre.charger_session(str(DONNEES / f"session_v{version}.json"))
    assert noms(fenetre) == attendus
    assert [e and e[0] for e in fenetre.seqs.values()] == (attendus + [None])[:3]
    if version == "0.2.0":
        assert fenetre._trio.isVisible() and "seq3 — 5 aa" in fenetre._trio.label_c.text()
        assert fenetre._trio.longueur_region == 5


def test_session_avec_la_liste(app, fenetre, attendre, tmp_path, monkeypatch):
    chemin = tmp_path / "s.json"
    fenetre.definir_sequence("A", ("x", "ACGT"), "fichier x.fa")
    fenetre.definir_sequence("C", ("x", "ACGA"))
    fenetre.ajouter_calculee("libre", "MKV", "")
    monkeypatch.setattr("gui.session.choisir_sortie", lambda *a: str(chemin))
    fenetre.enregistrer_session()
    attendre(fenetre)
    d = json.loads(chemin.read_text(encoding="utf-8"))
    assert d["sequences"]["C"] == {"id": "x_2", "sequence": "ACGA"} and str(tmp_path) not in chemin.read_text("utf-8")
    fenetre.definir_sequence("A", ("autre", "GGGG"))
    for reponse, attendu in ((False, ["x", "x_2", "libre", "autre"]), (True, ["x", "x_2", "libre"])):
        monkeypatch.setattr(fenetre, "confirmer_remplacement", lambda n: reponse)
        fenetre.ouvrir_fichier_session(str(chemin))
        attendre(fenetre)
        assert noms(fenetre) == attendu
    assert fenetre.seqs == {"A": ("x", "ACGT"), "B": None, "C": ("x_2", "ACGA")}
    assert fenetre.liste.entrees[0].origine == "fichier x.fa" and getattr(fenetre, "_trio", None) is None


def test_largeur_et_repli_memorises(app, fenetre):
    from gui.fenetre import Fenetre
    fenetre.resize(1200, 700)
    fenetre.partage.setSizes([350, 850])
    app.processEvents()
    largeur = fenetre.partage.sizes()[0]
    assert largeur > 300
    fenetre.actions["liste"].trigger()
    assert fenetre.panneau.isHidden() and fenetre.b_deplier.isVisible() and not fenetre.actions["liste"].isChecked()
    fenetre.close()
    f = Fenetre()
    f.show()
    app.processEvents()
    assert f.panneau.isHidden()
    f.resize(1200, 700)                     # l'écran virtuel (800 points) ne laisse pas la place de 350
    app.processEvents()
    f.b_deplier.click()
    app.processEvents()
    assert abs(f.partage.sizes()[0] - largeur) <= 3 and f.actions["liste"].isChecked()
    f.close()


def test_tient_sur_un_ecran_de_portable(app, fenetre):
    """1366 × 768 à 125 % : 1093 × 614 points, moins la barre des tâches et le titre de la fenêtre."""
    long = "assemblage_Trinity_DN1000_c115_g5_i1_len_247_path_31015"
    for role in "ABC":
        fenetre.definir_sequence(role, (long + role, "MKVLWAAGTT" * 4))
    fenetre.lancer_alignement()
    assert jusqu_a(app, lambda: not fenetre._occupe, 30)
    fenetre.resize(1093, 534)
    app.processEvents()
    assert (fenetre.width(), fenetre.height()) == (1093, 534)
    assert fenetre.separateur.orientation() == Qt.Horizontal and fenetre.canvas.height() >= 200
    assert fenetre.panneau.vue.height() >= 200
    fenetre.resize(1093, 900)
    app.processEvents()
    assert fenetre.separateur.orientation() == Qt.Vertical


def test_scenario_de_la_liste(fenetre, attendre):
    demo = fenetre.ouvrir_demo()
    demo.liste.setCurrentRow(demo.liste.count() - 1)
    demo.lancer()
    assert noms(fenetre) == ["trx_hp", "trx_sa", "m1", "m2", "m1_2"] and set(fenetre.seqs.values()) == {None}
    for nom, role in (("m1", "A"), ("m2", "B")):
        fenetre.panneau.choisir(fenetre.liste.trouver(nom))
        fenetre.panneau.utiliser(role)
    fenetre.lancer_alignement()
    attendre(fenetre)
    assert "score : 31.5" in fenetre.sortie.toPlainText()


def test_l_alignement_affiche_dit_quelles_sequences_il_compare(fenetre, attendre):
    """Changer A ne prend qu'une touche : l'ancien résultat ne doit pas passer pour celui du nouveau A."""
    fenetre.definir_sequence("A", ("mm_x", "ACGTACGT"))
    fenetre.definir_sequence("B", ("hs<y>", "ACGTACGA"))
    fenetre.lancer_alignement()
    attendre(fenetre)
    fenetre.definir_sequence("A", ("autre", "GGGG"))
    assert "A : mm_x | B : hs<y>" in fenetre.sortie.toPlainText()


def test_exemples_dans_le_menu_aide(fenetre):
    menus = {a.text().replace("&", ""): [e.text().replace("&", "") for e in a.menu().actions()]
             for a in fenetre.menuBar().actions()}
    assert "Exemples…" in menus["Aide"] and not any("Exemples" in e or "Scénarios" in e for e in menus["Analyses"])
    fenetre.actions["exemples"].trigger()
    assert fenetre._demo.isVisible() and fenetre._demo.windowTitle() == "Exemples"


def test_ancienne_session_avec_la_fenetre_des_scenarios(fenetre, tmp_path):
    """Elle s'appelait « Scénarios » jusqu'à la v0.2 ; dans le fichier, son nom est resté « demo »."""
    d = json.loads((DONNEES / "session_v0.2.0.json").read_text(encoding="utf-8"))
    d["fenetres"] = {"demo": None, "cours": "E-value / bit-score"}
    chemin = tmp_path / "s.json"
    chemin.write_text(json.dumps(d), encoding="utf-8")
    assert fenetre.charger_session(str(chemin))
    assert fenetre._demo.isVisible() and fenetre._cours.onglets.tabText(fenetre._cours.onglets.currentIndex()) == \
        "E-value / bit-score"
