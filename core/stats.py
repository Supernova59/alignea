import math

from Bio.Align import substitution_matrices

MATRICES = ("BLOSUM80", "BLOSUM62", "BLOSUM45")


def evalue(bits, m, n):
    """E-value d'un score normalisé en bits : E = m · n · 2^(-S') (Karlin & Altschul).
    m : longueur de la requête, n : taille de la banque."""
    return m * n * 2.0 ** (-bits)



def score_en_bits(score, lam=0.267, k=0.041):
    """Score brut -> score normalisé en bits : S' = (λ·S - ln K) / ln 2.
    Défaut : λ et K de BLAST pour BLOSUM62, gap 11/1."""
    if lam <= 0 or k <= 0:
        raise ValueError("lambda et K doivent être positifs")
    return (lam * score - math.log(k)) / math.log(2)

def bits_pour_evalue(e, m, n):
    """Score normalisé (en bits) nécessaire pour obtenir une E-value donnée."""
    if e <= 0 or m <= 0 or n <= 0:
        raise ValueError("e, m et n doivent être positifs")
    return math.log2(m * n / e)


def pvalue(e):
    """p = 1 - exp(-E) : probabilité d'au moins un score aussi bon par hasard."""
    return -math.expm1(-e)


def bareme_adn(identite):
    """Barème nucléotidique (match, mismatch) en log-odds pour un % d'identité attendu
    (fraction entre 0,25 exclu et 1 exclu), bases équiprobables.
    Ex. 0,75 -> (1,585 ; -1,585), comme dans le cours."""
    if not 0.25 < identite < 1:
        raise ValueError("l'identité doit être comprise entre 0,25 et 1 (exclus)")
    return math.log2(4 * identite), math.log2(4 * (1 - identite) / 3)


def choisir_matrice(identite_pct):
    """Matrice BLOSUM adaptée au % d'identité observé lors d'un premier alignement
    (BLOSUM62). Seuils indicatifs : >= 70 % -> BLOSUM80 ; 45-70 % -> BLOSUM62 ; sinon BLOSUM45."""
    if identite_pct >= 70:
        return "BLOSUM80"
    if identite_pct >= 45:
        return "BLOSUM62"
    return "BLOSUM45"


def pourcentage_similarite(ligne_a, ligne_b, matrice="BLOSUM62"):
    """% de colonnes (sur la longueur de l'alignement) dont le score de substitution est positif."""
    if not ligne_a:
        return 0.0
    m = substitution_matrices.load(matrice)
    positives = 0
    for x, y in zip(ligne_a.upper(), ligne_b.upper()):
        if x == "-" or y == "-":
            continue
        try:
            if m[x][y] > 0:
                positives += 1
        except (KeyError, IndexError):
            pass
    return 100.0 * positives / len(ligne_a)
