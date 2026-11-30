"""Bot Discord de bioapp (commandes slash). Les calculs viennent de core/ via bot/format.py.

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

import discord
from discord import app_commands

from bot import format as fmt

log = logging.getLogger("bioapp.bot")


class Bot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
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


def main():
    token = os.environ.get("DISCORD_BOT_TOKEN")
    if not token:
        sys.exit("DISCORD_BOT_TOKEN n'est pas défini (export DISCORD_BOT_TOKEN=...).")
    logging.basicConfig(level=logging.INFO)
    bot.run(token, log_handler=None)


if __name__ == "__main__":
    main()
