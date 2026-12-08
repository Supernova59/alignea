"""Glisser-déposer de fichiers sur la fenêtre principale : où va chaque fichier.
Logique pure, sans Qt, testée dans tests/test_depot.py."""


def repartir(chemins, a_chargee, b_chargee):
    """Décide du sort des fichiers déposés. Retourne (action, valeur) :
    ("session", chemin), ("charger", {"A": chemin, …}), ("demander", chemin) si A et B sont
    déjà chargées, ou ("refuser", message)."""
    if not chemins:
        return "refuser", "Dépose un fichier de séquences (FASTA, GenBank ou EMBL)."
    sessions = [c for c in chemins if c.lower().endswith(".json")]
    if sessions:
        if len(chemins) > 1:
            return "refuser", "Dépose une session seule, sans autre fichier."
        return "session", sessions[0]
    if len(chemins) > 2:
        return "refuser", "Dépose au plus deux fichiers : le premier va en A, le second en B."
    if len(chemins) == 2:
        return "charger", dict(zip("AB", chemins))
    if not a_chargee:
        return "charger", {"A": chemins[0]}
    if not b_chargee:
        return "charger", {"B": chemins[0]}
    return "demander", chemins[0]
