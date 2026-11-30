"""Disposition des zones redimensionnables (tailles d'un QSplitter). Logique pure, sans
Qt, testée dans tests/test_disposition.py."""
PROPORTIONS = (60, 40)   # dotplot / résultat, en pourcentage


def tailles_initiales(total, proportions=PROPORTIONS):
    """Répartit `total` pixels selon les proportions (la somme est exactement `total`)."""
    total = max(int(total), 0)
    somme = sum(proportions)
    tailles = [total * p // somme for p in proportions]
    tailles[-1] += total - sum(tailles)
    return tailles


def lire_tailles(valeur, n=2):
    """Tailles mémorisées (« 600,400 », liste de nombres ou de textes) → liste de n
    entiers positifs, ou None si la valeur est absente ou incohérente."""
    if valeur is None:
        return None
    if isinstance(valeur, str):
        valeur = valeur.split(",")
    try:
        tailles = [int(v) for v in valeur]
    except (TypeError, ValueError):
        return None
    if len(tailles) != n or any(t <= 0 for t in tailles):
        return None
    return tailles


def ecrire_tailles(tailles):
    """Forme enregistrée dans QSettings (texte, identique sur tous les systèmes)."""
    return ",".join(str(int(t)) for t in tailles)
