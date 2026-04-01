import asyncio
import random
import re
import time
from pathlib import Path

import aiosqlite
import discord
from discord.ext import commands, tasks


# =========================================================
# Kaal™ Pro Giveaway System
# discord.py 2.x
# Self-contained giveaway cog
# =========================================================

YELLOW = 0xFEE75C
GREEN = 0x57F287
RED = 0xED4245
BLURPLE = 0x5865F2
DARK = 0x111318

DB_DIR = Path("db")
DB_DIR.mkdir(exist_ok=True)
DB_PATH = DB_DIR / "giveaways.db"


def parse_duration(text: str) -> int:
    """
    Convert strings like:
    30s, 10m, 2h, 3d, 1w, 1h30m, 2d6h
    into total seconds.
    """
    text = text.lower().replace(" ", "")
    matches = re.findall(r"(\\d+)([smhdw])", text)
    if not matches:
        raise ValueError("Invalid duration format.")

    unit_map = {
        "s": 1,
        "m": 60,
        "h": 3600,
        "d": 86400,
        "w": 604800,
    }

    total = 0
    consumed = "".join(f"{n}{u}" for n, u in matches)
    if consumed != text:
        raise ValueError("Invalid duration format.")

    for amount, unit in matches:
        total += int(amount) * unit_map[unit]

    if total <= 0:
        raise ValueError("Duration must be greater than 0.")
    return total


class GiveawayJoinView(discord.ui.View):
    def __init__(self, cog: "Giveaways", giveaway_message_id: int):
        super().__init__(timeout=None)
        self.cog = cog
        self.giveaway_message_id = giveaway_message_id

        self.add_item(
            discord.ui.Button(
                label="Enter Giveaway",
                emoji="🎉",
                style=discord.ButtonStyle.primary,
                custom_id=f"giveaway_join:{giveaway_message_id}",
            )
        )

    @discord.ui.button(label="Participants", emoji="👥", style=discord.ButtonStyle.secondary, custom_id="placeholder", disabled=True)
    async def _placeholder(self, interaction: discord.Interaction, button: discord.ui.Button):
        # This button is replaced below and never used directly.
        pass

    def refresh_count(self, count: int):
        # Replace second button text with live count
        self.clear_items()
        self.add_item(
            GiveawayJoinButton(self.cog, self.giveaway_message_id)
        )
        self.add_item(
            discord.ui.Button(
                label=str(count),
                emoji="👥",
                style=discord.ButtonStyle.secondary,
                custom_id=f"giveaway_count:{self.giveaway_message_id}",
                disabled=True,
            )
        )


class GiveawayJoinButton(discord.ui.Button):
    def __init__(self, cog: "Giveaways", giveaway_message_id: int):
        super().__init__(
            label="Enter Giveaway",
            emoji="🎉",
            style=discord.ButtonStyle.primary,
            custom_id=f"giveaway_join:{giveaway_message_id}",
        )
        self.cog = cog
        self.giveaway_message_id = giveaway_message_id

    async def callback(self, interaction: discord.Interaction):
        await self.cog.handle_join(interaction, self.giveaway_message_id)


class GiveawayEndedView(discord.ui.View):
    def __init__(self, entries_count: int):
        super().__init__(timeout=None)
        self.add_item(
            discord.ui.Button(
                label=str(entries_count),
                emoji="🎉",
                style=discord.ButtonStyle.primary,
                custom_id=f"giveaway_ended_entries:{entries_count}",
                disabled=True,
            )
        )
        self.add_item(
            discord.ui.Button(
                emoji="😊",
                style=discord.ButtonStyle.secondary,
                custom_id=f"giveaway_ended_smile:{entries_count}",
                disabled=True,
            )
        )


class Giveaways(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._db_ready = False
        self.giveaway_loop.start()

    async def cog_load(self):
        await self.setup_database()
        await self.register_persistent_views()

    def cog_unload(self):
        self.giveaway_loop.cancel()

    async def setup_database(self):
        if self._db_ready:
            return

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS giveaways (
                    message_id   INTEGER PRIMARY KEY,
                    guild_id     INTEGER NOT NULL,
                    channel_id   INTEGER NOT NULL,
                    host_id      INTEGER NOT NULL,
                    prize        TEXT NOT NULL,
                    winners      INTEGER NOT NULL,
                    ends_at      INTEGER NOT NULL,
                    ended        INTEGER NOT NULL DEFAULT 0,
                    created_at   INTEGER NOT NULL
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS giveaway_entries (
                    message_id   INTEGER NOT NULL,
                    user_id      INTEGER NOT NULL,
                    entered_at   INTEGER NOT NULL,
                    PRIMARY KEY (message_id, user_id)
                )
            """)
            await db.commit()

        self._db_ready = True

    async def register_persistent_views(self):
        await self.setup_database()

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT message_id FROM giveaways WHERE ended=0"
            ) as cur:
                rows = await cur.fetchall()

        for (message_id,) in rows:
            count = await self.get_entry_count(message_id)
            view = GiveawayJoinView(self, message_id)
            view.refresh_count(count)
            self.bot.add_view(view)

    # -----------------------------------------------------
    # Utility
    # -----------------------------------------------------

    async def get_entry_count(self, message_id: int) -> int:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT COUNT(*) FROM giveaway_entries WHERE message_id=?",
                (message_id,),
            ) as cur:
                row = await cur.fetchone()
                return int(row[0]) if row else 0

    async def get_entries(self, message_id: int) -> list[int]:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT user_id FROM giveaway_entries WHERE message_id=?",
                (message_id,),
            ) as cur:
                rows = await cur.fetchall()
                return [r[0] for r in rows]

    async def get_giveaway(self, message_id: int):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                """
                SELECT message_id, guild_id, channel_id, host_id, prize, winners, ends_at, ended, created_at
                FROM giveaways
                WHERE message_id=?
                """,
                (message_id,),
            ) as cur:
                return await cur.fetchone()

    async def add_entry(self, message_id: int, user_id: int) -> bool:
        async with aiosqlite.connect(DB_PATH) as db:
            try:
                await db.execute(
                    """
                    INSERT INTO giveaway_entries (message_id, user_id, entered_at)
                    VALUES (?, ?, ?)
                    """,
                    (message_id, user_id, int(time.time())),
                )
                await db.commit()
                return True
            except aiosqlite.IntegrityError:
                return False

    async def remove_entry(self, message_id: int, user_id: int) -> bool:
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "DELETE FROM giveaway_entries WHERE message_id=? AND user_id=?",
                (message_id, user_id),
            )
            await db.commit()
            return cur.rowcount > 0

    async def create_giveaway_row(
        self,
        message_id: int,
        guild_id: int,
        channel_id: int,
        host_id: int,
        prize: str,
        winners: int,
        ends_at: int,
    ):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                """
                INSERT INTO giveaways (message_id, guild_id, channel_id, host_id, prize, winners, ends_at, ended, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (message_id, guild_id, channel_id, host_id, prize, winners, ends_at, int(time.time())),
            )
            await db.commit()

    async def mark_ended(self, message_id: int):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE giveaways SET ended=1 WHERE message_id=?",
                (message_id,),
            )
            await db.commit()

    def build_live_embed(
        self,
        prize: str,
        host: discord.abc.User,
        winners_count: int,
        ends_at: int,
        entries_count: int,
        guild_icon_url: str | None = None,
    ) -> discord.Embed:
        embed = discord.Embed(
            description=(
                f"## 🎁 **{prize}** 🎁\n\n"
                f"◉ **Ends** <t:{ends_at}:R>\n"
                f"◉ **Hosted by** {host.mention}\n"
                f"◉ **Winners** {winners_count}\n"
                f"◉ **Entries** {entries_count}\n\n"
                f"**Ends |** <t:{ends_at}:F>"
            ),
            color=YELLOW,
        )
        embed.set_author(
            name="🎉 Giveaway Started 🎉",
            icon_url=guild_icon_url or host.display_avatar.url,
        )
        embed.set_footer(text="Kaal™ Giveaways")
        return embed

    def build_ended_embed(
        self,
        prize: str,
        host: discord.abc.User,
        winners: list[discord.abc.User],
        ended_at: int,
        guild_icon_url: str | None = None,
    ) -> discord.Embed:
        winner_mentions = ", ".join(user.mention for user in winners) if winners else "No valid winner"

        embed = discord.Embed(
            description=(
                f"## 🎁 **{prize}** 🎁\n\n"
                f"◉ **Ended at** <t:{ended_at}:R>\n"
                f"◉ **Hosted by** {host.mention}\n\n"
                f"◉ **Winners:** {winner_mentions}\n\n"
                f"**Ended |** <t:{ended_at}:F>"
            ),
            color=YELLOW,
        )
        embed.set_author(
            name="🎉 Giveaway Ended 🎉",
            icon_url=guild_icon_url or host.display_avatar.url,
        )
        embed.set_footer(text="Kaal™ Giveaways")
        return embed

    async def update_live_message(self, message: discord.Message):
        data = await self.get_giveaway(message.id)
        if not data:
            return

        _, _, _, host_id, prize, winners_count, ends_at, ended, _ = data
        if ended:
            return

        host = message.guild.get_member(host_id) or self.bot.get_user(host_id)
        if host is None:
            return

        entries_count = await self.get_entry_count(message.id)
        view = GiveawayJoinView(self, message.id)
        view.refresh_count(entries_count)

        embed = self.build_live_embed(
            prize=prize,
            host=host,
            winners_count=winners_count,
            ends_at=ends_at,
            entries_count=entries_count,
            guild_icon_url=message.guild.icon.url if message.guild and message.guild.icon else host.display_avatar.url,
        )
        try:
            await message.edit(embed=embed, view=view)
        except discord.HTTPException:
            pass

    async def fetch_message_safely(self, guild_id: int, channel_id: int, message_id: int):
        guild = self.bot.get_guild(guild_id)
        if guild is None:
            return None

        channel = guild.get_channel(channel_id)
        if channel is None or not isinstance(channel, (discord.TextChannel, discord.Thread, discord.ForumChannel)):
            # ForumChannel can't fetch message directly; handle text/thread only
            if hasattr(guild, "fetch_channel"):
                try:
                    channel = await guild.fetch_channel(channel_id)
                except discord.HTTPException:
                    return None

        if not isinstance(channel, (discord.TextChannel, discord.Thread)):
            return None

        try:
            return await channel.fetch_message(message_id)
        except discord.HTTPException:
            return None

    # -----------------------------------------------------
    # Join handler
    # -----------------------------------------------------

    async def handle_join(self, interaction: discord.Interaction, giveaway_message_id: int):
        await self.setup_database()

        if interaction.user.bot:
            return await interaction.response.send_message(
                "Bots cannot join giveaways.",
                ephemeral=True,
            )

        data = await self.get_giveaway(giveaway_message_id)
        if not data:
            return await interaction.response.send_message(
                "This giveaway no longer exists.",
                ephemeral=True,
            )

        _, guild_id, channel_id, _, _, _, ends_at, ended, _ = data

        if ended or ends_at <= int(time.time()):
            return await interaction.response.send_message(
                "This giveaway has already ended.",
                ephemeral=True,
            )

        added = await self.add_entry(giveaway_message_id, interaction.user.id)

        message = interaction.message
        if message is None:
            message = await self.fetch_message_safely(guild_id, channel_id, giveaway_message_id)

        if message is not None:
            await self.update_live_message(message)

        if added:
            await interaction.response.send_message(
                "You joined the giveaway. 🎉",
                ephemeral=True,
            )
        else:
            removed = await self.remove_entry(giveaway_message_id, interaction.user.id)
            if message is not None:
                await self.update_live_message(message)
            if removed:
                await interaction.response.send_message(
                    "You left the giveaway.",
                    ephemeral=True,
                )
            else:
                await interaction.response.send_message(
                    "Could not update your entry.",
                    ephemeral=True,
                )

    # -----------------------------------------------------
    # End / reroll logic
    # -----------------------------------------------------

    async def end_giveaway(self, message_id: int):
        data = await self.get_giveaway(message_id)
        if not data:
            return

        message_id, guild_id, channel_id, host_id, prize, winners_count, ends_at, ended, _ = data
        if ended:
            return

        message = await self.fetch_message_safely(guild_id, channel_id, message_id)
        guild = self.bot.get_guild(guild_id)
        if guild is None:
            await self.mark_ended(message_id)
            return

        host = guild.get_member(host_id) or self.bot.get_user(host_id)
        if host is None:
            await self.mark_ended(message_id)
            return

        entry_ids = await self.get_entries(message_id)
        valid_members = []
        for user_id in entry_ids:
            member = guild.get_member(user_id)
            if member and not member.bot:
                valid_members.append(member)

        random.shuffle(valid_members)
        picked = valid_members[:max(1, winners_count)] if valid_members else []

        if message is not None:
            embed = self.build_ended_embed(
                prize=prize,
                host=host,
                winners=picked,
                ended_at=ends_at,
                guild_icon_url=message.guild.icon.url if message.guild and message.guild.icon else host.display_avatar.url,
            )
            view = GiveawayEndedView(entries_count=len(valid_members))

            try:
                await message.edit(embed=embed, view=view)
            except discord.HTTPException:
                pass

            try:
                if picked:
                    winner_mentions = ", ".join(w.mention for w in picked)
                    await message.reply(
                        f"🎉 Congratulations {winner_mentions}! You won **{prize}**."
                    )
                else:
                    await message.reply(
                        f"No valid winner for **{prize}**."
                    )
            except discord.HTTPException:
                pass

        await self.mark_ended(message_id)

    async def reroll_giveaway(self, ctx: commands.Context, message_id: int):
        data = await self.get_giveaway(message_id)
        if not data:
            return await ctx.send("Giveaway not found.")

        _, guild_id, _, _, prize, winners_count, _, ended, _ = data
        if not ended:
            return await ctx.send("That giveaway has not ended yet.")

        if ctx.guild is None or ctx.guild.id != guild_id:
            return await ctx.send("That giveaway belongs to another server.")

        entry_ids = await self.get_entries(message_id)
        valid_members = []
        for user_id in entry_ids:
            member = ctx.guild.get_member(user_id)
            if member and not member.bot:
                valid_members.append(member)

        if not valid_members:
            return await ctx.send("No valid participants to reroll.")

        random.shuffle(valid_members)
        picked = valid_members[:max(1, winners_count)]
        winner_mentions = ", ".join(w.mention for w in picked)

        await ctx.send(
            f"🔄 Rerolled giveaway `{message_id}`\n"
            f"🎉 New winner(s): {winner_mentions}\n"
            f"🏆 Prize: **{prize}**"
        )

    # -----------------------------------------------------
    # Background loop
    # -----------------------------------------------------

    @tasks.loop(seconds=15)
    async def giveaway_loop(self):
        await self.bot.wait_until_ready()
        await self.setup_database()

        now = int(time.time())
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT message_id FROM giveaways WHERE ended=0 AND ends_at<=?",
                (now,),
            ) as cur:
                rows = await cur.fetchall()

        for (message_id,) in rows:
            try:
                await self.end_giveaway(message_id)
            except Exception:
                pass

    @giveaway_loop.before_loop
    async def before_giveaway_loop(self):
        await self.bot.wait_until_ready()

    # -----------------------------------------------------
    # Commands
    # -----------------------------------------------------

    @commands.hybrid_group(name="giveaway", aliases=["g"], invoke_without_command=True)
    @commands.guild_only()
    async def giveaway(self, ctx: commands.Context):
        await ctx.send(
            "**Giveaway Commands**\n"
            "`/giveaway start <duration> <winners> <prize>`\n"
            "`/giveaway end <message_id>`\n"
            "`/giveaway reroll <message_id>`\n"
            "`/giveaway entries <message_id>`"
        )

    @giveaway.command(name="start")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def giveaway_start(self, ctx: commands.Context, duration: str, winners: int, *, prize: str):
        """
        Example:
        /giveaway start 1h 1 Nitro Basic
        /giveaway start 2d6h 3 100 Robux
        """
        if winners < 1:
            return await ctx.send("Winners must be at least 1.")

        try:
            seconds = parse_duration(duration)
        except ValueError:
            return await ctx.send("Invalid duration. Use formats like `30m`, `2h`, `1d`, `1h30m`.")

        ends_at = int(time.time()) + seconds

        temp_embed = discord.Embed(
            description="Creating giveaway...",
            color=BLURPLE
        )
        msg = await ctx.send(embed=temp_embed)

        await self.create_giveaway_row(
            message_id=msg.id,
            guild_id=ctx.guild.id,
            channel_id=ctx.channel.id,
            host_id=ctx.author.id,
            prize=prize,
            winners=winners,
            ends_at=ends_at,
        )

        view = GiveawayJoinView(self, msg.id)
        view.refresh_count(0)

        embed = self.build_live_embed(
            prize=prize,
            host=ctx.author,
            winners_count=winners,
            ends_at=ends_at,
            entries_count=0,
            guild_icon_url=ctx.guild.icon.url if ctx.guild and ctx.guild.icon else ctx.author.display_avatar.url,
        )

        await msg.edit(embed=embed, view=view)
        self.bot.add_view(view)

    @giveaway.command(name="end")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def giveaway_end(self, ctx: commands.Context, message_id: int):
        data = await self.get_giveaway(message_id)
        if not data:
            return await ctx.send("Giveaway not found.")

        _, guild_id, _, _, _, _, _, ended, _ = data
        if ctx.guild.id != guild_id:
            return await ctx.send("That giveaway belongs to another server.")

        if ended:
            return await ctx.send("That giveaway already ended.")

        await self.end_giveaway(message_id)
        await ctx.send(f"Ended giveaway `{message_id}`.")

    @giveaway.command(name="reroll")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def giveaway_reroll(self, ctx: commands.Context, message_id: int):
        await self.reroll_giveaway(ctx, message_id)

    @giveaway.command(name="entries")
    @commands.guild_only()
    async def giveaway_entries(self, ctx: commands.Context, message_id: int):
        data = await self.get_giveaway(message_id)
        if not data:
            return await ctx.send("Giveaway not found.")

        _, guild_id, _, _, prize, _, _, _, _ = data
        if ctx.guild.id != guild_id:
            return await ctx.send("That giveaway belongs to another server.")

        entry_ids = await self.get_entries(message_id)
        members = []
        for user_id in entry_ids[:50]:
            member = ctx.guild.get_member(user_id)
            if member:
                members.append(member.mention)

        embed = discord.Embed(
            title="🎉 Giveaway Entries",
            description=(
                f"**Prize:** {prize}\n"
                f"**Message ID:** `{message_id}`\n"
                f"**Total Entries:** {len(entry_ids)}\n\n"
                + ("\n".join(members) if members else "No entries yet.")
            ),
            color=YELLOW,
        )
        if len(entry_ids) > 50:
            embed.set_footer(text="Showing first 50 entries")
        await ctx.send(embed=embed)

    @commands.command(name="testended")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def testended(self, ctx: commands.Context):
        embed = self.build_ended_embed(
            prize="testing",
            host=ctx.author,
            winners=[ctx.author],
            ended_at=int(time.time()),
            guild_icon_url=ctx.guild.icon.url if ctx.guild and ctx.guild.icon else ctx.author.display_avatar.url,
        )
        view = GiveawayEndedView(entries_count=3)
        await ctx.send(embed=embed, view=view)


async def setup(bot: commands.Bot):
    await bot.add_cog(Giveaways(bot))
