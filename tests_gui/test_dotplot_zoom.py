"""Dotplot de la fenêtre principale : zoom, déplacement, survol, diagonale, export ; à la souris puis au clavier."""
import matplotlib.image
import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QFontMetrics, QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from conftest import jusqu_a
from gui.dotplot import MARGE_HAUT

# GATTACA : 4 à 10 dans A, 2 à 8 dans B ; TGTAATC, son complément inverse, est en 3 à 9 dans RC
A, B, RC = "CCCGATTACAGG", "TGATTACAT", "AATGTAATCA"


def tracer(f, attendre, a, b, fenetre=3, seuil=None, inverse=False):
    f.definir_sequence("A", a)
    f.definir_sequence("B", b)
    f.spin.setValue(fenetre)
    f.seuil.setValue(seuil or fenetre)
    f.chk_rc.setChecked(inverse)
    f.tracer()
    attendre(f)
    return f.canvas


def point(canvas, x, y):
    """Pixel du centre de la case (position en A, ligne)."""
    px, py = canvas.vue.vers_pixels(x, y)
    return QPoint(round(px + canvas._marge_gauche), round(py + MARGE_HAUT))


def molette(canvas, ici, crans):
    QApplication.sendEvent(canvas, QWheelEvent(QPointF(ici), QPointF(canvas.mapToGlobal(ici)), QPoint(), QPoint(0, 120 * crans),
                                               Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))


def survoler(canvas, ici, boutons=Qt.NoButton, touches=Qt.NoModifier):
    """QTest.mouseMove passe par le curseur du système : à 150 %, l'événement n'arrive pas toujours."""
    QApplication.sendEvent(canvas, QMouseEvent(QEvent.MouseMove, QPointF(ici), QPointF(canvas.mapToGlobal(ici)),
                                               Qt.NoButton, boutons, touches))


def glisser(canvas, depart, arrivee, touches=Qt.NoModifier):
    QTest.mousePress(canvas, Qt.LeftButton, touches, depart)
    for i in range(1, 5):
        survoler(canvas, depart + (arrivee - depart) * i / 4, Qt.LeftButton, touches)
    QTest.mouseRelease(canvas, Qt.LeftButton, touches, arrivee)


def noires(canvas):
    """Cases noires visibles, lues sur les pixels réellement dessinés au centre de chaque case."""
    canvas.redessiner()
    canvas.draw()
    pixels, ratio = np.asarray(canvas.buffer_rgba())[..., :3].max(axis=2), canvas.device_pixel_ratio
    x0, x1, y0, y1 = canvas.vue.etendue
    trouvees = set()
    for x in range(int(np.ceil(x0)), int(x1) + 1):
        for y in range(int(np.ceil(y0)), int(y1) + 1):
            p = point(canvas, x, y)
            if pixels[int(p.y() * ratio), int(p.x() * ratio)] < 100:
                trouvees.add((x, y))
    return trouvees


@pytest.fixture
def grand(fenetre, attendre):
    """800 × 800 au hasard, avec un segment commun de 120 lettres : 301 à 420 dans A, 501 à 620 dans B."""
    r = np.random.default_rng(7)
    a, b = ("".join(r.choice(list("ACGT"), 800)) for _ in "ab")
    b = b[:500] + a[300:420] + b[620:]
    # les lettres voisines du segment diffèrent : il s'arrête exactement là
    b = b[:499] + ("A" if a[299] != "A" else "C") + b[500:620] + ("A" if a[420] != "A" else "C") + b[621:]
    fenetre.resize(1180, 820)
    fenetre.activateWindow()
    return tracer(fenetre, attendre, ("a", a), ("b", b), 12)


# ------------------------------------------------ souris
def test_molette_sur_le_pointeur_et_deplacement(app, grand):
    c = grand
    assert c.vue.entiere and not c.window().dot.b_entiere.isEnabled()
    ici = point(c, 360, 560)
    avant = c.vue.vers_positions(*c._pixel(ici))
    molette(c, ici, 8)
    assert not c.vue.entiere and np.allclose(c.vue.vers_positions(*c._pixel(ici)), avant)
    assert np.isclose(c.vue._echelle_entiere / c.vue.echelle, 1.25 ** 8)
    survoler(c, point(c, 360, 560))              # une case fait maintenant plus d'un pixel
    assert c.vue.echelle < 1 and f"A 360 : {c.resultat.a[359]}   B 560 : {c.resultat.a[359]}" in c.window().dot.survol.text()
    # la position saisie suit la souris, sans choisir de diagonale
    glisser(c, ici, ici + QPoint(-60, 40))
    assert np.allclose(c.vue.vers_positions(*c._pixel(ici + QPoint(-60, 40))), avant) and c.diagonale is None
    app.processEvents()
    ax, = c.figure.axes
    x0, x1, y0, y1 = c.vue.etendue
    assert np.allclose(ax.get_xlim(), (x0, x1)) and np.allclose(ax.get_ylim(), (y1, y0))
    (ax0, ay0), (ax1, ay1) = ax.transData.transform([(x0, y0), (x0 + 10, y0 + 10)])
    assert abs((ax1 - ax0) - (ay0 - ay1)) < 0.01                    # même échelle sur les deux axes
    c.window().dot.b_entiere.click()
    assert c.vue.entiere


def test_le_zoom_montre_chaque_case(grand):
    """À fort grossissement, les pixels noirs sont exactement les cases vraies ; la vue d'ensemble les regroupe."""
    c = grand
    c.vue.montrer(295, 325, 495, 525)
    attendues = {(x, y) for x in range(295, 326) for y in range(495, 526)
                 if c.resultat.a[x - 1:x + 11] == c.resultat.b_lue[y - 1:y + 11]}
    assert {(301 + i, 501 + i) for i in range(25)} <= attendues
    assert {p for p in noires(c) if 295 <= p[0] <= 325 and 495 <= p[1] <= 525} == attendues


@pytest.mark.parametrize("bouton", [False, True])
def test_zoom_sur_une_zone(app, grand, bouton):
    c = grand
    if bouton:
        c.window().dot.b_zone.click()
    glisser(c, point(c, 420, 620), point(c, 300, 500), Qt.NoModifier if bouton else Qt.ShiftModifier)
    x0, x1, y0, y1 = c.vue.etendue
    assert x0 <= 301 and x1 >= 419 and y0 <= 501 and y1 >= 619 and y1 - y0 < 135
    assert c.zone is None and not c.window().dot.b_zone.isChecked()
    glisser(c, point(c, 350, 560), point(c, 360, 560))              # le glissé suivant déplace de nouveau
    assert c.zone is None


def test_clic_sur_une_diagonale_et_extraction(app, fenetre, grand):
    c, dot = grand, fenetre.dot
    assert dot.detail.isHidden()
    QTest.mouseClick(c, Qt.LeftButton, Qt.NoModifier, point(c, 350, 552))       # à 2 cases de la diagonale
    assert c.diagonale == (301, 420, 501, 620) and dot.detail.isVisible()
    assert "A 301–420, B 501–620 ; 120 lettres identiques sur 120 (100 %)" in dot.resume.text()
    segment = c.resultat.a[300:420]
    assert dot.texte.toPlainText() == f"A 301 {segment} 420\n      {'|' * 120}\nB 501 {segment} 620"
    app.processEvents()
    ligne, = c.figure.axes[0].lines
    assert ligne.get_xydata().tolist() == [[301, 501], [409, 609]]              # la dernière fenêtre commence en 409
    dot.b_extraire.click()
    extraction = fenetre._extraction
    assert [(x.debut.text(), x.fin.text()) for x in extraction.champs] == [("301", "420"), ("501", "620")]
    extraction.b_ajouter.click()
    assert [e.paire for e in fenetre.panneau.selection()] == [("a_301-420", segment), ("b_501-620", segment)]
    assert fenetre.seqs["A"][0] == "a" and fenetre._extraction is None
    QTest.mouseClick(c, Qt.LeftButton, Qt.NoModifier, point(c, 700, 100))       # loin de tout
    assert c.diagonale is None and dot.detail.isHidden()


def test_complement_inverse(app, fenetre, attendre):
    """Positions et lettres comptées à la main sur la séquence B d'origine."""
    c = tracer(fenetre, attendre, ("a", A), ("b", RC), inverse=True)
    # ligne 2 du dessin : position 9 de RC, un C, lu G sur l'autre brin, face au G en 4 de A
    survoler(c, point(c, 4, 2))
    assert fenetre.dot.survol.text() == "A 4 : G   B 9 : C (complément : G)"
    ax = c.figure.axes[0]
    ecrites = dict(zip(ax.get_yticks(), (t.get_text() for t in ax.get_yticklabels())))
    justes = {1: "10", 2: "9", 3: "8", 4: "7", 5: "6", 6: "5", 7: "4", 8: "3"}
    assert len(ecrites) >= 4 and ecrites.items() <= justes.items()          # une sur deux si le dessin est petit
    QTest.mouseClick(c, Qt.LeftButton, Qt.NoModifier, point(c, 5, 3))
    assert "A 4–10, B 3–9 (complément inverse) ; 7 lettres identiques sur 7" in fenetre.dot.resume.text()
    assert fenetre.dot.texte.toPlainText() == "A 4 GATTACA 10\n    |||||||\nB 9 GATTACA 3"
    fenetre.dot.b_extraire.click()
    fenetre._extraction.b_ajouter.click()
    assert [e.paire for e in fenetre.liste.entrees[2:]] == [("a_4-10", "GATTACA"), ("b_3-9_rc", "GATTACA")]


def test_b_change_apres_le_calcul(fenetre, attendre):
    """Le survol et l'extraction portent toujours sur les séquences comparées, avec leur casse."""
    c = tracer(fenetre, attendre, ("a", A), ("b", B.lower()))
    fenetre.definir_sequence("B", ("autre", "GGGGGGGGGGGG"))
    fenetre.chk_rc.setChecked(True)
    c.choisir(4, 2)
    fenetre.dot.extraire()
    fenetre._extraction.ajouter()
    assert fenetre.liste.entrees[-1].paire == ("b_2-8", "gattaca") and fenetre.perime.isVisible()


# ------------------------------------------------ clavier seul
def test_tout_au_clavier(app, fenetre, grand):
    c = grand
    c.setFocus()
    assert jusqu_a(app, c.hasFocus)

    def touche(t, touches=Qt.NoModifier, fois=1):
        for _ in range(fois):
            QTest.keyClick(c, t, touches)

    def aller(x, y):
        """Avec les seules flèches, jusqu'à moins d'un pas de la case."""
        for axe, plus, moins, but in ((0, Qt.Key_Right, Qt.Key_Left, x), (1, Qt.Key_Down, Qt.Key_Up, y)):
            pas = max(1, round(10 * c.vue.echelle))
            while abs(c.curseur[axe] - but) > pas / 2:
                touche(plus if c.curseur[axe] < but else moins)
    touche(Qt.Key_Right)                                            # la première flèche montre le curseur
    assert c.curseur and str(c.curseur[0]) in fenetre.dot.survol.text()
    aller(350, 550)
    touche(Qt.Key_Return)
    assert c.diagonale == (301, 420, 501, 620)
    touche(Qt.Key_Plus, Qt.ShiftModifier, 6)
    assert not c.vue.entiere
    avant = c.vue.etendue
    touche(Qt.Key_Right, Qt.ControlModifier)
    assert c.vue.x0 > avant[0] and c.vue.y0 == avant[2]
    touche(Qt.Key_Minus)
    touche(Qt.Key_Home)
    assert c.vue.entiere
    aller(300, 500)
    depart = c.curseur
    touche(Qt.Key_Right, Qt.ShiftModifier, 5)
    touche(Qt.Key_Down, Qt.ShiftModifier, 5)
    assert c.zone == (depart, c.curseur)
    fin = c.curseur
    touche(Qt.Key_Return)
    x0, x1, y0, y1 = c.vue.etendue
    assert c.zone is None and x0 < depart[0] < fin[0] < x1 and y0 < depart[1] < fin[1] < y1 and not c.vue.entiere
    touche(Qt.Key_Escape)
    assert c.diagonale is None
    # à fort grossissement, une flèche avance d'une lettre et la vue suit
    c.vue.zoomer(1e6)
    x = c.curseur[0]
    touche(Qt.Key_Right, fois=60)
    assert c.curseur[0] == x + 60 and c.vue.etendue[0] < x + 60 < c.vue.etendue[1]
    # les boutons et l'extraction se rejoignent avec Tab
    c.choisir(350, 550)
    atteints = set()
    for _ in range(40):
        QTest.keyClick(app.focusWidget(), Qt.Key_Tab)
        atteints.add(app.focusWidget())
    assert {fenetre.dot.b_extraire, fenetre.dot.b_plus, fenetre.dot.b_agrandir, c} <= atteints


# ------------------------------------------------ place occupée
def test_seul_le_dotplot_prend_toute_la_place(app, fenetre, grand, attendre):
    c = grand
    app.processEvents()
    assert fenetre.sortie.isHidden() and c.height() > 0.85 * fenetre.zone.height()
    fenetre.definir_sequence("A", ("a", "ACGT" * 30))               # un alignement court suffit
    fenetre.definir_sequence("B", ("b", "ACGT" * 30))
    fenetre.lancer_alignement()
    attendre(fenetre)
    assert fenetre.sortie.isVisible() and fenetre.dot.height() >= 0.7 * fenetre.separateur.height()
    seule = c.height()
    fenetre.actions["agrandir"].trigger()
    app.processEvents()
    assert c.height() > 1.8 * seule and fenetre.sortie.isHidden() and fenetre.commandes.isHidden()
    fenetre.actions["agrandir"].trigger()                           # une seconde fois : l'alignement
    app.processEvents()
    assert fenetre.dot.isHidden() and fenetre.sortie.height() > 0.9 * fenetre.zone.height()
    fenetre.actions["retablir"].trigger()
    assert fenetre.dot.isVisible() and fenetre.sortie.isVisible() and fenetre.commandes.isVisible()
    fenetre.dot.b_agrandir.click()
    assert fenetre.commandes.isHidden() and fenetre.dot.b_agrandir.text() == "Réduire"
    c.setFocus()
    c.oublier_diagonale()
    c.curseur = None
    QTest.keyClick(c, Qt.Key_Escape)
    assert fenetre.commandes.isVisible() and fenetre.dot.b_agrandir.text() == "Agrandir"


@pytest.fixture(params=[0, 17, 21], ids=["police par défaut", "ligne de 17 px", "ligne de 21 px"])
def police(app, request):
    """Hauteur de ligne imposée : 14 px avec DejaVu 9 points, jusqu'à 21 avec d'autres polices ou tailles."""
    avant, police = app.font(), app.font()
    while QFontMetrics(police).height() < request.param:
        police.setPointSizeF(police.pointSizeF() + 0.25)
    app.setFont(police)
    yield
    app.setFont(avant)


def test_ecran_de_portable(app, police, fenetre, grand):
    c = grand
    assert fenetre.labels["A"].isVisible()
    for _ in range(2):          # une grande fenêtre a un minimum plus haut : le second essai atteint la taille demandée
        fenetre.resize(1093, 534)
        app.processEvents()
    assert not fenetre.labels["A"].isVisible() and "a (800 pb)" in fenetre.etat_seqs.text()
    assert fenetre.height() == 534 and c.height() >= 230
    c.choisir(350, 550)
    app.processEvents()
    assert fenetre.height() == 534 and c.height() >= 230 and fenetre.dot.texte.isVisible()
    fenetre.actions["agrandir"].trigger()
    app.processEvents()
    assert fenetre.height() == 534 and c.height() >= 330 and fenetre.dot.texte.isVisible()
    fenetre.resize(1180, 820)                                       # grande fenêtre : réglages comme avant
    fenetre.actions["retablir"].trigger()
    app.processEvents()
    assert fenetre.labels["A"].isVisible()


# ------------------------------------------------ calcul long, refus, export
def test_annuler_le_calcul(app, fenetre, attendre, monkeypatch):
    tracer(fenetre, attendre, ("a", A), ("b", B))
    ancien = fenetre.canvas.resultat

    def lent(a, b, fenetre, seuil, annule):
        assert jusqu_a_annulation(annule)
    monkeypatch.setattr("gui.fenetre.calculer", lent)
    fenetre.btn_dot.click()
    assert not fenetre.btn_dot.isEnabled()                          # rien ne clignote pour un calcul bref
    assert jusqu_a(app, lambda: fenetre.btn_dot.text() == "Annuler" and fenetre.btn_dot.isEnabled())
    assert not fenetre.btn_align.isEnabled()
    fenetre.btn_dot.click()
    attendre(fenetre)
    assert fenetre.btn_dot.text() == "Dotplot" and fenetre.btn_dot.isEnabled()
    assert "annulé" in fenetre.statusBar().currentMessage() and fenetre.canvas.resultat is ancien


def test_un_dotplot_demande_pendant_un_autre_calcul_est_ignore(fenetre, attendre):
    fenetre.definir_sequence("A", ("a", A))
    fenetre.definir_sequence("B", ("b", B))
    fenetre.lancer_alignement()
    fenetre.tracer()
    assert fenetre._annuler_dot is None and fenetre.btn_dot.text() == "Dotplot"
    attendre(fenetre)
    assert fenetre.contexte_dot is None and fenetre.sortie.isVisible()


def jusqu_a_annulation(annule):
    import time
    fin = time.monotonic() + 20
    while not annule() and time.monotonic() < fin:
        time.sleep(0.005)
    return annule()


def test_vingt_mille_lettres_sans_figer(app, fenetre):
    import time
    r = np.random.default_rng(1)
    for role in "AB":
        fenetre.definir_sequence(role, (role, "".join(r.choice(list("ACGT"), 20_000))))
    fenetre.tracer()
    pire, fin = 0, time.monotonic() + 60
    while fenetre.contexte_dot is None and time.monotonic() < fin:
        t = time.perf_counter()
        app.processEvents()
        pire = max(pire, time.perf_counter() - t)
        time.sleep(0.001)
    c = fenetre.canvas
    assert c.resultat.points.bits.nbytes < 51e6
    gestes = []
    for i in range(10):                                             # vue entière, donc le dessin le plus coûteux
        t = time.perf_counter()
        molette(c, QPoint(c.width() // 2, c.height() // 2), 1 if i % 2 else -1)
        c.redessiner()
        c.draw()
        gestes.append(time.perf_counter() - t)
    print(f"plus long blocage {pire:.3f} s ; un geste {np.median(gestes):.3f} s")
    assert pire < 0.5 and np.median(gestes) < 0.25


def boite(fenetre):
    b, = [b for b in fenetre.findChildren(QMessageBox) if b.isVisible()]
    return b


@pytest.mark.parametrize("calcul, n", [("tracer", 20_001), ("lancer_alignement", 10_001)])
def test_le_refus_ouvre_l_extraction(app, fenetre, calcul, n):
    fenetre.definir_sequence("A", ("a", "ACGTT" * 4_000 + "A"))
    fenetre.definir_sequence("B", ("b", "C" + "ACGTT" * (n // 5)))
    if calcul == "lancer_alignement":
        fenetre.definir_sequence("A", ("a2", "ACGTT" * 2_000))
    getattr(fenetre, calcul)()
    b = boite(fenetre)
    assert "trop longues" in b.text() and "xtrais" in b.text()
    next(x for x in b.buttons() if x.text() == "Extraire une région…").click()
    extraction = fenetre._extraction
    assert extraction.isVisible() and [x.demande.nom[0] for x in extraction.champs] == ["a", "b"]
    assert not extraction.b_ajouter.isEnabled()                     # aucune position proposée au hasard


def test_export_de_la_vue_entiere_ou_de_la_zone(app, fenetre, attendre, tmp_path, monkeypatch):
    fenetre.resize(1180, 820)
    # une même séquence des deux côtés, B sans ses 100 dernières lettres : 197 colonnes, 97 lignes
    lettres = "".join(np.random.default_rng(3).choice(list("ACGT"), 200))
    c = tracer(fenetre, attendre, ("nom_de_a", lettres), ("nom_de_b", lettres[:100]), 4)
    c.vue.montrer(40, 49, 40, 49)
    demandes = []

    def exporter(choix, extension):
        chemin = tmp_path / f"{choix}{extension}"
        monkeypatch.setattr(fenetre, "demander_etendue", lambda: demandes.append(1) or choix)
        monkeypatch.setattr("gui.exports.choisir_sortie", lambda *a: str(chemin))
        fenetre.exporter_dotplot()
        return chemin
    assert not exporter(None, ".png").exists() and len(demandes) == 1
    zone, entiere = ((matplotlib.image.imread(exporter(x, ".png"))[..., :3].max(axis=2) < 0.2).mean()
                     for x in ("zone", "entiere"))
    assert zone > 2 * entiere > 0                                   # la diagonale, vue de plus près, est plus épaisse
    assert "<svg" in exporter("zone", ".svg").read_text(encoding="utf-8") and len(demandes) == 4
    for figure, etendue in ((fenetre.dot.figure_export(True), c.vue.etendue),
                            (fenetre.dot.figure_export(), (0.5, 197.5, 0.5, 97.5))):
        ax, = figure.axes
        assert np.allclose([*ax.get_xlim(), *reversed(ax.get_ylim())], etendue) and ax.get_xlabel() == "nom_de_a"
    c.vue_entiere()
    exporter("zone", ".png")
    assert len(demandes) == 4                                       # vue entière : rien à demander
