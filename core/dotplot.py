import numpy as np


def dotplot(seq_a, seq_b, fenetre=1, seuil=None):
    """Matrice booléenne (len(a)-fenetre+1, len(b)-fenetre+1).
    Une case est True si au moins `seuil` positions sur `fenetre` sont identiques
    le long de la diagonale (seuil = fenetre par défaut : correspondance exacte)."""
    if fenetre < 1:
        raise ValueError("fenetre doit être >= 1")
    seuil = fenetre if seuil is None else seuil
    a = np.frombuffer(seq_a.upper().encode(), dtype=np.uint8)
    b = np.frombuffer(seq_b.upper().encode(), dtype=np.uint8)
    n, m = len(a) - fenetre + 1, len(b) - fenetre + 1
    if n <= 0 or m <= 0:
        raise ValueError("fenetre plus grande qu'une des séquences")
    egal = a[:, None] == b[None, :]
    score = np.zeros((n, m), dtype=np.int16)
    for k in range(fenetre):
        score += egal[k:k + n, k:k + m]
    return score >= seuil


def reduire(matrice, lignes_max, colonnes_max):
    """Réduit une matrice booléenne à au plus lignes_max × colonnes_max cases par blocs :
    un bloc est vrai si au moins une de ses cases l'est (une diagonale d'une case de large
    reste visible). Retourne la matrice telle quelle si elle tient déjà."""
    n, m = matrice.shape
    fy = max(1, -(-n // max(1, int(lignes_max))))
    fx = max(1, -(-m // max(1, int(colonnes_max))))
    if fy == 1 and fx == 1:
        return matrice
    plein = np.zeros((-(-n // fy) * fy, -(-m // fx) * fx), dtype=bool)
    plein[:n, :m] = matrice
    return plein.reshape(plein.shape[0] // fy, fy, plein.shape[1] // fx, fx).any(axis=(1, 3))


def tracer_dotplot(matrice, ax, nom_a="séquence A", nom_b="séquence B"):
    """Dessine la matrice sur un axe matplotlib (aucune dépendance à PySide6 ni import de
    matplotlib ici). Cases vraies en noir. La matrice est d'abord réduite à la taille de
    l'axe en pixels (sinon l'affichage saute des lignes et efface les diagonales), et
    l'échelle est fixée à [0, 1] (sinon une matrice sans case vraie s'affiche toute noire)."""
    n, m = matrice.shape
    try:
        boite = ax.get_window_extent()
        largeur, hauteur = boite.width, boite.height
    except Exception:
        largeur = hauteur = 800
    image = reduire(matrice, hauteur, largeur)
    ax.imshow(image.astype(np.uint8), cmap="gray_r", vmin=0, vmax=1, aspect="auto",
              interpolation="nearest", origin="lower",
              extent=(-0.5, m - 0.5, -0.5, n - 0.5))
    ax.set_xlabel(nom_b)
    ax.set_ylabel(nom_a)
