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
