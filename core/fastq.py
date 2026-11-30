from Bio import SeqIO

from core.fichiers import TAILLE_MAX, verifier_taille


def lire_fastq(chemin, taille_max=TAILLE_MAX):
    """Lit un FASTQ (Phred+33). Retourne une liste de dicts : id, seq, qualites (entiers)."""
    verifier_taille(chemin, taille_max)
    with open(chemin) as f:
        return [{"id": r.id, "seq": str(r.seq).upper(),
                 "qualites": list(r.letter_annotations["phred_quality"])}
                for r in SeqIO.parse(f, "fastq")]


def vers_fastq(reads):
    """Texte FASTQ (Phred+33) d'une liste de reads."""
    lignes = []
    for r in reads:
        qual = "".join(chr(q + 33) for q in r["qualites"])
        lignes += [f"@{r['id']}", r["seq"], "+", qual]
    return "\n".join(lignes) + ("\n" if lignes else "")


def contenu_gc(seq):
    """% de G+C (les N sont ignorés)."""
    valides = [c for c in seq.upper() if c in "ACGT"]
    return 100.0 * sum(c in "GC" for c in valides) / len(valides) if valides else 0.0


def couper_qualite(seq, qualites, seuil=20, fenetre=4):
    """Fenêtre glissante (type Trimmomatic SLIDINGWINDOW) : coupe à la première fenêtre
    dont la qualité moyenne est < seuil. Retourne (seq, qualites) tronquées."""
    if fenetre < 1:
        raise ValueError("fenetre doit être >= 1")
    n = len(qualites)
    if n <= fenetre:
        return (seq, qualites) if n and sum(qualites) / n >= seuil else ("", [])
    for i in range(n - fenetre + 1):
        if sum(qualites[i:i + fenetre]) / fenetre < seuil:
            return seq[:i], qualites[:i]
    return seq, qualites


def couper_adaptateur(seq, qualites, adaptateur, chevauchement_min=5):
    """Retire un adaptateur en 3' : occurrence exacte n'importe où, sinon début de
    l'adaptateur en fin de read (au moins `chevauchement_min` bases). Retourne (seq, qualites, trouve)."""
    adaptateur = adaptateur.upper()
    if not adaptateur:
        return seq, qualites, False
    i = seq.find(adaptateur)
    if i != -1:
        return seq[:i], qualites[:i], True
    for k in range(min(len(adaptateur) - 1, len(seq)), chevauchement_min - 1, -1):
        if seq.endswith(adaptateur[:k]):
            return seq[:-k], qualites[:-k], True
    return seq, qualites, False


def nettoyer(reads, seuil=20, fenetre=4, longueur_min=30, adaptateur=""):
    """Chaîne de nettoyage : adaptateur, qualité, puis filtre de longueur.
    Retourne (reads gardés, statistiques)."""
    gardes, stats = [], {"reads_avant": len(reads), "bases_avant": 0, "bases_apres": 0,
                         "tronques": 0, "adaptateurs": 0, "trop_courts": 0}
    for r in reads:
        stats["bases_avant"] += len(r["seq"])
        seq, qual = r["seq"], r["qualites"]
        seq, qual, trouve = couper_adaptateur(seq, qual, adaptateur)
        stats["adaptateurs"] += trouve
        seq, qual = couper_qualite(seq, qual, seuil, fenetre)
        if len(seq) < len(r["seq"]):
            stats["tronques"] += 1
        if len(seq) < longueur_min:
            stats["trop_courts"] += 1
            continue
        stats["bases_apres"] += len(seq)
        gardes.append({"id": r["id"], "seq": seq, "qualites": qual})
    stats["reads_apres"] = len(gardes)
    return gardes, stats


def qualite_par_position(reads):
    """Qualité moyenne à chaque position (liste), pour un contrôle qualité de type FastQC."""
    longueur = max((len(r["qualites"]) for r in reads), default=0)
    sommes, comptes = [0] * longueur, [0] * longueur
    for r in reads:
        for i, q in enumerate(r["qualites"]):
            sommes[i] += q
            comptes[i] += 1
    return [s / c for s, c in zip(sommes, comptes)]


def statistiques_assemblage(longueurs):
    """N50, L50 et totaux d'un assemblage (longueurs des contigs)."""
    if not longueurs:
        raise ValueError("aucun contig")
    tri = sorted(longueurs, reverse=True)
    total, cumul = sum(tri), 0
    for rang, longueur in enumerate(tri, 1):
        cumul += longueur
        if cumul * 2 >= total:
            return {"contigs": len(tri), "total": total, "plus_long": tri[0],
                    "plus_court": tri[-1], "N50": longueur, "L50": rang}
