import sys
import types

from gui import presence


def _faux_pypresence(monkeypatch, connect):
    appels = []

    class FauxRPC:
        def __init__(self, client_id, **kw):
            appels.append(("init", client_id, kw))

        def connect(self):
            connect()

        def update(self, **kw):
            appels.append(("update", kw["state"]))

        def close(self):
            appels.append(("close",))

    monkeypatch.setitem(sys.modules, "pypresence", types.SimpleNamespace(Presence=FauxRPC))
    return appels



def test_discord_absent_ne_plante_pas(monkeypatch):
    def refuse():
        raise FileNotFoundError("discord-ipc-0 introuvable")
    _faux_pypresence(monkeypatch, refuse)
    p = presence.Presence()
    assert p.rpc is None
    p.maj("Analyse")            # aucune exception
    p.fermer()


def test_pypresence_absent_ne_plante_pas(monkeypatch):
    monkeypatch.setitem(sys.modules, "pypresence", None)     # import impossible
    assert presence.Presence().rpc is None


def test_discord_present(monkeypatch):
    appels = _faux_pypresence(monkeypatch, lambda: None)
    p = presence.Presence()
    p.maj("Alignement")
    p.fermer()
    assert appels[0] == ("init", presence.CLIENT_ID, {"connection_timeout": presence.DELAI_CONNEXION})
    assert ("update", "Alignement") in appels and appels[-1] == ("close",)


def test_mode_connexion():
    assert presence.mode_connexion("win32") == "tube Windows"
    assert presence.mode_connexion("linux") == "socket local"
