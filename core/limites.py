"""Taille des alignements : un alignement remplit une matrice de n × m cellules, quel que soit
le mode (le local coûte autant que le global). Mesuré avec Biopython : 1e8 cellules ≈ 2 s et
220 Mo de mémoire. Logique pure, sans Qt."""

CELLULES_AVERTISSEMENT = 10_000_000     # au-delà : confirmation
CELLULES_REFUS = 100_000_000            # au-delà : refus
CELLULES_DOTPLOT = 400_000_000          # au-delà : pas de dotplot (20 000 × 20 000 : 50 Mo, 0,2 s)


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
    return "avertir", (f"Grand alignement ({taille}) : il peut prendre du temps et de la "
                       "mémoire.\n\nÀ savoir : le mode local suffit si seule une région se ressemble, et un dotplot "
                       "donne une vue d'ensemble.")


def refus_dotplot(longueur_a, longueur_b):
    """Message quand le dotplot dépasse CELLULES_DOTPLOT."""
    return (f"Séquences trop longues pour un dotplot ({longueur_a} × {longueur_b} = {longueur_a * longueur_b:.1e} cases, "
            f"maximum {CELLULES_DOTPLOT:.0e}, soit 20 000 × 20 000).\n\n"
            "Extrais une région d'une des deux séquences, puis relance le dotplot.")


def a_raccourcir(longueurs, maximum):
    """[bool] : les séquences plus longues que le côté du plus grand carré permis (20 000 pour un dotplot, 10 000 pour un
    alignement). Une paire refusée en contient toujours au moins une."""
    return [n * n > maximum for n in longueurs]


def pire_paire(longueurs):
    """Les deux plus grandes longueurs : la paire la plus coûteuse d'une comparaison."""
    return tuple(sorted(longueurs)[-2:])
