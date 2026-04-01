import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite, asyncio, re
from datetime import datetime, timezone, timedelta
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import success, error, info, warn, make_embed, action_embed, DB_PATH, FOOTER_TEXT, ACCENT


def parse_duration(text: str) -> int | None:
    """Returns total seconds from strings like '10m', '2h30m', '1d', '90s'."""
    pattern = r"(\d+)(d|h|m|s)"
    units   = {"d": 86400, "h": 3600, "m": 60, "s": 1}
    matches = re.findall(pattern, text.lower())
    if not matches:
        return None
    total = sum(int(v) * units[u] for v, u in matches)
    return total if total > 0 else None


async def ensure_reminder_table():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER,
                channel_id INTEGER,
                guild_id   INTEGER,
                remind_at  TEXT,
                message    TEXT,
                dm         INTEGER DEFAULT 0
            )
        """)
        await db.commit()



def _ze(title, lines, color=0x2B2D31, thumb=None):
    from main import _FOOT_ICON, BOT_NAME, FOOTER_TEXT
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=FOOTER_TEXT, icon_url=_FOOT_ICON)
    return e

class Reminders(commands.Cog):
    """⏰ Reminders"""

    def __init__(self, bot):
        self.bot = bot
        bot.loop.create_task(self._reminder_loop())

    async def _reminder_loop(self):
        await self.bot.wait_until_ready()
        await ensure_reminder_table()
        while not self.bot.is_closed():
            await asyncio.sleep(15)
            now = datetime.now(timezone.utc).isoformat()
            async with aiosqlite.connect(DB_PATH) as db:
                async with db.execute(
                    "SELECT id, user_id, channel_id, guild_id, message, dm "
                    "FROM reminders WHERE remind_at <= ?", (now,)) as cur:
                    rows = await cur.fetchall()
                if rows:
                    await db.execute(
                        "DELETE FROM reminders WHERE remind_at <= ?", (now,))
                    await db.commit()

            for rid, uid, cid, gid, msg, dm in rows:
                user = self.bot.get_user(uid) or await self.bot.fetch_user(uid)
                if not user:
                    continue
                e = discord.Embed(
                    title="⏰  Reminder!",
                    description=f"**{user.mention}**, here's your reminder:\n\n> {msg}",
                    color=0xF39C12,
                    timestamp=datetime.now(timezone.utc))
                e.set_footer(text=FOOTER_TEXT)

                sent = False
                if dm:
                    try:
                        await user.send(embed=e)
                        sent = True
                    except:
                        pass

                if not sent:
                    ch = self.bot.get_channel(cid)
                    if ch:
                        try:
                            await ch.send(content=user.mention, embed=e)
                        except:
                            pass

    # ── REMIND ────────────────────────────────────────────────────────────────
    @commands.command(name="remind", aliases=["reminder", "remindme"],
                      help="Set a reminder: .remind 10m Take a break! or .remind 1h30m Call mom")
    async def remind(self, ctx, duration: str, *, message: str = "No message set."):
        await ensure_reminder_table()
        secs = parse_duration(duration)
        if not secs:
            return await ctx.send(embed=_ze("❌  Invalid Duration", [f"**`»`** Examples: `10m`, `2h`, `1d`, `30s`, `1h30m`"], color=0xED4245))
        if secs > 86400 * 30:
            return await ctx.send(embed=_ze("❌  Too Long", [f"**`»`** Max reminder time is 30 days."], color=0xED4245))

        remind_at = (datetime.now(timezone.utc) + timedelta(seconds=secs)).isoformat()
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO reminders(user_id, channel_id, guild_id, remind_at, message, dm) "
                "VALUES(?,?,?,?,?,0)",
                    (ctx.author.id, ctx.channel.id,
                     ctx.guild.id if ctx.guild else 0, remind_at, message))
            await db.commit()

        ts = int((datetime.now(timezone.utc) + timedelta(seconds=secs)).timestamp())
        await ctx.send(embed=_ze("✅  Reminder Set ⏰", [f"**`»`** I'll remind you in this channel <t:{ts}:R>!\n**Message:** {message}"], color=0x57F287))

    @app_commands.command(name="remind", description="Set a reminder (e.g. 10m, 2h, 1d)")
    async def slash_remind(self, i: discord.Interaction, duration: str, message: str = "Reminder!"):
        await ensure_reminder_table()
        secs = parse_duration(duration)
        if not secs:
            return await i.response.send_message(
                embed=_ze("❌  Invalid Duration", [f"**`»`** Try `10m`, `2h`, `1d30m`"], color=0xED4245), ephemeral=True)
        remind_at = (datetime.now(timezone.utc) + timedelta(seconds=secs)).isoformat()
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO reminders(user_id, channel_id, guild_id, remind_at, message, dm) "
                "VALUES(?,?,?,?,?,0)",
                    (i.user.id, i.channel.id,
                     i.guild.id if i.guild else 0, remind_at, message))
            await db.commit()
        ts = int((datetime.now(timezone.utc) + timedelta(seconds=secs)).timestamp())
        await i.response.send_message(embed=_ze("✅  Reminder Set ⏰", [f"**`»`** I'll remind you <t:{ts}:R>!\n**Message:** {message}"], color=0x57F287), ephemeral=True)

    # ── DMREMIND ──────────────────────────────────────────────────────────────
    @commands.command(name="dmremind",
                      help="Same as remind but sends via DM: .dmremind 2h Check emails")
    async def dmremind(self, ctx, duration: str, *, message: str = "No message set."):
        await ensure_reminder_table()
        secs = parse_duration(duration)
        if not secs:
            return await ctx.send(embed=_ze("❌  Invalid Duration", [f"**`»`** Try `10m`, `2h`, `1d`"], color=0xED4245))
        remind_at = (datetime.now(timezone.utc) + timedelta(seconds=secs)).isoformat()
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO reminders(user_id, channel_id, guild_id, remind_at, message, dm) "
                "VALUES(?,?,?,?,?,1)",
                    (ctx.author.id, ctx.channel.id,
                     ctx.guild.id if ctx.guild else 0, remind_at, message))
            await db.commit()
        ts = int((datetime.now(timezone.utc) + timedelta(seconds=secs)).timestamp())
        await ctx.send(embed=_ze("✅  DM Reminder Set 📩", [f"**`»`** I'll DM you <t:{ts}:R>!\n**Message:** {message}"], color=0x57F287))

    # ── MY REMINDERS ──────────────────────────────────────────────────────────
    @commands.command(name="myreminders", aliases=["reminders"],
                      help="View your active reminders")
    async def myreminders(self, ctx):
        await ensure_reminder_table()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT id, remind_at, message FROM reminders WHERE user_id=? ORDER BY remind_at ASC",
                    (ctx.author.id,)) as cur:
                rows = await cur.fetchall()
        if not rows:
            return await ctx.send(embed=_ze("ℹ️  No Reminders", [f"**`»`** You have no active reminders. Use `.remind` to set one!"], color=0x5865F2))
        lines = []
        for rid, remind_at, msg in rows[:10]:
            ts = int(datetime.fromisoformat(remind_at).timestamp())
            lines.append(f"`#{rid}` <t:{ts}:R> — {msg[:60]}")
        e = make_embed(f"⏰  Your Reminders ({len(rows)})", "\n".join(lines))
        await ctx.send(embed=e)

    # ── CANCEL REMINDER ───────────────────────────────────────────────────────
    @commands.command(name="cancelreminder", aliases=["delreminder"],
                      help="Cancel a reminder by its ID")
    async def cancelreminder(self, ctx, reminder_id: int):
        await ensure_reminder_table()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT id FROM reminders WHERE id=? AND user_id=?",
                    (reminder_id, ctx.author.id)) as cur:
                row = await cur.fetchone()
        if not row:
            return await ctx.send(embed=_ze("❌  Not Found", [f"**`»`** Reminder `#{reminder_id}` not found or doesn't belong to you."], color=0xED4245))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("DELETE FROM reminders WHERE id=?", (reminder_id,))
            await db.commit()
        await ctx.send(embed=_ze("✅  Reminder Cancelled", [f"**`»`** Reminder `#{reminder_id}` has been cancelled."], color=0x57F287))


async def setup(bot):
    await bot.add_cog(Reminders(bot))
