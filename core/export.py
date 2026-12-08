def fasta_aligne(id_a, ligne_a, id_b, ligne_b, largeur=60):
    """FASTA de deux séquences alignées (les '-' sont conservés)."""
    def bloc(ident, ligne):
        morceaux = [ligne[i:i + largeur] for i in range(0, len(ligne), largeur)]
        return f">{ident}\n" + "\n".join(morceaux) + "\n"
    return bloc(id_a, ligne_a) + bloc(id_b, ligne_b)


def orfs_vers_gff3(seqid, orfs, source="Alignea"):
    """Exporte une liste d'ORFs au format standard GFF3 (9 colonnes)."""
    ident = seqid.strip().replace(" ", "_") or "seq"
    lignes = ["##gff-version 3"]
    for i, orf in enumerate(orfs, start=1):
        attributs = f"ID=orf_{i};frame={orf['cadre']};length_aa={orf['longueur_aa']}"
        champs = [ident, source, "ORF", str(orf["debut"]), str(orf["fin"]),
                  ".", orf["brin"], "0", attributs]
        lignes.append("\t".join(champs))
    return "\n".join(lignes) + "\n"


def milieu_alignement(ligne_a, ligne_b):
    """Ligne centrale : '|' pour une identité, espace sinon."""
    return "".join("|" if x == y and x != "-" else " " for x, y in zip(ligne_a, ligne_b))


def blocs_alignement(ligne_a, ligne_b, largeur=60):
    """Lignes de texte de l'alignement, par blocs : A, milieu, B, ligne vide."""
    milieu = milieu_alignement(ligne_a, ligne_b)
    lignes = []
    for i in range(0, len(ligne_a), largeur):
        lignes += [ligne_a[i:i + largeur], milieu[i:i + largeur], ligne_b[i:i + largeur], ""]
    return lignes
