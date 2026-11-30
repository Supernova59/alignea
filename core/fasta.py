import io

from Bio import SeqIO


def lire_fasta(chemin):
    """Retourne une liste de (identifiant, séquence) pour chaque entrée du fichier."""
    with open(chemin) as f:
        return [(r.id, str(r.seq)) for r in SeqIO.parse(f, "fasta")]


def lire_fasta_texte(texte, ident_defaut="sequence"):
    """Comme lire_fasta, mais depuis un texte. Sans '>' : une seule séquence brute
    (espaces et retours à la ligne ignorés) nommée ident_defaut."""
    texte = texte.strip()
    if not texte:
        return []
    if not texte.startswith(">"):
        return [(ident_defaut, "".join(texte.split()))]
    return [(r.id, str(r.seq)) for r in SeqIO.parse(io.StringIO(texte), "fasta")]
