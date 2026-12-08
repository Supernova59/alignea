"""Bot Discord d'Alignea (commandes slash). Les calculs viennent de core/ via bot/format.py.

Lancer depuis la racine du projet :
    pip install -r bot/requirements.txt
    export DISCORD_BOT_TOKEN=...          # jamais dans le code ni dans un fichier suivi
    export DISCORD_GUILD_ID=...           # facultatif : synchro immédiate sur un serveur
    python -m bot.bot
"""
import asyncio
import io
import logging
import os
import sys
import threading
import time
import urllib.error

import discord
from discord import app_commands

from bot import format as fmt
from core.blast import Annulation, lancer_blast
from core.version import NOM, VERSION

log = logging.getLogger("alignea.bot")


class Bot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default(),
                         activity=discord.Game(f"{NOM} {VERSION}"))
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        guild_id = os.environ.get("DISCORD_GUILD_ID")
        if guild_id:
            guild = discord.Object(id=int(guild_id))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()  # global : peut mettre jusqu'à une heure à apparaître


bot = Bot()


async def _repondre(interaction, calcul, *args, defere=True, joint=None):
    """Lance `calcul(*args)` hors de la boucle d'événements, puis répond (bloc de code,
    pièce jointe si le texte dépasse la limite Discord). defere : defer() puis followup.
    joint : pièce jointe dont le texte est passé en premier argument (lue après defer)."""
    if defere:
        await interaction.response.defer(thinking=True)
    envoyer = interaction.followup.send if defere else interaction.response.send_message
    try:
        if joint is not None:
            args = (await _texte_joint(joint),) + args
        texte = await asyncio.to_thread(calcul, *args)
    except ValueError as e:
        await envoyer(f"Erreur : {e}", ephemeral=True)
        return
    except Exception:
        log.exception("échec de %s", calcul.__name__)
        await envoyer("Erreur interne pendant le calcul.", ephemeral=True)
        return
    await _envoyer_texte(envoyer, texte)


async def _envoyer_texte(envoyer, texte):
    """Bloc de code ; pièce jointe avec le texte complet s'il dépasse la limite Discord."""
    message, tronque = fmt.bloc_code(texte)
    if tronque:
        fichier = discord.File(io.BytesIO(texte.encode("utf-8")), filename="resultat.txt")
        await envoyer(message, file=fichier)
    else:
        await envoyer(message)


async def _texte_joint(fichier):
    if fichier.size > fmt.MAX_FICHIER:
        raise ValueError(f"fichier trop gros (maximum {fmt.MAX_FICHIER // 1_000_000} Mo)")
    return fmt.decoder_fichier(await fichier.read())


@bot.tree.command(name="evalue", description="E-value et bit-score d'un score (E = m·n·2^-S')")
@app_commands.describe(score="score brut (ou en bits si bits=True)", m="longueur de la requête",
                       n="taille de la banque (résidus)", bits="le score est déjà en bits")
async def cmd_evalue(interaction: discord.Interaction, score: float, m: int, n: int,
                     bits: bool = False):
    await _repondre(interaction, fmt.texte_evalue, score, m, n, bits, defere=False)


@bot.tree.command(name="orf", description="ORF (ATG → stop, 6 cadres) d'une séquence d'ADN")
@app_commands.describe(sequence="séquence collée (brute ou FASTA)", fichier="ou un FASTA joint",
                       minimum="longueur minimale en acides aminés")
@app_commands.rename(minimum="min")
async def cmd_orf(interaction: discord.Interaction, sequence: str | None = None,
                  fichier: discord.Attachment | None = None,
                  minimum: app_commands.Range[int, 1, 10_000] = 30):
    if fichier:
        await _repondre(interaction, fmt.texte_orfs, minimum, joint=fichier)
    else:
        await _repondre(interaction, fmt.texte_orfs, sequence or "", minimum)


@bot.tree.command(name="align", description="Alignement de deux séquences (score, identité)")
@app_commands.describe(sequence_a="séquence A", sequence_b="séquence B", mode="type d'alignement")
@app_commands.choices(mode=[app_commands.Choice(name=m, value=m) for m in fmt.MODES])
async def cmd_align(interaction: discord.Interaction, sequence_a: str, sequence_b: str,
                    mode: str = "global"):
    await _repondre(interaction, fmt.texte_align, sequence_a, sequence_b, mode)


@bot.tree.command(name="n50", description="N50 / L50 d'un FASTA de contigs joint")
@app_commands.describe(fichier="FASTA des contigs")
async def cmd_n50(interaction: discord.Interaction, fichier: discord.Attachment):
    await _repondre(interaction, fmt.texte_n50, joint=fichier)


# ---------------------------------------------------------------- BLAST (serveurs du NCBI)
# Règles d'usage du NCBI : pas plus d'une requête toutes les 10 s depuis une même machine.
# La pause est donc globale au bot ; en plus, un seul BLAST à la fois par utilisateur.
BLAST_DELAI = 300              # secondes avant d'abandonner l'attente du NCBI
BLAST_PAUSE = 10               # secondes minimum entre deux soumissions
_blast_en_cours = set()        # utilisateurs ayant un BLAST en cours (thread encore actif)
_blast_tour = asyncio.Lock()   # sérialise les soumissions pour respecter BLAST_PAUSE
_blast_dernier = float("-inf")


async def _attendre_tour_blast():
    global _blast_dernier
    async with _blast_tour:
        attente = _blast_dernier + BLAST_PAUSE - time.monotonic()
        if attente > 0:
            await asyncio.sleep(attente)
        _blast_dernier = time.monotonic()


def _fin_blast(utilisateur):
    """Libère l'utilisateur quand le thread BLAST se termine vraiment (même après un timeout)."""
    def rappel(tache):
        _blast_en_cours.discard(utilisateur)
        if not tache.cancelled() and tache.exception() \
                and not isinstance(tache.exception(), Annulation):
            log.info("BLAST de %s terminé en erreur : %r", utilisateur, tache.exception())
    return rappel


@bot.tree.command(name="blast", description="BLAST au NCBI (environ une minute d'attente)")
@app_commands.describe(sequence="séquence collée (brute ou FASTA)", fichier="ou un FASTA joint",
                       programme="programme BLAST", base="banque interrogée (défaut selon le programme)",
                       hits="nombre de hits affichés")
@app_commands.choices(
    programme=[app_commands.Choice(name=p, value=p) for p in fmt.PROGRAMMES_BLAST],
    base=[app_commands.Choice(name=b, value=b) for b in fmt.BASES_BLAST])
async def cmd_blast(interaction: discord.Interaction, programme: str,
                    sequence: str | None = None, fichier: discord.Attachment | None = None,
                    base: str | None = None, hits: app_commands.Range[int, 1, 10] = 5):
    utilisateur = interaction.user.id
    if utilisateur in _blast_en_cours:
        await interaction.response.send_message(
            "Tu as déjà un BLAST en cours : attends sa fin avant d'en lancer un autre.",
            ephemeral=True)
        return
    _blast_en_cours.add(utilisateur)
    tache = None
    arret = threading.Event()            # levé au timeout : le thread cesse d'interroger le NCBI
    try:
        await interaction.response.defer(thinking=True)
        try:
            texte = await _texte_joint(fichier) if fichier else (sequence or "")
            seq = fmt.sequence_blast(texte)
            await _attendre_tour_blast()
            tache = asyncio.ensure_future(
                asyncio.to_thread(lancer_blast, seq, programme, base, maximum=hits,
                                  annule=arret.is_set))
            tache.add_done_callback(_fin_blast(utilisateur))
            resultats = await asyncio.wait_for(asyncio.shield(tache), BLAST_DELAI)
        except ValueError as e:          # entrée invalide, ou erreur renvoyée par le NCBI
            await interaction.followup.send(f"Erreur : {e}", ephemeral=True)
            return
        except asyncio.TimeoutError:
            arret.set()
            await interaction.followup.send(
                f"Le NCBI n'a pas répondu en {BLAST_DELAI // 60} minutes (serveurs surchargés ?). "
                "La requête est abandonnée ; réessaie plus tard "
                "(de préférence avec swissprot ou refseq_rna).",
                ephemeral=True)
            return
        except (urllib.error.URLError, OSError) as e:
            log.warning("NCBI injoignable : %r", e)
            await interaction.followup.send(
                "Impossible de joindre le NCBI (réseau ou serveur indisponible). Réessaie plus tard.",
                ephemeral=True)
            return
        except RuntimeError as e:        # réponse NCBI qui n'est pas un XML BLAST
            log.warning("réponse BLAST illisible : %s", e)
            await interaction.followup.send(
                "Le NCBI a renvoyé une réponse illisible. Réessaie plus tard.", ephemeral=True)
            return
        except Exception:
            log.exception("échec de /blast")
            await interaction.followup.send("Erreur interne pendant le BLAST.", ephemeral=True)
            return
        await _envoyer_texte(interaction.followup.send,
                             fmt.texte_blast(resultats, programme, base or fmt.PROGRAMMES_BLAST[programme][0]))
    finally:
        if tache is None:                # le thread n'a pas démarré : libérer tout de suite
            _blast_en_cours.discard(utilisateur)


def main():
    token = os.environ.get("DISCORD_BOT_TOKEN")
    if not token:
        sys.exit("DISCORD_BOT_TOKEN n'est pas défini (export DISCORD_BOT_TOKEN=...).")
    logging.basicConfig(level=logging.INFO)
    log.info("bot %s %s", NOM, VERSION)
    bot.run(token, log_handler=None)


if __name__ == "__main__":
    main()
