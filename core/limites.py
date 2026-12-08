"""Taille des alignements : un alignement remplit une matrice de n × m cellules, quel que soit
le mode (le local coûte autant que le global). Mesuré avec Biopython : 1e8 cellules ≈ 2 s et
220 Mo de mémoire. Logique pure, sans Qt."""

CELLULES_AVERTISSEMENT = 10_000_000     # au-delà : confirmation
CELLULES_REFUS = 100_000_000            # au-delà : refus
CELLULES_DOTPLOT = 25_000_000           # au-delà : pas de dotplot (matrice complète, ~75 Mo)


def evaluer(longueur_a, longueur_b):
    """("ok", ""), ("avertir", message) ou ("refuser", message)."""
    cellules = longueur_a * longueur_b
    if cellules <= CELLULES_AVERTISSEMENT:
        return "ok", ""
    taille = f"{longueur_a} × {longueur_b} = {cellules:.1e} cellules"
    if cellules > CELLULES_REFUS:
        return "refuser", (
            f"Séquences trop longues à aligner ({taille}, maximum {CELLULES_REFUS:.0e}).\n\n"
            "Extrais la région qui t'intéresse, puis fais-en un alignement local ou un dotplot. "
            "Pour chercher des ressemblances sur toute la longueur, utilise BLAST.")
    conseil = "le mode local suffit si seule une région se ressemble"
    if cellules <= CELLULES_DOTPLOT:
        conseil += ", et un dotplot donne une vue d'ensemble"
    return "avertir", (f"Grand alignement ({taille}) : il peut prendre du temps et de la "
                       f"mémoire.\n\nÀ savoir : {conseil}.")


def pire_paire(longueurs):
    """Les deux plus grandes longueurs : la paire la plus coûteuse d'une comparaison."""
    return tuple(sorted(longueurs)[-2:])
