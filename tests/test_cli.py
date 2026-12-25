import subprocess
import sys
from pathlib import Path

import pytest

from alignea_cli import main


def _fasta(tmp_path, nom, *entrees):
    f = tmp_path / nom
    f.write_text("".join(f">{i}\n{s}\n" for i, s in entrees))
    return str(f)


def test_cli_sans_gui():
    # sous-processus : les autres tests ont pu importer gui/ dans ce même interpréteur
    code = ("import sys, alignea_cli; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('gui', 'PySide6', 'matplotlib')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


def test_sous_commande_obligatoire(capsys):
    with pytest.raises(SystemExit):
        main([])


# ---------------------------------------------------------------- align
def test_align_global_adn(tmp_path, capsys):
    a = _fasta(tmp_path, "a.fa", ("a", "ACGTACGT"))
    b = _fasta(tmp_path, "b.fa", ("b", "ACGTACGT"))
    assert main(["align", a, b]) == 0
    sortie = capsys.readouterr().out
    assert "score : 8" in sortie and "identité : 100.0 %" in sortie
    assert "ACGTACGT\n||||||||\nACGTACGT" in sortie


def test_align_local_matrice(tmp_path, capsys):
    a = _fasta(tmp_path, "a.fa", ("p1", "GGGGMKVLAAGGGG"))
    b = _fasta(tmp_path, "b.fa", ("p2", "MKVLAA"))
    assert main(["align", a, b, "--mode", "local", "--matrice", "BLOSUM62"]) == 0
    sortie = capsys.readouterr().out
    assert "mode local" in sortie and "BLOSUM62" in sortie
    assert "MKVLAA\n||||||\nMKVLAA" in sortie


def test_align_semi_alias(tmp_path, capsys):
    a = _fasta(tmp_path, "a.fa", ("a", "ACGTAC"))
    b = _fasta(tmp_path, "b.fa", ("b", "GTA"))
    assert main(["align", a, b, "--mode", "semi"]) == 0
    assert "mode semi-global" in capsys.readouterr().out


def test_align_fichier_absent(tmp_path, capsys):
    assert main(["align", str(tmp_path / "x.fa"), str(tmp_path / "y.fa")]) == 1
    assert "erreur" in capsys.readouterr().err


# ---------------------------------------------------------------- orf
ORF = "CC" + "ATG" + "GCT" * 5 + "TAA" + "GG"   # ORF de 6 aa en 3..23 (base 1)


def test_orf_liste_et_gff3(tmp_path, capsys):
    f = _fasta(tmp_path, "s.fa", ("s1", ORF), ("s2", "GG" + ORF))
    sortie_gff = tmp_path / "o.gff3"
    assert main(["orf", f, "--min", "5", "--un-brin", "--gff3", str(sortie_gff)]) == 0
    sortie = capsys.readouterr().out
    assert "s1 : 1 ORF" in sortie and "3-23" in sortie and "MAAAAA" in sortie
    lignes = sortie_gff.read_text().splitlines()
    assert lignes[0] == "##gff-version 3" and lignes.count("##gff-version 3") == 1
    assert [l.split("\t")[:5] for l in lignes[1:]] == [
        ["s1", "Alignea", "ORF", "3", "23"], ["s2", "Alignea", "ORF", "5", "25"]]


def test_orf_seuil_et_proteine(tmp_path, capsys):
    f = _fasta(tmp_path, "s.fa", ("s1", ORF))
    assert main(["orf", f]) == 0
    assert "s1 : 0 ORF" in capsys.readouterr().out
    p = _fasta(tmp_path, "p.fa", ("p", "MKVLWQE"))
    assert main(["orf", p]) == 1


# ---------------------------------------------------------------- motif
def test_motif_prosite(tmp_path, capsys):
    f = _fasta(tmp_path, "p.fa", ("prot", "AACAGCWWCKKC"))
    assert main(["motif", f, "C-x(2,3)-C"]) == 0
    sortie = capsys.readouterr().out
    assert "prot : 3 occurrence(s)" in sortie
    assert "+ 3-6  CAGC\n  + 6-9  CWWC\n  + 9-12  CKKC" in sortie


def test_motif_deux_brins(tmp_path, capsys):
    f = _fasta(tmp_path, "a.fa", ("adn", "GAATTCTTTT"))
    assert main(["motif", f, "A-A-A-A", "--deux-brins"]) == 0
    sortie = capsys.readouterr().out
    assert "- 7-10  AAAA" in sortie


def test_motif_invalide(tmp_path, capsys):
    f = _fasta(tmp_path, "p.fa", ("prot", "ACDE"))
    assert main(["motif", f, "C-x(2,3"]) == 1


# ---------------------------------------------------------------- evalue
def test_evalue_bits(capsys):
    # cours : E = m·n·2^(-S') ; 2^20 · 2^20 · 2^-40 = 1
    assert main(["evalue", "--score", "40", "--bits", "--m", str(2 ** 20), "--n", str(2 ** 20)]) == 0
    sortie = capsys.readouterr().out
    assert "bit-score : 40.00" in sortie and "E-value : 1 " in sortie and "p-value : 0.632" in sortie


def test_evalue_score_brut(capsys):
    assert main(["evalue", "--score", "100", "--m", "250", "--n", "1000000"]) == 0
    sortie = capsys.readouterr().out
    assert "bit-score : 43.13" in sortie and "E-value : 2.6e-05" in sortie


def test_evalue_parametres_invalides(capsys):
    assert main(["evalue", "--score", "50", "--m", "0", "--n", "10"]) == 1
    with pytest.raises(SystemExit):
        main(["evalue", "--score", "50"])


# ---------------------------------------------------------------- fastq-clean
def _fastq(tmp_path, *reads):
    f = tmp_path / "r.fastq"
    f.write_text("".join(f"@{i}\n{s}\n+\n{''.join(chr(q + 33) for q in qs)}\n" for i, s, qs in reads))
    return str(f)


def test_fastq_clean(tmp_path, capsys):
    f = _fastq(tmp_path,
               ("bon", "ACGT" * 10, [30] * 40),
               ("fin_mauvaise", "GGCC" * 10, [30] * 32 + [5] * 8),
               ("court", "ACGT" * 3, [30] * 12))
    sortie_fq = tmp_path / "propre.fastq"
    assert main(["fastq-clean", f, "--q", "20", "--out", str(sortie_fq)]) == 0
    sortie = capsys.readouterr().out
    assert "reads : 3 -> 2 (1 trop courts" in sortie and "tronqués : 1" in sortie
    texte = sortie_fq.read_text().splitlines()
    assert texte[0] == "@bon" and texte[4] == "@fin_mauvaise"
    assert 30 <= len(texte[5]) < 40


def test_fastq_clean_sans_sortie(tmp_path, capsys):
    f = _fastq(tmp_path, ("r", "ACGT" * 10, [40] * 40))
    assert main(["fastq-clean", f, "--min", "10"]) == 0
    sortie = capsys.readouterr().out
    assert "reads : 1 -> 1" in sortie and "GC après nettoyage : 50.0 %" in sortie
    assert "FASTQ écrit" not in sortie


# ---------------------------------------------------------------- n50
def test_n50(tmp_path, capsys):
    # 80 + 70 = 150 >= 300 / 2 -> N50 = 70, L50 = 2
    f = _fasta(tmp_path, "c.fa", *[(f"c{i}", "A" * n) for i, n in enumerate((50, 80, 30, 70, 40, 30))])
    assert main(["n50", f]) == 0
    sortie = capsys.readouterr().out
    assert "contigs : 6 | total : 300 pb" in sortie and "N50 : 70 | L50 : 2" in sortie


def test_n50_fichier_vide(tmp_path, capsys):
    f = tmp_path / "vide.fa"
    f.write_text("")
    assert main(["n50", str(f)]) == 1


# ---------------------------------------------------------------- orf : protéine complète
def _lignes_orf(sortie):
    """(longueur_aa annoncée, protéine affichée) pour chaque ligne d'ORF."""
    res = []
    for ligne in sortie.splitlines():
        champs = ligne.split()
        if len(champs) == 7 and champs[5] == "aa":
            res.append((int(champs[4]), champs[6]))
    return res


@pytest.mark.parametrize("fichier, minimum", [
    (Path(__file__).parent.parent / "exemples" / "orf.fasta", 5),
    (None, 30),
])
def test_orf_proteine_non_tronquee(tmp_path, capsys, fichier, minimum):
    if fichier is None:  # ORF long (82 aa) : pas de troncature au-delà de 60 lettres
        fichier = _fasta(tmp_path, "long.fa", ("long", "ATG" + "GCTAAA" * 40 + "GCT" + "TAA"))
    assert main(["orf", str(fichier), "--min", str(minimum), "--un-brin"]) == 0
    lignes = _lignes_orf(capsys.readouterr().out)
    assert lignes
    for longueur_aa, proteine in lignes:
        assert len(proteine) == longueur_aa and proteine.startswith("M")


# ------------------------------------------------ fichiers de plusieurs séquences
def test_align_avertit_et_permet_de_choisir(tmp_path, capsys):
    a = _fasta(tmp_path, "a.fa", ("x", "ACGTACGT"), ("y", "GGGG"), ("x", "TTTT"))
    b = _fasta(tmp_path, "b.fa", ("z", "GGGG"))
    assert main(["align", a, b]) == 0
    sortie = capsys.readouterr()
    assert sortie.out.startswith("x vs z") and "avertissement" not in sortie.out
    assert "seule x est utilisée" in sortie.err and "--nom-a NOM" in sortie.err and "x, y, x_2" in sortie.err
    assert "b.fa" not in sortie.err                                 # une seule séquence : rien à dire
    assert main(["align", a, b, "--nom-a", "y"]) == 0
    sortie = capsys.readouterr()
    assert sortie.out.startswith("y vs z") and "score : 4" in sortie.out and "seule" not in sortie.err
    assert main(["align", a, a, "--nom-a", "x_2", "--nom-b", "x"]) == 0
    assert capsys.readouterr().out.startswith("x_2 vs x")


def test_align_nom_inconnu(tmp_path, capsys):
    a = _fasta(tmp_path, "a.fa", *((f"s{i}", "ACGT" * (i + 1)) for i in range(30)))
    assert main(["align", a, a, "--nom-a", "absent"]) == 1
    erreur = capsys.readouterr().err
    assert "aucune séquence nommée absent" in erreur and "s0, s1" in erreur and "(30 en tout)" in erreur


def test_align_sequence_ignoree(tmp_path, capsys):
    a = _fasta(tmp_path, "a.fa", ("vide", ""), ("x", "ACGT"))
    assert main(["align", a, a, "--nom-b", "x"]) == 0
    sortie = capsys.readouterr()
    assert sortie.out.startswith("x vs x") and "vide ignorée (séquence vide)" in sortie.err


def test_les_autres_commandes_traitent_toutes_les_sequences(tmp_path, capsys):
    a = _fasta(tmp_path, "a.fa", ("x", "ACGTACGT"), ("y", "GGACGG"))
    assert main(["motif", a, "A-C-G"]) == 0
    sortie = capsys.readouterr()
    assert "x : 2 occurrence(s)" in sortie.out and "y : 1 occurrence(s)" in sortie.out and not sortie.err


@pytest.mark.parametrize("ordre", [(0, 1, 2), (2, 0, 1), (0, 2, 1)])
@pytest.mark.parametrize("option", ["a", "b"])
def test_align_prend_la_sequence_qui_porte_vraiment_ce_nom(tmp_path, capsys, ordre, option):
    entrees = [("x", "ACGTACGT"), ("x", "GGGGGGGG"), ("x_2", "TTTTTTTT")]
    n = _fasta(tmp_path, "n.fasta", *(entrees[i] for i in ordre))
    q = _fasta(tmp_path, "q.fasta", ("q", "TTTTTTTT"))
    fichiers = [n, q] if option == "a" else [q, n]
    for nom, score in (("x_2", 8), ("x_3", None)):          # +1 par base identique ; x_3 : aucune base commune
        assert main(["align", *fichiers, f"--nom-{option}", nom]) == 0
        sortie = capsys.readouterr().out
        assert sortie.startswith(f"{nom} vs q" if option == "a" else f"q vs {nom}")
        assert ("TTTTTTTT" in sortie.replace("q", "")) and (score is None) == ("GGGG" in sortie)
        assert score is None or f"score : {score}" in sortie


def test_align_nom_d_une_sequence_ignoree(tmp_path, capsys):
    n = _fasta(tmp_path, "n.fasta", ("x", "ACGT"), ("x", "GGGG"), ("x_2", ""))
    assert main(["align", n, n, "--nom-b", "x_2"]) == 1     # surtout pas le second x
    assert "aucune séquence nommée x_2" in capsys.readouterr().err
