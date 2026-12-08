import os
import re
from pathlib import Path

from Bio import Entrez

from core.chemins import dossier_cache

CACHE = dossier_cache()
OUTIL = "alignea"
MOTIF_ACCESSION = re.compile(r"[A-Za-z0-9_.]+")   # sert aussi de nom de fichier du cache


def valider_accession(accession):
    """Accession nettoyée, ou ValueError si elle contient autre chose que des lettres,
    chiffres, « _ » et « . » (elle devient un nom de fichier du cache)."""
    accession = (accession or "").strip()
    if not MOTIF_ACCESSION.fullmatch(accession) or set(accession) == {"."}:
        raise ValueError(f"accession NCBI invalide : {accession!r} "
                         "(lettres, chiffres, « _ » et « . » uniquement, ex. NM_000546.6)")
    return accession


def configurer_entrez(email, environ=None):
    """Renseigne Entrez.email (champ de l'interface, sinon la variable NCBI_EMAIL),
    Entrez.tool et la clé facultative NCBI_API_KEY. Retourne l'e-mail utilisé."""
    environ = os.environ if environ is None else environ
    email = (email or "").strip() or environ.get("NCBI_EMAIL", "").strip()
    if not email:
        raise ValueError("NCBI demande une adresse e-mail (champ e-mail ou variable NCBI_EMAIL)")
    Entrez.email = email
    Entrez.tool = OUTIL
    Entrez.api_key = environ.get("NCBI_API_KEY", "").strip() or None
    return email
PREFIXES_PROTEINE = ("NP_", "XP_", "YP_", "WP_")


def telecharger_fasta(accession, email, cache=CACHE, base=None):
    """Télécharge un FASTA depuis NCBI (avec cache disque) et retourne son chemin."""
    accession = valider_accession(accession)
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    chemin = cache / f"{accession}.fasta"
    if chemin.exists():
        return chemin
    if base is not None and base not in BASES:
        raise ValueError("base doit être 'nucleotide' ou 'protein'")
    configurer_entrez(email)
    db = base or ("protein" if accession.startswith(PREFIXES_PROTEINE) else "nucleotide")
    handle = Entrez.efetch(db=db, id=accession, rettype="fasta", retmode="text")
    try:
        texte = handle.read()
    finally:
        handle.close()
    if not texte.startswith(">"):
        raise ValueError(f"réponse NCBI inattendue pour {accession}")
    chemin.write_text(texte)
    return chemin


BASES = ("nucleotide", "protein")


def rechercher(terme, email, base="nucleotide", maximum=20):
    """Recherche par mot-clé (Entrez esearch + esummary).
    Retourne une liste de dicts : id, accession, titre, longueur."""
    terme = terme.strip()
    if not terme:
        raise ValueError("terme de recherche vide")
    if base not in BASES:
        raise ValueError("base doit être 'nucleotide' ou 'protein'")
    configurer_entrez(email)
    handle = Entrez.esearch(db=base, term=terme, retmax=maximum)
    try:
        ids = list(Entrez.read(handle)["IdList"])
    finally:
        handle.close()
    if not ids:
        return []
    handle = Entrez.esummary(db=base, id=",".join(ids))
    try:
        resumes = Entrez.read(handle)
    finally:
        handle.close()
    return [{"id": str(i),
             "accession": str(r.get("AccessionVersion") or r.get("Caption") or i),
             "titre": str(r.get("Title", "")),
             "longueur": int(r.get("Length", 0) or 0)}
            for i, r in zip(ids, resumes)]
