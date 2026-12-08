"""Tests du point sécurité : accessions, Entrez, plafond de taille, XML BLAST (sans Qt)."""
import io
import subprocess
import sys
from pathlib import Path

import pytest
from Bio import Entrez

from core import blast, fasta, fastq, fichiers, genbank, ncbi


def test_sans_qt():
    code = ("import sys, core.ncbi, core.fichiers, core.blast; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'matplotlib')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


# ------------------------------------------------------------------ accessions
@pytest.mark.parametrize("accession", ["NM_000546", "NM_000546.6", "P10599", "NP_003320.2",
                                       "  XM_001172077.6 \n", "a_b.c"])
def test_accessions_valides(accession):
    assert ncbi.valider_accession(accession) == accession.strip()


@pytest.mark.parametrize("accession", ["", "   ", "../etc/passwd", "NM 000546", "NM/1",
                                       "NM\\1", "NM_1;rm", "é123", "NM_1\nNM_2", "..", ".",
                                       "C:", "NM-1", None])
def test_accessions_refusees(accession):
    with pytest.raises(ValueError, match="accession NCBI invalide"):
        ncbi.valider_accession(accession)


def test_accession_refusee_avant_tout_fichier(tmp_path):
    with pytest.raises(ValueError):
        ncbi.telecharger_fasta("../evasion", "a@b.fr", cache=tmp_path / "cache")
    assert not (tmp_path / "evasion.fasta").exists() and not (tmp_path / "cache").exists()


# ------------------------------------------------------------------ Entrez
def test_configurer_entrez(monkeypatch):
    for attribut in ("email", "tool", "api_key"):
        monkeypatch.setattr(Entrez, attribut, getattr(Entrez, attribut, None))
    assert ncbi.configurer_entrez("moi@exemple.fr", {}) == "moi@exemple.fr"
    assert (Entrez.email, Entrez.tool, Entrez.api_key) == ("moi@exemple.fr", "alignea", None)
    env = {"NCBI_EMAIL": "env@exemple.fr", "NCBI_API_KEY": "cle123"}
    assert ncbi.configurer_entrez("", env) == "env@exemple.fr"         # champ vide : variable
    assert Entrez.api_key == "cle123"
    assert ncbi.configurer_entrez("champ@exemple.fr", env) == "champ@exemple.fr"
    with pytest.raises(ValueError, match="NCBI_EMAIL"):
        ncbi.configurer_entrez("  ", {})


# ------------------------------------------------------------------ plafond de taille
def test_verifier_taille(tmp_path):
    f = tmp_path / "a.fasta"
    f.write_text(">a\nACGT\n")
    assert fichiers.verifier_taille(f, maximum=100) == f.stat().st_size
    with pytest.raises(ValueError, match="trop volumineux"):
        fichiers.verifier_taille(f, maximum=5)
    assert fichiers.TAILLE_MAX == 200 * 1024 * 1024


def test_lecteurs_plafonnes(tmp_path, monkeypatch):
    fa = tmp_path / "a.fasta"
    fa.write_text(">a\nACGTACGT\n")
    fq = tmp_path / "a.fastq"
    fq.write_text("@r1\nACGT\n+\nIIII\n")
    gb = tmp_path / "a.gb"
    gb.write_text("LOCUS       X\n//\n")
    assert fasta.lire_fasta(fa) == [("a", "ACGTACGT")]
    with pytest.raises(ValueError, match="trop volumineux"):
        fasta.lire_fasta(fa, taille_max=4)
    with pytest.raises(ValueError, match="trop volumineux"):
        fastq.lire_fastq(fq, taille_max=4)
    # lecteurs sans paramètre : plafond global abaissé pour le test
    monkeypatch.setattr(fichiers, "TAILLE_MAX", 4)
    monkeypatch.setattr(genbank, "verifier_taille",
                        lambda chemin, maximum=4: fichiers.verifier_taille(chemin, maximum))
    for lire in (genbank.lire_sequences, genbank.lire_enregistrements):
        with pytest.raises(ValueError, match="trop volumineux"):
            lire(gb)


# ------------------------------------------------------------------ XML BLAST
ENTETE_NCBI = ('<?xml version="1.0"?>\n<!DOCTYPE BlastOutput PUBLIC "-//NCBI//NCBI BlastOutput/EN" '
               '"http://www.ncbi.nlm.nih.gov/dtd/NCBI_BlastOutput.dtd">\n')
BOMBE = ('<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]>'
         '<BlastOutput>&b;</BlastOutput>')
EXTERNE = ('<?xml version="1.0"?><!DOCTYPE l [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
           '<BlastOutput>&x;</BlastOutput>')


@pytest.mark.parametrize("avec_defusedxml", [True, False])
def test_xml_blast(monkeypatch, avec_defusedxml):
    if avec_defusedxml and blast._xml_sur is None:
        pytest.skip("defusedxml non installé (CI)")
    if not avec_defusedxml:
        monkeypatch.setattr(blast, "_xml_sur", None)                    # contrôle de repli
    vide = ENTETE_NCBI + ('<BlastOutput><BlastOutput_query-len>10</BlastOutput_query-len>'
                          '<BlastOutput_iterations><Iteration><Iteration_hits></Iteration_hits>'
                          '</Iteration></BlastOutput_iterations></BlastOutput>')
    assert blast.verifier_xml(vide) == vide                             # DOCTYPE NCBI accepté
    for dangereux in (BOMBE, EXTERNE):
        with pytest.raises(RuntimeError, match="refusé"):
            blast.analyser_xml(io.StringIO(dangereux))
