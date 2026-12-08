"""Réglages persistants d'Alignea (QSettings), avec reprise unique des réglages
enregistrés sous un ancien nom de l'application (« Seqora », sinon « bioapp »)."""
from PySide6.QtCore import QSettings

NOM = "Alignea"
ANCIENS_NOMS = ("Seqora", "bioapp")     # du plus récent au plus ancien
_migre = False


def reglages():
    """QSettings de l'application. Au premier appel, si aucun réglage Alignea n'existe,
    copie ceux du nom précédent (e-mail NCBI, dossier, thème) ; les anciens sont laissés en place."""
    global _migre
    nouveaux = QSettings(NOM, NOM)
    if not _migre:
        _migre = True
        if not nouveaux.allKeys():
            for nom in ANCIENS_NOMS:
                anciens = QSettings(nom, nom)
                cles = anciens.allKeys()
                for cle in cles:
                    nouveaux.setValue(cle, anciens.value(cle))
                if cles:
                    nouveaux.sync()
                    break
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
