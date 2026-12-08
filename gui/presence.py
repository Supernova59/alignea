"""Rich Presence Discord (sans Qt). Silencieux si Discord est absent ou ne répond pas.

- Windows : pypresence se connecte directement au tube nommé de Discord
  (\\\\?\\pipe\\discord-ipc-0) ; aucun pont n'est nécessaire.
- Linux / WSL : pypresence cherche le socket discord-ipc-0 dans $XDG_RUNTIME_DIR ; sous
  WSL, lancer.sh le crée avec socat + npiperelay (pont vers le Discord de Windows).
"""
import sys
import time

CLIENT_ID = "1571825555970588744"
DELAI_CONNEXION = 3     # secondes : un Discord figé ne bloque pas le démarrage


def mode_connexion(systeme=None):
    """'tube Windows' ou 'socket local' : comment pypresence joint Discord."""
    return "tube Windows" if (systeme or sys.platform) == "win32" else "socket local"


class Presence:
    """Rich Presence Discord. Silencieux si Discord est indisponible."""

    def __init__(self, client_id=CLIENT_ID):
        self.rpc = None
        self.debut = int(time.time())
        try:
            from pypresence import Presence as RPC
            rpc = RPC(client_id, connection_timeout=DELAI_CONNEXION)
            rpc.connect()
            self.rpc = rpc
            self.maj("En cours de lancement")
        except Exception:        # Discord absent, pont WSL absent, pypresence manquant…
            self.rpc = None

    def maj(self, etat):
        if self.rpc is None:
            return
        try:
            self.rpc.update(details="Bio-informatique", state=etat,
                            start=self.debut,
                            large_image="logo", large_text="Alignea")
        except Exception:
            self.rpc = None

    def fermer(self):
        if self.rpc is not None:
            try:
                self.rpc.close()
            except Exception:
                pass
