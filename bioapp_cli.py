"""bioapp en ligne de commande : réutilise core/ (jamais gui/ ni PySide6).

Exemple : python bioapp_cli.py align exemples/m1.fasta exemples/m2.fasta --mode local
"""
import argparse
import sys

from core.alignement import aligner_complet, type_sequence
from core.annotation import chercher_orfs
from core.comparaison import choisir_bareme, pourcentage_identite
from core.export import blocs_alignement, orfs_vers_gff3
from core.genbank import lire_sequences
from core.motifs import chercher_motif


def _sequences(chemin):
    """[(id, séquence), ...] d'un fichier FASTA, GenBank ou EMBL (au moins une)."""
    seqs = lire_sequences(chemin)
    if not seqs:
        raise ValueError(f"aucune séquence dans {chemin}")
    return [(ident, seq.upper()) for ident, seq in seqs]


# ---------------------------------------------------------------- align
MODES = {"global": "global", "local": "local", "semi": "semi-global", "semi-global": "semi-global"}


def cmd_align(args):
    (id_a, a), (id_b, b) = _sequences(args.a)[0], _sequences(args.b)[0]
    if args.matrice:
        params = {"matrice": args.matrice, "ouverture": args.ouverture, "extension": args.extension}
        bareme = f"{args.matrice}, gap {args.ouverture}/{args.extension}"
    else:
        params, bareme = choisir_bareme(a, b)
    mode = MODES[args.mode]
    score, la, lb, _, _ = aligner_complet(a, b, mode, **params)
    print(f"{id_a} vs {id_b} | mode {mode} | {bareme}")
    print(f"score : {score:g}")
    print(f"identité : {pourcentage_identite(la, lb):.1f} % (longueur {len(la)})")
    print()
    print("\n".join(blocs_alignement(la, lb, args.largeur)).rstrip("\n"))


def _parser_align(sous):
    p = sous.add_parser("align", help="aligner deux séquences (1re entrée de chaque fichier)")
    p.add_argument("a", help="fichier de la séquence A")
    p.add_argument("b", help="fichier de la séquence B")
    p.add_argument("--mode", choices=sorted(MODES), default="global")
    p.add_argument("--matrice", help="ex. BLOSUM62 (défaut : BLOSUM62 pour les protéines, "
                                     "match 1 / mismatch -1 pour l'ADN)")
    p.add_argument("--ouverture", type=float, default=-10, help="gap avec --matrice (défaut -10)")
    p.add_argument("--extension", type=float, default=-1, help="gap avec --matrice (défaut -1)")
    p.add_argument("--largeur", type=int, default=60, help="largeur des blocs affichés")
    p.set_defaults(func=cmd_align)


# ---------------------------------------------------------------- orf
def cmd_orf(args):
    gff3 = []
    for ident, seq in _sequences(args.fichier):
        if type_sequence(seq) != "nucleotide":
            raise ValueError(f"{ident} n'est pas une séquence d'ADN")
        orfs = chercher_orfs(seq, args.min, deux_brins=not args.un_brin)
        print(f"{ident} : {len(orfs)} ORF complet(s) (ATG → stop, ≥ {args.min} aa)")
        for o in orfs:
            print(f"  {o['brin']} cadre {o['cadre']:>2}  {o['debut']}-{o['fin']}  "
                  f"{o['longueur_aa']} aa  {o['proteine']}")
        texte = orfs_vers_gff3(ident, orfs)
        gff3.append(texte if not gff3 else texte.split("\n", 1)[1])  # un seul en-tête
    if args.gff3:
        with open(args.gff3, "w", encoding="utf-8") as f:
            f.write("".join(gff3))
        print(f"GFF3 écrit : {args.gff3}")


def _parser_orf(sous):
    p = sous.add_parser("orf", help="chercher les ORF (ATG → stop) de chaque séquence")
    p.add_argument("fichier")
    p.add_argument("--min", type=int, default=30, help="longueur minimale en acides aminés")
    p.add_argument("--un-brin", action="store_true", help="brin + seulement (3 cadres)")
    p.add_argument("--gff3", metavar="SORTIE", help="exporter les ORF en GFF3")
    p.set_defaults(func=cmd_orf)


# ---------------------------------------------------------------- motif
def cmd_motif(args):
    for ident, seq in _sequences(args.fichier):
        deux = args.deux_brins and type_sequence(seq) == "nucleotide"
        trouves = chercher_motif(seq, args.motif, deux_brins=deux)
        print(f"{ident} : {len(trouves)} occurrence(s) de {args.motif}")
        for t in trouves:
            print(f"  {t['brin']} {t['debut']}-{t['fin']}  {t['sequence']}")


def _parser_motif(sous):
    p = sous.add_parser("motif", help="chercher un motif Prosite, ex. \"C-x(2,4)-C\"")
    p.add_argument("fichier")
    p.add_argument("motif", help="motif au format Prosite")
    p.add_argument("--deux-brins", action="store_true", help="ADN : aussi le complément inverse")
    p.set_defaults(func=cmd_motif)


# ---------------------------------------------------------------- programme principal
SOUS_COMMANDES = (_parser_align, _parser_orf, _parser_motif)


def construire_parser():
    parser = argparse.ArgumentParser(prog="bioapp_cli",
                                     description="Outils bioapp en ligne de commande.")
    sous = parser.add_subparsers(dest="commande", required=True)
    for ajouter in SOUS_COMMANDES:
        ajouter(sous)
    return parser


def main(argv=None):
    """Point d'entrée ; retourne le code de sortie (0 si tout va bien)."""
    args = construire_parser().parse_args(argv)
    try:
        args.func(args)
    except (ValueError, OSError) as e:
        print(f"erreur : {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
