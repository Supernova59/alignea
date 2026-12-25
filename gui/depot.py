"""Glisser-déposer de fichiers sur la fenêtre principale : où va chaque fichier.
Logique pure, sans Qt, testée dans tests/test_depot.py."""


def repartir(chemins, a_chargee, b_chargee):
    """Décide du sort des fichiers déposés. Retourne (action, valeur) :
    ("session", chemin) ; ("charger", {"A": chemin, …}) ; ("liste", chemins) quand c'est à l'utilisateur de
    choisir (A et B déjà prises, ou plus de deux fichiers) ; ("refuser", message).
    Dans tous les cas les séquences vont dans la liste, et un fichier de plusieurs séquences ne remplit
    jamais A ou B d'office (gui/liste.py)."""
    if not chemins:
        return "refuser", "Dépose un ou plusieurs fichiers de séquences (FASTA, GenBank ou EMBL)."
    sessions = [c for c in chemins if c.lower().endswith(".json")]
    if sessions:
        if len(chemins) > 1:
            return "refuser", "Dépose une session seule, sans autre fichier."
        return "session", sessions[0]
    if len(chemins) == 2:
        return "charger", dict(zip("AB", chemins))
    if len(chemins) == 1 and not a_chargee:
        return "charger", {"A": chemins[0]}
    if len(chemins) == 1 and not b_chargee:
        return "charger", {"B": chemins[0]}
    return "liste", list(chemins)
