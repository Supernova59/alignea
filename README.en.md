# Alignea

*[Version française](README.md)*

A desktop application (Python + PySide6) that makes everyday bioinformatics easier. The interface is in French.

![Main window: dot plot and alignment of two thioredoxins](docs/screenshots/principale.png)

## Features
- A sequence list that is always visible: FASTA, GenBank and EMBL files (as many as you like, drag and drop), NCBI
  downloads and BLAST hits. Pick A, B and C from it with the mouse or the A, B and C keys
- NCBI search and download, BLAST
- Dot plots up to 20,000 × 20,000: zoom at the pointer, pan, zoom to an area, positions and letters under the pointer.
  Click a diagonal to get its positions and alignment. Everything also works from the keyboard
- Extract a piece of a sequence (start, end, reverse complement) into the list, from the list itself, a diagonal, a shared
  region or an ORF. Positions start at 1, both ends included, and always refer to the original sequence
- Pairwise alignment (global, semi-global, local; DNA scores or BLOSUM62)
- Dynamic programming matrix (global, semi-global, local), step by step, with every computation shown and all
  optimal paths
- Three-sequence comparison, with the exact regions shared by all three or by only two
- Significance by shuffling, Prosite patterns, translation and ORFs (add the protein to the
  list in one click), Kyte-Doolittle hydropathy
- Multiple alignment (MUSCLE is included on Windows), phylogeny (UPGMA, NJ, bootstrap) from
  the sequences selected in the list or a multi-FASTA file; FASTQ and N50
- PNG/SVG, CSV, FASTA and standalone HTML report exports; sessions

If a file holds several sequences, they all go to the list and you choose; the program never picks one for you. On the
command line, `align` uses the first one and says so on standard error; `--nom-a` and `--nom-b` select by name.

Command line, to extract a piece as FASTA (`--inverse` for the reverse complement):

    python alignea_cli.py extraire seq.fasta --debut 100 --fin 250 [--inverse] [--nom NAME] [--out piece.fasta]

## Download (Windows)
Get the zip from the **[latest release](https://github.com/Supernova59/alignea/releases/latest)**, unzip it and run
`Alignea.exe`. The program is not signed, so SmartScreen may stop it: choose “More info”, then “Run anyway”.
Check the SHA-256 of the zip first ([docs/windows.md](docs/windows.md), in French).

## Run from source
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python main.py

Tests: `python -m pytest` (logic, without PySide6) and `python -m pytest tests_gui` (interface, no display needed).

## Examples
Help menu (Aide > Exemples): ready-to-run cases with the expected result. The `exemples/` folder has files to open.

## Feedback and licence
Bugs and ideas: [open an issue](https://github.com/Supernova59/alignea/issues/new/choose). Issues are public, so
please leave out e-mail addresses and sensitive data. Licence: GPL-3.0-or-later ([LICENSE](LICENSE)).
