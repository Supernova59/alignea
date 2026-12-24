# Alignea

*[English version](README.en.md)*

[![CI](https://github.com/Supernova59/alignea/actions/workflows/ci.yml/badge.svg)](https://github.com/Supernova59/alignea/actions/workflows/ci.yml)

Application de bureau (Python + PySide6) pour faire de la bio-informatique plus facilement.

## Fonctions
- Chargement de FASTA (glisser-déposer), téléchargement NCBI (cache local) et recherche NCBI par mot-clé
- Dotplot (fenêtre réglable, option complément inverse)
- Alignement de deux séquences : global, semi-global, local ; ADN (barème modifiable) et protéines (BLOSUM62)
- Comparaison de trois séquences (A/B/C) avec résumé et dotplots par paire
- Régions communes à trois séquences, ou à deux (segment absent de la troisième) : positions exactes, carte, export CSV
- Programmation dynamique pas à pas (global, semi-global, local) : chaque calcul est expliqué, l'alignement
  se reconstruit sous tes yeux, et tous les chemins optimaux sont consultables
- Mode exercice à trois niveaux : tu remplis la matrice, traces le chemin et donnes l'alignement. Alignea
  explique tes erreurs, donne des indices progressifs et un bilan
- Significativité par mélange (type PRSS)
- Motifs Prosite (recherche sur les deux brins)
- Traduction, recherche d'ORF, hydropathie de Kyte-Doolittle
- Alignement multiple (MUSCLE inclus sous Windows ; Clustal Omega ou MAFFT si installés)
- Exports : figures PNG/SVG, tableaux CSV, alignement texte et FASTA aligné, rapport HTML autonome
- Sessions enregistrables (séquences, paramètres, fenêtres ouvertes)
- Rich Presence Discord (facultative)

## Apprendre avec Alignea
Menu **Analyses > Programmation dynamique**, sans rien charger :
1. « Comprendre le calcul » : clique sur « Lecture » et regarde la matrice se remplir, puis l'alignement se construire.
2. « M'exercer » : choisis un niveau et remplis la matrice. Un même numéro redonne toujours le même exercice,
   pratique pour le refaire ou le partager.

## Captures d'écran
![Fenêtre principale : dotplot et alignement de deux thiorédoxines](docs/screenshots/principale.png)

| Comparaison A/B/C | Hydropathie |
|---|---|
| ![Comparaison de trois séquences](docs/screenshots/trio.png) | ![Profil de Kyte-Doolittle](docs/screenshots/hydropathie.png) |
| **Programmation dynamique** | **Thème sombre** |
| ![Matrice de programmation dynamique, traceback en cours](docs/screenshots/programmation-dynamique.png) | ![Thème sombre](docs/screenshots/sombre.png) |
| **Exercice corrigé** | **Régions communes A/B/C** |
| ![Matrice remplie par l'étudiant, erreur expliquée](docs/screenshots/exercice.png) | ![Carte et positions des régions communes](docs/screenshots/regions.png) |

## Télécharger (Windows)
Zip prêt à l'emploi : **[dernière version](https://github.com/Supernova59/alignea/releases/latest)**.
Le décompresser, puis lancer `Alignea.exe`. L'exécutable n'étant pas signé, Windows SmartScreen
peut l'arrêter : « Informations complémentaires », puis « Exécuter quand même ». Vérifier
d'abord l'empreinte SHA-256 du zip ([docs/windows.md](docs/windows.md#vérifier-le-téléchargement)).

## Installation (Ubuntu / WSL)
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    sudo apt install clustalo    # pour l'alignement multiple

## Lancer
    ./lancer.sh        # ou : python main.py

## Windows
Application autonome `Alignea.exe` construite avec PyInstaller : voir [docs/windows.md](docs/windows.md)
(`build_windows.ps1`, à lancer dans PowerShell).

## Ligne de commande (sans interface graphique)
`alignea_cli.py` réutilise `core/` ; les fichiers peuvent être en FASTA, GenBank ou EMBL.

    python alignea_cli.py align A.fasta B.fasta --mode global|local|semi [--matrice BLOSUM62]
    python alignea_cli.py orf seq.fasta --min 30 [--un-brin] [--gff3 sortie.gff3]
    python alignea_cli.py motif seq.fasta "C-x(2,4)-C" [--deux-brins]
    python alignea_cli.py evalue --score S --m M --n N [--bits | --lambda 0.267 --k 0.041]
    python alignea_cli.py fastq-clean lecture.fastq --q 20 [--min 30] [--adaptateur SEQ] [--out propre.fastq]
    python alignea_cli.py n50 contigs.fasta

`python alignea_cli.py <commande> -h` détaille les options. Code de sortie 1 en cas d'erreur.

## Bot Discord
`bot/bot.py` (discord.py, commandes slash `/evalue`, `/orf`, `/align`, `/n50`) réutilise `core/` ;
la mise en forme est dans `bot/format.py` (testée sans discord).

    pip install -r bot/requirements.txt
    export DISCORD_BOT_TOKEN=...      # variable d'environnement uniquement, jamais dans un fichier suivi
    export DISCORD_GUILD_ID=...       # facultatif : commandes disponibles tout de suite sur ce serveur
    python -m bot.bot

Limites : 5 000 caractères par séquence pour `/align`, 1 Mb pour `/orf`, fichiers joints de 5 Mo ;
une réponse de plus de 2 000 caractères est tronquée et envoyée en entier en pièce jointe.

## Tests
    python -m pytest               # logique (core/), sans PySide6
    python -m pytest tests_gui     # interface, sans écran

## Exemples
Le dossier `exemples/` contient des FASTA pour tester : cas de TP, alignement semi-global (`m1`, `m2`),
thioredoxines (`trx_hp`, `trx_sa`, `trx2`), ORF (`orf`), région hydrophobe (`tm`), trio (`t1`, `t2`, `t3`).

## Donner son avis
Un bug, une idée ? [Ouvre une issue](https://github.com/Supernova59/alignea/issues/new/choose), ou passe
dans l'application par Aide > Signaler un problème. Les issues sont publiques : ni e-mail ni données sensibles.

## Licence
Licence : GPL-3.0-or-later (voir [LICENSE](LICENSE)).
