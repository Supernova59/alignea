# Alignea

*[Version française](README.md)*

A desktop application (Python + PySide6) that makes everyday bioinformatics easier. The interface is in French.

![Main window: dot plot and alignment of two thioredoxins](docs/screenshots/principale.png)

## Features
- FASTA, GenBank and EMBL files, NCBI search and download, BLAST
- Dot plots; pairwise alignment (global, semi-global, local; DNA scores or BLOSUM62)
- Dynamic programming matrix (global, semi-global, local), step by step, with every computation shown and all
  optimal paths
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
