"""Tests de l'interface, sans écran. À lancer à part : python -m pytest tests_gui

HOME et les réglages sont isolés AVANT l'import de l'application : ni les réglages ni l'e-mail NCBI
de l'utilisateur ne sont lus ou modifiés."""
import os
import tempfile
import time

MAISON = tempfile.mkdtemp(prefix="alignea-tests-")
os.environ.update(HOME=MAISON, XDG_CONFIG_HOME=MAISON, XDG_CACHE_HOME=MAISON,
                  QT_QPA_PLATFORM=os.environ.get("QT_QPA_PLATFORM", "offscreen"))
os.environ.pop("NCBI_EMAIL", None)

import pytest                                                        # noqa: E402
from PySide6.QtCore import QSettings                                 # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox              # noqa: E402

for _format in (QSettings.NativeFormat, QSettings.IniFormat):
    QSettings.setPath(_format, QSettings.UserScope, MAISON)


def jusqu_a(app, condition, delai=5):
    """Laisse tourner l'interface jusqu'à ce que la condition soit vraie (False si trop long)."""
    fin = time.monotonic() + delai
    while not condition() and time.monotonic() < fin:
        app.processEvents()
        time.sleep(0.002)
    return condition()


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenetre(app, monkeypatch):
    from gui.fenetre import Fenetre

    def inattendue(*args, **kwargs):          # une boîte modale bloquerait le test pour toujours
        raise AssertionError(f"boîte de dialogue inattendue : {args[1:]}")
    for nom in ("exec", "warning", "information", "question", "critical"):
        monkeypatch.setattr(QMessageBox, nom, inattendue)
    f = Fenetre()
    f.show()
    app.processEvents()
    yield f
    f.close()
    app.processEvents()


@pytest.fixture
def page(app, fenetre):
    """Onglet « Programmation dynamique »."""
    dialogue = fenetre.ouvrir_analyse("pd")
    # sans fenêtre active, ni les raccourcis ni la saisie au clavier ne fonctionnent
    assert jusqu_a(app, dialogue.isActiveWindow)
    return dialogue.page_pd


@pytest.fixture
def attendre(app):
    """Attend la fin du calcul d'un objet qui a un attribut `tache` (QThread)."""
    def _attendre(objet):
        assert objet.tache.wait(60_000), "calcul trop long"
        for _ in range(5):
            app.processEvents()
    return _attendre
