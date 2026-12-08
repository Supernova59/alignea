import io
import os
import re
import time
import urllib.parse
import urllib.request

from Bio.Blast import NCBIXML

from core.alignement import type_sequence

# programme -> bases proposées (la première est la valeur par défaut ; les plus petites,
# donc les plus rapides, d'abord : nt et nr sont énormes)
_BASES_NUCLEOTIDES = ("refseq_rna", "refseq_genomic", "nt")
PROGRAMMES = {
    "blastn": _BASES_NUCLEOTIDES,
    "blastp": ("swissprot", "nr", "refseq_protein", "pdb"),
    "blastx": ("swissprot", "nr", "refseq_protein"),
    "tblastn": _BASES_NUCLEOTIDES,
    "tblastx": _BASES_NUCLEOTIDES,
}
# programmes dont la requête est de l'ADN (les autres attendent une protéine)
REQUETE_ADN = ("blastn", "blastx", "tblastx")
LONGUEUR_MAX = 50_000

# API « URL » du BLAST web, en deux temps : soumission (CMD=Put) puis interrogation
# périodique (CMD=Get), ce qui permet d'annuler entre deux interrogations.
# https://ncbi.github.io/blast-cloud/dev/api.html
URL_BLAST = "https://blast.ncbi.nlm.nih.gov/Blast.cgi"
OUTIL = "alignea"
DELAI_RESEAU = 30            # secondes max par requête HTTP
PREMIERE_ATTENTE = (20, 60)  # bornes de l'attente initiale (RTOE, estimation de NCBI)
INTERVALLE = 60              # puis une interrogation par minute au plus (règle du NCBI)
DUREE_MAX = 3600             # abandon côté client au-delà d'une heure


try:                              # facultatif : la CI n'installe que biopython, numpy, pytest
    from defusedxml import ElementTree as _xml_sur
except ImportError:
    _xml_sur = None


def verifier_xml(texte):
    """Refuse un XML qui déclare des entités (« billion laughs », entités externes) avant de
    le confier à Biopython : defusedxml s'il est installé, sinon un contrôle équivalent sur
    les déclarations <!ENTITY. Le DOCTYPE de NCBI (DTD externe non chargée) est accepté."""
    if _xml_sur is not None:
        try:
            _xml_sur.fromstring(texte.encode("utf-8"))
        except _xml_sur.ParseError as e:
            raise RuntimeError(f"résultat BLAST illisible : {e}")
        except Exception as e:      # EntitiesForbidden, ExternalReferenceForbidden, DTDForbidden
            raise RuntimeError(f"XML BLAST refusé (construction dangereuse) : {type(e).__name__}")
    elif re.search(r"<!ENTITY", texte, re.I):
        raise RuntimeError("XML BLAST refusé (déclaration d'entité)")
    return texte


class Annulation(Exception):
    """Levée quand l'appelant annule une requête BLAST en cours."""


def analyser_xml(source, maximum=10):
    """Lit un résultat BLAST au format XML (fichier ou flux texte).
    Retourne une liste de hits (le meilleur HSP de chacun), du meilleur au moins bon."""
    texte = source.read() if hasattr(source, "read") else str(source)
    verifier_xml(texte)
    try:
        record = NCBIXML.read(io.StringIO(texte))
    except Exception as e:
        raise RuntimeError(f"résultat BLAST illisible : {e}")
    longueur = record.query_length or 1
    hits = []
    for aln in record.alignments[:maximum]:
        hsp = aln.hsps[0]
        hits.append({
            "accession": aln.accession,
            # NCBI fusionne les entrées identiques : "desc1 >gi|...|desc2" → garder desc1
            "titre": (aln.hit_def or aln.title).split(" >")[0],
            "longueur": aln.length,
            "evalue": hsp.expect,
            "score": hsp.score,
            "bits": hsp.bits,
            "identite": 100.0 * hsp.identities / hsp.align_length,
            "couverture": 100.0 * (abs(hsp.query_end - hsp.query_start) + 1) / longueur,
            "debut_requete": hsp.query_start, "fin_requete": hsp.query_end,
            "debut_cible": hsp.sbjct_start, "fin_cible": hsp.sbjct_end,
            "requete": hsp.query, "milieu": hsp.match, "cible": hsp.sbjct,
        })
    return hits


def analyser_soumission(texte):
    """Lit la réponse à CMD=Put. Retourne (RID, RTOE en secondes).
    Lève ValueError si NCBI a refusé la requête, RuntimeError si la réponse est illisible."""
    rid = re.search(r"^\s*RID = (\S+)", texte, re.M)
    if rid:
        rtoe = re.search(r"^\s*RTOE = (\d+)", texte, re.M)
        return rid.group(1), int(rtoe.group(1)) if rtoe else 0
    erreur = (re.search(r"(Message ID#\d+ Error: [^<\n]*)", texte)
              or re.search(r'class="error"[^>]*>\s*([^<]+?)\s*<', texte))
    if erreur:
        raise ValueError(f"NCBI a refusé la requête : {erreur.group(1).strip()}")
    raise RuntimeError("réponse NCBI sans identifiant de requête (RID)")


def analyser_etat(texte):
    """Lit la réponse à CMD=Get&FORMAT_OBJECT=SearchInfo.
    Retourne 'attente', 'pret' (terminé avec des hits), 'vide' (terminé sans hit),
    'echec' (la recherche a échoué chez NCBI) ou 'inconnu' (RID expiré, réponse illisible)."""
    statut = re.search(r"Status=(\w+)", texte)
    if not statut:
        return "inconnu"
    statut = statut.group(1).upper()
    if statut == "WAITING":
        return "attente"
    if statut == "READY":
        hits = re.search(r"ThereAreHits=(\w+)", texte)
        return "pret" if hits and hits.group(1).lower() == "yes" else "vide"
    if statut == "FAILED":
        return "echec"
    return "inconnu"


def pauses(rtoe):
    """Attentes successives avant chaque interrogation : l'estimation de NCBI bornée
    à 20–60 s, puis 60 s (NCBI demande au plus une interrogation par minute)."""
    yield min(max(rtoe, PREMIERE_ATTENTE[0]), PREMIERE_ATTENTE[1])
    while True:
        yield INTERVALLE


def _requete(parametres, envoyer=False):
    """Requête HTTP vers le BLAST web (POST si envoyer, sinon GET) ; renvoie le texte."""
    donnees = urllib.parse.urlencode({**parametres, "TOOL": OUTIL})
    if envoyer:
        req = urllib.request.Request(URL_BLAST, data=donnees.encode())
    else:
        req = urllib.request.Request(f"{URL_BLAST}?{donnees}")
    req.add_header("User-Agent", OUTIL)
    with urllib.request.urlopen(req, timeout=DELAI_RESEAU) as reponse:
        return reponse.read().decode("utf-8", "replace")


def _patienter(secondes, annule, pas=0.5):
    """Attend `secondes` en vérifiant l'annulation toutes les `pas` secondes."""
    fin = time.monotonic() + secondes
    while True:
        if annule is not None and annule():
            raise Annulation("requête BLAST annulée")
        reste = fin - time.monotonic()
        if reste <= 0:
            return
        time.sleep(min(pas, reste))


def lancer_blast(sequence, programme="blastp", base=None, e_value=0.01, maximum=10,
                 annule=None):
    """Envoie la séquence au BLAST web de NCBI et attend le résultat (souvent 30 s à
    quelques minutes). annule : fonction sans argument (ex. threading.Event().is_set) ;
    dès qu'elle renvoie True, l'attente s'arrête et Annulation est levée."""
    if programme not in PROGRAMMES:
        raise ValueError(f"programme doit être parmi : {', '.join(PROGRAMMES)}")
    base = base or PROGRAMMES[programme][0]
    if base not in PROGRAMMES[programme]:
        raise ValueError(f"base {base!r} non proposée pour {programme}")
    sequence = "".join(sequence.split()).upper()
    if len(sequence) < 10:
        raise ValueError("séquence trop courte (au moins 10)")
    if len(sequence) > LONGUEUR_MAX:
        raise ValueError(f"séquence trop longue (maximum {LONGUEUR_MAX})")
    adn = type_sequence(sequence) == "nucleotide"
    if programme in REQUETE_ADN and not adn:
        raise ValueError(f"{programme} demande une séquence d'ADN")
    if programme not in REQUETE_ADN and adn:
        raise ValueError(f"{programme} demande une protéine")

    _patienter(0, annule)
    parametres = {"CMD": "Put", "PROGRAM": programme, "DATABASE": base, "QUERY": sequence,
                  "EXPECT": e_value, "HITLIST_SIZE": maximum}
    if os.environ.get("NCBI_EMAIL", "").strip():      # contact demandé par NCBI, si fourni
        parametres["EMAIL"] = os.environ["NCBI_EMAIL"].strip()
    rid, rtoe = analyser_soumission(_requete(parametres, envoyer=True))
    debut = time.monotonic()
    for pause in pauses(rtoe):
        _patienter(pause, annule)
        etat = analyser_etat(_requete({"CMD": "Get", "RID": rid, "FORMAT_OBJECT": "SearchInfo"}))
        if etat == "vide":
            return []
        if etat == "pret":
            break
        if etat == "echec":
            raise RuntimeError(f"NCBI signale l'échec de la recherche {rid}")
        if etat == "inconnu":
            raise RuntimeError(f"recherche {rid} inconnue ou expirée chez NCBI")
        if time.monotonic() - debut > DUREE_MAX:
            raise RuntimeError(f"recherche {rid} toujours en attente après "
                               f"{DUREE_MAX // 60} min")
    _patienter(0, annule)
    texte = _requete({"CMD": "Get", "RID": rid, "FORMAT_TYPE": "XML",
                      "ALIGNMENTS": maximum, "DESCRIPTIONS": maximum})
    return analyser_xml(io.StringIO(texte), maximum)
