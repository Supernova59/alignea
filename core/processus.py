"""Calculs lourds dans un processus séparé.

Un QThread ne suffit pas pour un alignement : Biopython garde le verrou de Python (GIL)
pendant tout le calcul, ce qui gèle l'interface (mesuré : 2 s pour 1e8 cellules). Le thread
appelant, lui, ne fait qu'attendre le résultat, sans bloquer les autres.
Mode « spawn » partout : « fork » n'est pas sûr dans une application Qt multithread."""
import multiprocessing

CELLULES_PROCESSUS = 2_000_000      # en dessous (≈ 40 ms), démarrer un processus coûte plus cher


def _enfant(tuyau, fonction, args, kwargs):
    try:
        reponse = (True, fonction(*args, **kwargs))
    except Exception as e:
        reponse = (False, str(e) or type(e).__name__)
    tuyau.send(reponse)
    tuyau.close()


def executer_isole(fonction, *args, **kwargs):
    """fonction(*args, **kwargs) dans un autre processus ; fonction et arguments doivent
    être sérialisables (fonction de module). Une erreur du calcul devient une ValueError."""
    contexte = multiprocessing.get_context("spawn")
    reception, envoi = contexte.Pipe(duplex=False)
    processus = contexte.Process(target=_enfant, args=(envoi, fonction, args, kwargs), daemon=True)
    processus.start()
    envoi.close()           # sinon recv() attendrait toujours si l'enfant meurt
    try:
        reussi, valeur = reception.recv()
    except EOFError:
        raise RuntimeError("le calcul s'est interrompu (mémoire insuffisante ?)")
    finally:
        reception.close()
        processus.join()
    if not reussi:
        raise ValueError(valeur)
    return valeur


def executer(cellules, fonction, *args, **kwargs):
    """Directement si le calcul est petit, sinon dans un processus séparé."""
    if cellules <= CELLULES_PROCESSUS:
        return fonction(*args, **kwargs)
    return executer_isole(fonction, *args, **kwargs)
