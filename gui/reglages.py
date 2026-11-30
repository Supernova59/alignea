"""Réglages persistants de Seqora (QSettings), avec reprise unique des réglages
enregistrés sous l'ancien nom de l'application (« bioapp »)."""
from PySide6.QtCore import QSettings

NOM = "Seqora"
ANCIEN_NOM = "bioapp"
_migre = False


def reglages():
    """QSettings de l'application. Au premier appel, si aucun réglage Seqora n'existe,
    copie ceux de bioapp (e-mail NCBI, dossier, thème) ; les anciens sont laissés en place."""
    global _migre
    nouveaux = QSettings(NOM, NOM)
    if not _migre:
        _migre = True
        if not nouveaux.allKeys():
            anciens = QSettings(ANCIEN_NOM, ANCIEN_NOM)
            for cle in anciens.allKeys():
                nouveaux.setValue(cle, anciens.value(cle))
            nouveaux.sync()
    return nouveaux


def restaurer_geometrie(fenetre, cle):
    """Restaure la taille et la position mémorisées sous « cle/geometrie » ;
    False si rien n'est mémorisé ou si la valeur est illisible."""
    try:
        geometrie = reglages().value(f"{cle}/geometrie")
        return geometrie is not None and bool(fenetre.restoreGeometry(geometrie))
    except Exception:
        return False


def memoriser_geometrie(fenetre, cle):
    try:
        reglages().setValue(f"{cle}/geometrie", fenetre.saveGeometry())
    except Exception:
        pass
