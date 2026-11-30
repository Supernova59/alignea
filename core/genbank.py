"""Lecture des fichiers GenBank et EMBL (Bio.SeqIO) avec extraction des CDS."""

from pathlib import Path
from Bio import SeqIO

from core.fichiers import verifier_taille

EXTENSIONS_GENBANK = {".gb", ".gbk", ".genbank", ".gbff"}
EXTENSIONS_EMBL = {".embl", ".emb"}


def detecter_format(chemin):
    """Détecte le format ('genbank', 'embl' ou 'fasta') d'après l'extension ou l'en-tête."""
    ext = Path(chemin).suffix.lower()
    if ext in EXTENSIONS_GENBANK:
        return "genbank"
    if ext in EXTENSIONS_EMBL:
        return "embl"
    with open(chemin) as f:
        premiere = f.readline().lstrip()
    if premiere.startswith("LOCUS"):
        return "genbank"
    if premiere.startswith("ID   "):
        return "embl"
    return "fasta"


def _extraire_cds(record):
    """Extrait tous les CDS d'un SeqRecord (gère join et complement)."""
    cds_liste = []
    for feat in record.features:
        if feat.type != "CDS":
            continue
        seq_adn = str(feat.extract(record.seq)).upper()
        exons = [(int(p.start) + 1, int(p.end)) for p in feat.location.parts]
        brin = "-" if feat.location.strand == -1 else "+"
        qual = feat.qualifiers
        table = int(qual.get("transl_table", [1])[0])
        if "translation" in qual and qual["translation"]:
            proteine = qual["translation"][0]
        else:
            prot_obj = feat.extract(record.seq).translate(table=table, to_stop=True)
            proteine = str(prot_obj)
        cds_liste.append({
            "gene": qual.get("gene", [""])[0],
            "produit": qual.get("product", [""])[0],
            "protein_id": qual.get("protein_id", [""])[0],
            "brin": brin,
            "exons": exons,
            "sequence_adn": seq_adn,
            "proteine": proteine,
        })
    return cds_liste


def lire_enregistrements(chemin, format_fichier=None):
    """Lit un fichier GenBank ou EMBL et retourne une liste de dicts :
    id, description, sequence, format, cds (liste de dicts CDS)."""
    fmt = format_fichier or detecter_format(chemin)
    if fmt not in ("genbank", "embl"):
        raise ValueError(f"format non supporté pour les annotations : {fmt}")
    verifier_taille(chemin)
    resultats = []
    with open(chemin) as f:
        for rec in SeqIO.parse(f, fmt):
            resultats.append({
                "id": rec.id,
                "description": rec.description,
                "sequence": str(rec.seq).upper(),
                "format": fmt,
                "cds": _extraire_cds(rec),
            })
    return resultats


def lire_sequences(chemin):
    """Retourne [(id, sequence), ...] pour FASTA, GenBank ou EMBL (200 Mo au plus)."""
    verifier_taille(chemin)
    fmt = detecter_format(chemin)
    with open(chemin) as f:
        return [(r.id, str(r.seq)) for r in SeqIO.parse(f, fmt)]
