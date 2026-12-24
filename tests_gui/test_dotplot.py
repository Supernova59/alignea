"""Orientation des dotplots : A en colonnes, B en lignes, position 1 en haut à gauche, même échelle."""
import matplotlib.image
import numpy as np
import pytest

# fenêtre 3 : un seul mot commun, ACG, en position 4 de A et 1 de B
A, B = ("sa", "TTTACG"), ("sb", "ACGT")


def verifier(ax, nom_a="sa", nom_b="sb", colonnes=4, lignes=2):
    ax.figure.canvas.draw()
    assert nom_a in ax.get_xlabel() and nom_b in ax.get_ylabel()
    assert ax.get_xlim() == (0.5, colonnes + 0.5) and ax.get_ylim() == (lignes + 0.5, 0.5)
    pixels = np.asarray(ax.figure.canvas.buffer_rgba())[..., 0]

    def noir(x, y):
        px, py = ax.transData.transform((x, y))
        return pixels[pixels.shape[0] - 1 - int(py), int(px)] < 100
    assert [(x, y) for x in range(1, colonnes + 1) for y in range(1, lignes + 1) if noir(x, y)] == [(4, 1)]
    (x0, y0), (x1, y1) = ax.transData.transform([(1, 1), (2, 2)])
    assert x1 > x0 and y1 < y0 and abs((x1 - x0) - (y0 - y1)) < 0.01


def test_fenetre_principale_et_export(fenetre, attendre, tmp_path, monkeypatch):
    fenetre.definir_sequence("A", A)
    fenetre.definir_sequence("B", B)
    fenetre.spin.setValue(3)
    fenetre.seuil.setValue(3)
    fenetre.tracer()
    attendre(fenetre)
    verifier(fenetre.figure.axes[0])
    sortie = tmp_path / "d.png"
    monkeypatch.setattr("gui.exports.QFileDialog.getSaveFileName", lambda *a: (str(sortie), ""))
    fenetre.exporter_dotplot()
    # l'image exportée : la case noire est dans le quart haut droit
    image = matplotlib.image.imread(sortie)[..., 0]
    y, x = np.nonzero(_plus_gros_bloc_noir(image))
    assert x.mean() > image.shape[1] / 2 and y.mean() < image.shape[0] / 2


def _plus_gros_bloc_noir(image, cote=15):
    """Pixels au centre d'un carré entièrement noir : ni le texte, ni les traits des axes."""
    noir = np.pad((image < 0.2).astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    return (noir[cote:, cote:] - noir[:-cote, cote:] - noir[cote:, :-cote] + noir[:-cote, :-cote]) == cote ** 2


@pytest.mark.parametrize("paire, nom_a, nom_b", [("A–B", "sa", "sb"), ("A–C", "sa", "sc")])
def test_comparaison_abc(app, fenetre, attendre, paire, nom_a, nom_b):
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    fenetre.definir_sequence("A", A)
    fenetre.definir_sequence("B", B)
    fenetre.spin.setValue(3)
    fenetre.seuil.setValue(3)
    trio = fenetre.ouvrir_trio()
    trio.definir_c(("sc", B[1]))
    trio.comparer()
    attendre(trio)
    i = next(i for i in range(trio.onglets.count()) if trio.onglets.tabText(i) == paire)
    trio.onglets.setCurrentIndex(i)
    app.processEvents()
    verifier(trio.onglets.widget(i).findChild(FigureCanvasQTAgg).figure.axes[0], nom_a, nom_b)
