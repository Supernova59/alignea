"""Alignea en ligne de commande : réutilise core/ (jamais gui/ ni PySide6).

Exemple : python alignea_cli.py align exemples/m1.fasta exemples/m2.fasta --mode local
"""
import argparse
import sys

from core.alignement import aligner_complet, type_sequence
from core.annotation import chercher_orfs
from core.comparaison import choisir_bareme, pourcentage_identite
from core.export import blocs_alignement, orfs_vers_gff3
from core.extraction import extraire, remarque_type
from core.fastq import contenu_gc, lire_fastq, nettoyer, statistiques_assemblage, vers_fastq
from core.genbank import lire_sequences
from core.liste import ListeSequences, lire_fichier
from core.motifs import chercher_motif
from core.msa import vers_fasta
from core.stats import evalue, pvalue, score_en_bits


def _sequences(chemin):
    """[(id, séquence), ...] d'un fichier FASTA, GenBank ou EMBL (au moins une)."""
    seqs = lire_sequences(chemin)
    if not seqs:
        raise ValueError(f"aucune séquence dans {chemin}")
    return [(ident, seq.upper()) for ident, seq in seqs]


def _choisir(chemin, nom, option):
    """Entree à utiliser : celle qui porte ce nom, sinon la première, avec un avertissement (sortie
    d'erreur) si le fichier en contient d'autres. Mêmes noms que dans l'application : si « x » est répété
    avec une séquence différente, la seconde s'appelle x_2, ou x_3 si le fichier
    contient déjà un x_2 (core/liste.py)."""
    lecture = lire_fichier(chemin)
    if lecture.erreur:
        raise ValueError(f"{chemin} : {lecture.erreur}")

    def avertir(texte):
        print(f"avertissement : {chemin} : {texte}", file=sys.stderr)
    for ident, raison in lecture.refusees:
        avertir(f"{ident} ignorée ({raison})")
    liste = ListeSequences()
    renommees = liste.ajouter(lecture.entrees, [nom_refuse for nom_refuse, _ in lecture.refusees]).renommees
    for e in renommees:
        avertir(f"plusieurs séquences différentes s'appellent {e.nom_lu} ; l'une d'elles devient {e.nom}")
    noms = [e.nom for e in liste.entrees]
    disponibles = ", ".join(noms[:10]) + (f"… ({len(noms)} en tout)" if len(noms) > 10 else "")
    entree = liste.trouver(nom) if nom is not None else liste.entrees[0]
    if entree is None:
        raise ValueError(f"{chemin} : aucune séquence nommée {nom} ; noms disponibles : {disponibles}")
    if nom is None and len(noms) + len(lecture.refusees) > 1:
        avertir(f"{len(noms)} séquence(s) utilisable(s), seule {entree.nom} est utilisée ; "
                f"{option} NOM pour choisir parmi : {disponibles}")
    return entree


# ---------------------------------------------------------------- align
MODES = {"global": "global", "local": "local", "semi": "semi-global", "semi-global": "semi-global"}


def cmd_align(args):
    (id_a, a), (id_b, b) = (_choisir(chemin, nom, option).paire for chemin, nom, option in (
        (args.a, args.nom_a, "--nom-a"), (args.b, args.nom_b, "--nom-b")))
    a, b = a.upper(), b.upper()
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
    p = sous.add_parser("align", help="aligner deux séquences")
    p.add_argument("a", help="fichier de la séquence A")
    p.add_argument("b", help="fichier de la séquence B")
    for x in "ab":
        p.add_argument(f"--nom-{x}", metavar="NOM", help=f"séquence à prendre dans le fichier {x.upper()} s'il en "
                                                         "contient plusieurs (défaut : la première)")
    p.add_argument("--mode", choices=sorted(MODES), default="global")
    p.add_argument("--matrice", help="ex. BLOSUM62 (défaut : BLOSUM62 pour les protéines, "
                                     "match 1 / mismatch -1 pour l'ADN)")
    p.add_argument("--ouverture", type=float, default=-10, help="gap avec --matrice (défaut -10)")
    p.add_argument("--extension", type=float, default=-1, help="gap avec --matrice (défaut -1)")
    p.add_argument("--largeur", type=int, default=60, help="largeur des blocs affichés")
    p.set_defaults(func=cmd_align)


# ---------------------------------------------------------------- extraire
def cmd_extraire(args):
    source = _choisir(args.fichier, args.nom, "--nom")
    morceau = extraire(source.nom, source.sequence, args.debut, args.fin, args.inverse)
    remarque = remarque_type(source.sequence, morceau.sequence)
    if remarque:
        print(f"avertissement : {remarque}", file=sys.stderr)
    texte = vers_fasta([morceau.paire])
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(texte)
        print(f"FASTA écrit : {args.out} ({morceau.nom}, {morceau.longueur})")
    else:
        print(texte, end="")


def _parser_extraire(sous):
    p = sous.add_parser("extraire", help="extraire un morceau d'une séquence, en FASTA")
    p.add_argument("fichier")
    p.add_argument("--debut", type=int, required=True, help="première position (la première lettre est 1)")
    p.add_argument("--fin", type=int, required=True, help="dernière position, comprise")
    p.add_argument("--inverse", action="store_true",
                   help="complément inverse du morceau (ADN) ; les positions restent celles du fichier")
    p.add_argument("--nom", metavar="NOM", help="séquence à prendre s'il y en a plusieurs (défaut : la première)")
    p.add_argument("--out", metavar="SORTIE", help="fichier FASTA à écrire (défaut : la sortie standard)")
    p.set_defaults(func=cmd_extraire)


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


# ---------------------------------------------------------------- evalue
def cmd_evalue(args):
    if args.m <= 0 or args.n <= 0:
        raise ValueError("--m et --n doivent être positifs")
    if args.bits:
        bits = args.score
        print(f"score : {args.score:g} bits")
    else:
        bits = score_en_bits(args.score, args.lam, args.k)
        print(f"score brut : {args.score:g} (λ = {args.lam:g}, K = {args.k:g})")
    e = evalue(bits, args.m, args.n)
    print(f"bit-score : {bits:.2f}")
    print(f"E-value : {e:.3g}  (m = {args.m}, n = {args.n})")
    print(f"p-value : {pvalue(e):.3g}")


def _parser_evalue(sous):
    p = sous.add_parser("evalue", help="E-value d'un score : E = m·n·2^(-S')")
    p.add_argument("--score", type=float, required=True, help="score brut (ou en bits avec --bits)")
    p.add_argument("--m", type=int, required=True, help="longueur de la requête")
    p.add_argument("--n", type=int, required=True, help="taille de la banque (résidus)")
    p.add_argument("--bits", action="store_true", help="--score est déjà un bit-score")
    p.add_argument("--lambda", dest="lam", type=float, default=0.267,
                   help="λ de Karlin-Altschul (défaut 0.267 : BLOSUM62, gap 11/1)")
    p.add_argument("--k", type=float, default=0.041, help="K de Karlin-Altschul (défaut 0.041)")
    p.set_defaults(func=cmd_evalue)


# ---------------------------------------------------------------- fastq-clean
def cmd_fastq_clean(args):
    reads = lire_fastq(args.fichier)
    gardes, st = nettoyer(reads, args.q, args.fenetre, args.min, args.adaptateur)
    gc = contenu_gc("".join(r["seq"] for r in gardes))
    print(f"reads : {st['reads_avant']} -> {st['reads_apres']} "
          f"({st['trop_courts']} trop courts < {args.min} pb)")
    print(f"bases : {st['bases_avant']} -> {st['bases_apres']}")
    print(f"tronqués : {st['tronques']} | adaptateurs retirés : {st['adaptateurs']}")
    print(f"GC après nettoyage : {gc:.1f} %")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(vers_fastq(gardes))
        print(f"FASTQ écrit : {args.out}")


def _parser_fastq_clean(sous):
    p = sous.add_parser("fastq-clean", help="nettoyer un FASTQ (adaptateur, qualité, longueur)")
    p.add_argument("fichier")
    p.add_argument("--q", type=int, default=20, help="qualité moyenne minimale (fenêtre)")
    p.add_argument("--fenetre", type=int, default=4, help="taille de la fenêtre glissante")
    p.add_argument("--min", type=int, default=30, help="longueur minimale gardée")
    p.add_argument("--adaptateur", default="", help="séquence d'adaptateur 3' à retirer")
    p.add_argument("--out", help="FASTQ nettoyé à écrire")
    p.set_defaults(func=cmd_fastq_clean)


# ---------------------------------------------------------------- n50
def cmd_n50(args):
    st = statistiques_assemblage([len(s) for _, s in _sequences(args.fichier)])
    print(f"contigs : {st['contigs']} | total : {st['total']} pb")
    print(f"plus long : {st['plus_long']} | plus court : {st['plus_court']}")
    print(f"N50 : {st['N50']} | L50 : {st['L50']}")


def _parser_n50(sous):
    p = sous.add_parser("n50", help="N50 / L50 d'un FASTA de contigs")
    p.add_argument("fichier")
    p.set_defaults(func=cmd_n50)


# ---------------------------------------------------------------- programme principal
SOUS_COMMANDES = (_parser_align, _parser_extraire, _parser_orf, _parser_motif, _parser_evalue,
                  _parser_fastq_clean, _parser_n50)


def construire_parser():
    parser = argparse.ArgumentParser(prog="alignea_cli",
                                     description="Outils Alignea en ligne de commande.")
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
