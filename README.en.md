# Alignea

*[Version française](README.md)*

A desktop application (Python + PySide6) that helps bioinformatics students **understand** their analyses,
not just get a result. The interface is in French.

## Learn
Open **Analyses > Programmation dynamique**; no file is needed.
- **Step by step** (“Comprendre le calcul”): watch the matrix fill up, then the alignment being rebuilt. Every
  computation is explained, in global, semi-global and local mode, and all optimal paths can be browsed.
- **Practice** (“M'exercer”): fill in the matrix, trace the path, give the score and the alignment. Alignea explains
  mistakes without giving the answer away, offers progressive hints, and ends with a summary. There are three
  levels, and the same exercise number always gives the same exercise.

![Dynamic programming, step by step](docs/screenshots/programmation-dynamique.png)

## Analyse
- FASTA, GenBank and EMBL files, NCBI search and download, BLAST
- Dot plots; pairwise alignment (global, semi-global, local; DNA scores or BLOSUM62)
- Three-sequence comparison, with the exact regions shared by all three or by only two
- Significance by shuffling, Prosite patterns, translation and ORFs, Kyte-Doolittle hydropathy
- Multiple alignment (MUSCLE is included on Windows), phylogeny (UPGMA, NJ, bootstrap), FASTQ and N50
- PNG/SVG, CSV, FASTA and standalone HTML report exports; sessions

## Download (Windows)
Get the zip from the **[latest release](https://github.com/Supernova59/alignea/releases/latest)**, unzip it and run
`Alignea.exe`. The program is not signed, so SmartScreen may stop it: choose “More info”, then “Run anyway”.
Check the SHA-256 of the zip first ([docs/windows.md](docs/windows.md), in French).

## Run from source
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python main.py

Tests: `python -m pytest` (logic, without PySide6) and `python -m pytest tests_gui` (interface, no display needed).

## Feedback and licence
Bugs and ideas: [open an issue](https://github.com/Supernova59/alignea/issues/new/choose). Issues are public, so
please leave out e-mail addresses and sensitive data. Licence: GPL-3.0-or-later ([LICENSE](LICENSE)).
