# Alignea

*[English version](README.en.md)*

[![CI](https://github.com/Supernova59/alignea/actions/workflows/ci.yml/badge.svg)](https://github.com/Supernova59/alignea/actions/workflows/ci.yml)

Application de bureau (Python + PySide6) pour faire de la bio-informatique plus facilement.

## Fonctions
- Liste des séquences toujours visible : fichiers FASTA, GenBank ou EMBL (autant qu'on veut, glisser-déposer),
  téléchargements NCBI et résultats BLAST. On y choisit A, B et C, à la souris ou au clavier
- Téléchargement NCBI (cache local) et recherche NCBI par mot-clé
- Dotplot jusqu'à 20 000 × 20 000 (fenêtre réglable, option complément inverse) : zoom, positions et lettres au survol,
  choix d'une diagonale avec ses positions et son alignement
- Extraction d'un morceau de séquence (positions, complément inverse) vers la liste, depuis la liste, une diagonale, une
  région commune ou un ORF
- Alignement de deux séquences : global, semi-global, local ; ADN (barème modifiable) et protéines (BLOSUM62)
- Comparaison de trois séquences (A/B/C) avec résumé et dotplots par paire
- Régions communes à trois séquences, ou à deux (segment absent de la troisième) : positions exactes, carte, export CSV
- Programmation dynamique pas à pas (global, semi-global, local) : chaque calcul est expliqué, l'alignement
  se reconstruit étape par étape, et tous les chemins optimaux sont consultables
- Significativité par mélange (type PRSS)
- Motifs Prosite (recherche sur les deux brins)
- Traduction, recherche d'ORF (la protéine s'ajoute à la liste en un clic), hydropathie de Kyte-Doolittle
- Alignement multiple (MUSCLE inclus sous Windows ; Clustal Omega ou MAFFT si installés) et phylogénie (UPGMA, NJ),
  à partir des séquences sélectionnées dans la liste ou d'un multi-FASTA
- Exports : figures PNG/SVG (dotplot entier ou zone affichée), tableaux CSV, alignement texte et FASTA aligné, rapport HTML autonome
- Sessions enregistrables (liste des séquences, paramètres, fenêtres ouvertes)
- Rich Presence Discord (facultative)

## Captures d'écran
![Fenêtre principale : dotplot et alignement de deux thiorédoxines](docs/screenshots/principale.png)

| Comparaison A/B/C | Hydropathie |
|---|---|
| ![Comparaison de trois séquences](docs/screenshots/trio.png) | ![Profil de Kyte-Doolittle](docs/screenshots/hydropathie.png) |
| **Programmation dynamique** | **Thème sombre** |
| ![Matrice de programmation dynamique, traceback en cours](docs/screenshots/programmation-dynamique.png) | ![Thème sombre](docs/screenshots/sombre.png) |
| **Régions communes A/B/C** | **Dotplot agrandi, diagonale choisie** |
| ![Carte et positions des régions communes](docs/screenshots/regions.png) | ![Dotplot de 6 000 lettres, diagonale choisie](docs/screenshots/dotplot.png) |

## La liste des séquences
| Action | Souris | Clavier |
|---|---|---|
| Ajouter des fichiers | « Ajouter… », ou les déposer dans la fenêtre | Ctrl+L |
| Utiliser la ligne comme A, B ou C | boutons A, B, C | touches A, B, C |
| Chercher un nom | champ de recherche | Ctrl+F |
| Extraire un morceau | « Extraire un morceau… », ou clic droit | E |
| Retirer | « Retirer » (confirmation si la séquence est utilisée) | Suppr |
| Replier ou déplier la liste | ◂ / ▸ | F9 |

Un fichier d'une seule séquence chargé dans A ou B y va directement. S'il en contient plusieurs, elles vont toutes dans
la liste et tu choisis. Deux séquences différentes de même nom sont gardées : la seconde s'appelle `nom_2`,
ou prend le premier numéro libre. Si A, B ou C change, les résultats affichés restent, avec un avertissement.

Un morceau extrait s'ajoute à la liste avec un nom qui dit d'où il vient : `NM_000546_100-250`, et `NM_000546_100-250_rc`
pour le complément inverse. Les positions commencent à 1, bornes comprises, et sont toujours celles de la séquence
d'origine.

## Le dotplot
| Action | Souris | Clavier (dotplot sélectionné) |
|---|---|---|
| Zoomer | molette, sur le pointeur ; boutons − et + | − et + |
| Déplacer la vue | glisser | Ctrl + flèches |
| Zoomer sur une zone | Maj + glisser, ou « Zone » | Maj + flèches, puis Entrée |
| Lire une position et ses lettres | survol | flèches |
| Choisir une diagonale | clic | flèches, puis Entrée |
| Revenir à la vue entière | « Vue entière » | Début |
| Agrandir, puis revenir | « Agrandir », « Réduire » | Ctrl+Maj+R, puis Ctrl+0 ou Échap |

La diagonale choisie s'affiche avec ses positions en A et en B et son alignement ; « Extraire… » ajoute les deux morceaux à
la liste. Une interruption plus courte que la fenêtre, ou trop petite pour se voir à ce niveau de zoom, est enjambée.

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

    python alignea_cli.py align A.fasta B.fasta --mode global|local|semi [--matrice BLOSUM62] [--nom-a NOM] [--nom-b NOM]
    python alignea_cli.py extraire seq.fasta --debut 100 --fin 250 [--inverse] [--nom NOM] [--out morceau.fasta]
    python alignea_cli.py orf seq.fasta --min 30 [--un-brin] [--gff3 sortie.gff3]
    python alignea_cli.py motif seq.fasta "C-x(2,4)-C" [--deux-brins]
    python alignea_cli.py evalue --score S --m M --n N [--bits | --lambda 0.267 --k 0.041]
    python alignea_cli.py fastq-clean lecture.fastq --q 20 [--min 30] [--adaptateur SEQ] [--out propre.fastq]
    python alignea_cli.py n50 contigs.fasta

Si un fichier contient plusieurs séquences, `align` et `extraire` prennent la première et le signalent sur la sortie
d'erreur ; `--nom-a` et `--nom-b`, ou `--nom`, permettent de choisir. `orf`, `motif` et `n50` traitent toutes les séquences.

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
Menu Aide > Exemples : des cas prêts à lancer, avec le résultat attendu.

Le dossier `exemples/` contient des fichiers à ouvrir : alignement semi-global (`m1`, `m2`), local (`a2`, `b2`),
thioredoxines (`trx_hp`, `trx_sa`, `trx2`), ORF (`orf`), région hydrophobe (`tm`), trio (`t1`, `t2`, `t3`).

## Donner son avis
Un bug, une idée ? [Ouvre une issue](https://github.com/Supernova59/alignea/issues/new/choose), ou passe
dans l'application par Aide > Signaler un problème. Les issues sont publiques : ni e-mail ni données sensibles.

## Licence
Licence : GPL-3.0-or-later (voir [LICENSE](LICENSE)).
