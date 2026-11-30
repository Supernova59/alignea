"""Calculs et mise en forme des réponses du bot : fonctions pures (core/ uniquement,
pas de discord), testées dans tests/test_bot_format.py.
Chaque fonction texte_* lève ValueError avec un message lisible si l'entrée est invalide."""
from core.alignement import aligner_complet, type_sequence
from core.annotation import chercher_orfs
from core.blast import PROGRAMMES as PROGRAMMES_BLAST
from core.comparaison import choisir_bareme, pourcentage_identite
from core.export import blocs_alignement
from core.fasta import lire_fasta_texte
from core.fastq import statistiques_assemblage
from core.stats import evalue, pvalue, score_en_bits

LIMITE_MESSAGE = 2000          # caractères par message Discord
MAX_ALIGN = 5_000              # par séquence (alignement en O(n·m))
MAX_ORF = 1_000_000            # par séquence
MAX_FICHIER = 5_000_000        # octets d'un fichier joint
MODES = {"global": "global", "local": "local", "semi": "semi-global"}
MAX_BLAST = 10_000             # résidus envoyés au NCBI depuis le bot
# toutes les bases proposées par core.blast, dans l'ordre (la validité selon le programme
# est vérifiée par core.blast.lancer_blast)
BASES_BLAST = tuple(dict.fromkeys(b for bases in PROGRAMMES_BLAST.values() for b in bases))


def bloc_code(texte, limite=LIMITE_MESSAGE):
    """Met le texte dans un bloc de code sans dépasser `limite` caractères.
    Retourne (message, tronque) ; si tronqué, le message l'indique."""
    entete, fin = "```\n", "\n```"
    if len(entete) + len(texte) + len(fin) <= limite:
        return entete + texte + fin, False
    note = "\n… (tronqué, résultat complet en pièce jointe)"
    garde = texte[:limite - len(entete) - len(fin) - len(note)]
    garde = garde[:garde.rfind("\n")] if "\n" in garde else garde
    return entete + garde + note + fin, True


def lire_entree(texte, maximum):
    """Séquences d'un texte collé (FASTA ou séquence brute), en majuscules, avec contrôle de taille."""
    try:
        sequences = lire_fasta_texte(texte)
    except ValueError as e:
        raise ValueError(f"FASTA illisible : {e}")
    sequences = [(i, s.upper()) for i, s in sequences if s]
    if not sequences:
        raise ValueError("aucune séquence trouvée")
    for ident, seq in sequences:
        if len(seq) > maximum:
            raise ValueError(f"{ident} : {len(seq)} caractères (maximum {maximum})")
    return sequences


def decoder_fichier(contenu):
    """Texte d'un fichier joint (octets), avec contrôle de taille."""
    if len(contenu) > MAX_FICHIER:
        raise ValueError(f"fichier trop gros (maximum {MAX_FICHIER // 1_000_000} Mo)")
    try:
        return contenu.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("le fichier n'est pas un texte (FASTA attendu)")


def texte_evalue(score, m, n, bits=False, lam=0.267, k=0.041):
    if m <= 0 or n <= 0:
        raise ValueError("m et n doivent être positifs")
    s_bits = score if bits else score_en_bits(score, lam, k)
    e = evalue(s_bits, m, n)
    origine = "score en bits" if bits else f"score brut {score:g} (λ = {lam:g}, K = {k:g})"
    return (f"{origine}\nbit-score : {s_bits:.2f}\n"
            f"E-value : {e:.3g}  (m = {m}, n = {n})\np-value : {pvalue(e):.3g}")


def texte_orfs(texte, minimum=30):
    if minimum < 1:
        raise ValueError("min doit être >= 1")
    lignes = []
    for ident, seq in lire_entree(texte, MAX_ORF):
        if type_sequence(seq) != "nucleotide":
            raise ValueError(f"{ident} n'est pas une séquence d'ADN")
        orfs = chercher_orfs(seq, minimum)
        lignes.append(f"{ident} : {len(orfs)} ORF complet(s) (ATG → stop, ≥ {minimum} aa)")
        for o in orfs:
            lignes.append(f"  {o['brin']} cadre {o['cadre']:>2}  {o['debut']}-{o['fin']}  "
                          f"{o['longueur_aa']} aa  {o['proteine']}")
    return "\n".join(lignes)


def texte_align(texte_a, texte_b, mode="global"):
    if mode not in MODES:
        raise ValueError("mode : global, local ou semi")
    (id_a, a), (id_b, b) = lire_entree(texte_a, MAX_ALIGN)[0], lire_entree(texte_b, MAX_ALIGN)[0]
    params, bareme = choisir_bareme(a, b)
    score, la, lb, _, _ = aligner_complet(a, b, MODES[mode], **params)
    lignes = [f"mode {MODES[mode]} | {bareme}", f"score : {score:g}",
              f"identité : {pourcentage_identite(la, lb):.1f} % (longueur {len(la)})", ""]
    return "\n".join(lignes + blocs_alignement(la, lb)).rstrip("\n")


def texte_n50(texte):
    st = statistiques_assemblage([len(s) for _, s in lire_entree(texte, MAX_FICHIER)])
    return (f"contigs : {st['contigs']} | total : {st['total']} pb\n"
            f"plus long : {st['plus_long']} | plus court : {st['plus_court']}\n"
            f"N50 : {st['N50']} | L50 : {st['L50']}")


def sequence_blast(texte):
    """Séquence unique à envoyer au BLAST (FASTA ou brute), avec contrôle de taille."""
    sequences = lire_entree(texte, MAX_BLAST)
    if len(sequences) > 1:
        raise ValueError(f"une seule séquence par BLAST ({len(sequences)} trouvées)")
    return sequences[0][1]


def _court(texte, largeur):
    return texte if len(texte) <= largeur else texte[:largeur - 1] + "…"


def description_courte(titre):
    """Nom principal d'un titre de hit (« RecName: Full=X; Short=Y » de SwissProt → « X »)."""
    if titre.startswith("RecName: Full="):
        titre = titre[len("RecName: Full="):].split(";")[0]
    return titre.strip()


def texte_blast(hits, programme, base, largeur=30):
    """Tableau compact des hits de core.blast.analyser_xml."""
    entete = f"{programme} contre {base} : {len(hits)} hit(s)"
    if not hits:
        return entete + "\naucun hit significatif"
    lignes = [entete, "",
              f"{'accession':<14}{'description':<{largeur + 1}}{'E-value':>9} {'ident':>6} {'couv':>5}"]
    for h in hits:
        lignes.append(f"{_court(h['accession'], 13):<14}{_court(description_courte(h['titre']), largeur):<{largeur + 1}}"
                      f"{h['evalue']:>9.2g} {h['identite']:>5.1f}% {h['couverture']:>4.0f}%")
    return "\n".join(lignes)
