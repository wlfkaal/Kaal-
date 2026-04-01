import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite, json, asyncio
from datetime import datetime, timezone, timedelta
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import success, error, info, warn, make_embed, action_embed, DB_PATH, FOOTER_TEXT, COLOR_PRIMARY, ACCENT


async def ensure_poll_table():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS polls (
                message_id  INTEGER PRIMARY KEY,
                channel_id  INTEGER,
                guild_id    INTEGER,
                question    TEXT,
                options     TEXT,
                votes       TEXT DEFAULT '{}',
                voters      TEXT DEFAULT '[]',
                ends_at     TEXT DEFAULT NULL,
                ended       INTEGER DEFAULT 0,
                multi       INTEGER DEFAULT 0
            )
        """)
        await db.commit()


OPTION_EMOJIS = ["1️⃣","2️⃣","3️⃣","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]


def build_poll_embed(question, options, votes: dict, ended=False, color=COLOR_PRIMARY):
    total = sum(votes.values())
    e = discord.Embed(
        title=f"{'📊' if not ended else '✅'}  {'Poll' if not ended else 'Poll Ended'}: {question}",
        color=color if not ended else 0x95A5A6)

    for i, opt in enumerate(options):
        count = votes.get(str(i), 0)
        pct   = (count / total * 100) if total else 0
        bar_len = 12
        filled = round(bar_len * pct / 100)
        bar = "█" * filled + "░" * (bar_len - filled)
        e.add_field(
            name=f"{OPTION_EMOJIS[i]}  {opt}",
            value=f"`[{bar}]` **{pct:.1f}%** ({count} vote{'s' if count!=1 else ''})",
            inline=False)

    e.set_footer(text=f"Total votes: {total} | {'Poll ended' if ended else 'Click to vote!'} | {FOOTER_TEXT}")
    return e



def _ze(title, lines, color=0x2B2D31, thumb=None):
    from main import _FOOT_ICON, BOT_NAME, FOOTER_TEXT
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=FOOTER_TEXT, icon_url=_FOOT_ICON)
    return e

class PollView(discord.ui.View):
    def __init__(self, message_id: int, options: list[str], multi: bool = False):
        super().__init__(timeout=None)
        self.message_id = message_id
        self.multi      = multi
        for i, opt in enumerate(options[:10]):
            btn = discord.ui.Button(
                label=opt[:40], emoji=OPTION_EMOJIS[i],
                style=discord.ButtonStyle.secondary,
                custom_id=f"poll:{message_id}:{i}")
            btn.callback = self._make_callback(i)
            self.add_item(btn)

    def _make_callback(self, idx: int):
        async def callback(interaction: discord.Interaction):
            await ensure_poll_table()
            async with aiosqlite.connect(DB_PATH) as db:
                async with db.execute(
                    "SELECT options, votes, voters, multi, ended FROM polls WHERE message_id=?",
                        (self.message_id,)) as cur:
                    row = await cur.fetchone()

            if not row:
                return await interaction.response.send_message("Poll not found.", ephemeral=True)
            if row[4]:
                return await interaction.response.send_message("This poll has ended.", ephemeral=True)

            options = json.loads(row[0])
            votes   = json.loads(row[1])
            voters  = json.loads(row[2])
            multi   = row[3]

            uid = str(interaction.user.id)
            key = str(idx)

            if not multi and uid in voters:
                return await interaction.response.send_message(
                    "❌ You've already voted! This poll only allows one vote.", ephemeral=True)

            if uid in voters and not multi:
                return await interaction.response.send_message("Already voted!", ephemeral=True)

            votes[key] = votes.get(key, 0) + 1
            if uid not in voters:
                voters.append(uid)

            async with aiosqlite.connect(DB_PATH) as db:
                await db.execute(
                    "UPDATE polls SET votes=?, voters=? WHERE message_id=?",
                        (json.dumps(votes), json.dumps(voters), self.message_id))
                await db.commit()

            # Update embed
            new_embed = build_poll_embed(
                await self._get_question(), options, votes)
            await interaction.message.edit(embed=new_embed)
            await interaction.response.send_message(
                f"✅ Voted for **{options[idx]}**!", ephemeral=True)

        async def _get_question(self_inner):
            async with aiosqlite.connect(DB_PATH) as db:
                async with db.execute(
                    "SELECT question FROM polls WHERE message_id=?",
                        (self.message_id,)) as cur:
                    r = await cur.fetchone()
            return r[0] if r else "Poll"

        callback._get_question = _get_question.__get__(callback)
        return callback


class Polls(commands.Cog):
    """📊 Poll System"""

    def __init__(self, bot):
        self.bot = bot
        bot.loop.create_task(self._restore_polls())
        bot.loop.create_task(self._auto_end_polls())

    async def _restore_polls(self):
        await self.bot.wait_until_ready()
        await ensure_poll_table()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT message_id, options, multi FROM polls WHERE ended=0") as cur:
                rows = await cur.fetchall()
        for mid, opts_json, multi in rows:
            opts = json.loads(opts_json)
            self.bot.add_view(PollView(mid, opts, bool(multi)), message_id=mid)

    async def _auto_end_polls(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            await asyncio.sleep(30)
            now = datetime.now(timezone.utc).isoformat()
            async with aiosqlite.connect(DB_PATH) as db:
                async with db.execute(
                    "SELECT message_id, channel_id, guild_id, question, options, votes "
                    "FROM polls WHERE ended=0 AND ends_at IS NOT NULL AND ends_at <= ?",
                        (now,)) as cur:
                    rows = await cur.fetchall()
            for mid, cid, gid, q, opts_json, votes_json in rows:
                await self._end_poll(mid, cid, gid, q,
                    json.loads(opts_json), json.loads(votes_json))

    async def _end_poll(self, mid, cid, gid, question, options, votes):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE polls SET ended=1 WHERE message_id=?", (mid,))
            await db.commit()
        guild = self.bot.get_guild(gid)
        if not guild:
            return
        ch = guild.get_channel(cid)
        if not ch:
            return
        try:
            msg = await ch.fetch_message(mid)
            await msg.edit(embed=build_poll_embed(question, options, votes, ended=True), view=None)
        except:
            pass

    # ── POLL ──────────────────────────────────────────────────────────────────
    @commands.command(name="poll",
                      help="Create a poll: .poll Question | Option1 | Option2 | ... [duration like 10m]")
    async def poll(self, ctx, *, args: str):
        await ensure_poll_table()
        parts = [p.strip() for p in args.split("|")]
        if len(parts) < 3:
            return await ctx.send(embed=error("Too Few Options",
                "Format: `.poll Question | Option1 | Option2 | ...`\n"
                "Add `| 10m` at the end for auto-end."))

        question = parts[0]
        options  = parts[1:]

        # Check last part for duration
        duration_secs = None
        import re
        dur_match = re.fullmatch(r"(\d+)([smhd])", options[-1].lower())
        if dur_match:
            units = {"s":1,"m":60,"h":3600,"d":86400}
            duration_secs = int(dur_match[1]) * units[dur_match[2]]
            options = options[:-1]

        if len(options) < 2:
            return await ctx.send(embed=_ze("❌  Too Few Options", [f"**`»`** Need at least 2 options."], color=0xED4245))
        if len(options) > 10:
            return await ctx.send(embed=_ze("❌  Too Many Options", [f"**`»`** Maximum 10 options."], color=0xED4245))

        votes   = {str(i): 0 for i in range(len(options))}
        ends_at = None
        if duration_secs:
            ends_at = (datetime.now(timezone.utc) +
                       timedelta(seconds=duration_secs)).isoformat()

        embed = build_poll_embed(question, options, votes)
        if ends_at:
            ts = int(datetime.fromisoformat(ends_at).timestamp())
            embed.add_field(name="⏰ Ends", value=f"<t:{ts}:R>", inline=False)

        msg  = await ctx.send(embed=embed)
        view = PollView(msg.id, options)
        await msg.edit(view=view)

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO polls VALUES(?,?,?,?,?,?,?,?,0,0)",
                    (msg.id, ctx.channel.id, ctx.guild.id, question,
                     json.dumps(options), json.dumps(votes), "[]", ends_at))
            await db.commit()

    @app_commands.command(name="poll",
                          description="Create a poll (separate options with |)")
    async def slash_poll(self, i: discord.Interaction,
                         question: str, options: str, duration: str = None):
        await ensure_poll_table()
        opts = [o.strip() for o in options.split("|") if o.strip()]
        if len(opts) < 2:
            return await i.response.send_message(
                embed=_ze("❌  Too Few Options", [f"**`»`** Separate options with `|`."], color=0xED4245), ephemeral=True)
        votes = {str(j): 0 for j in range(len(opts))}
        embed = build_poll_embed(question, opts, votes)
        await i.response.send_message(embed=embed)
        msg = await i.original_response()
        view = PollView(msg.id, opts)
        await msg.edit(view=view)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT INTO polls VALUES(?,?,?,?,?,?,?,?,0,0)",
                (msg.id, i.channel.id, i.guild.id, question,
                 json.dumps(opts), json.dumps(votes), "[]", None))
            await db.commit()

    # ── ENDPOLL ───────────────────────────────────────────────────────────────
    @commands.command(name="endpoll", help="End a poll by message ID")
    @commands.has_permissions(manage_messages=True)
    async def endpoll(self, ctx, message_id: int):
        await ensure_poll_table()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT channel_id, guild_id, question, options, votes FROM polls "
                "WHERE message_id=? AND ended=0", (message_id,)) as cur:
                row = await cur.fetchone()
        if not row:
            return await ctx.send(embed=_ze("❌  Not Found", [f"**`»`** Active poll not found."], color=0xED4245))
        await self._end_poll(message_id, *row[:2], row[2],
            json.loads(row[3]), json.loads(row[4]))
        await ctx.send(embed=_ze("✅  Poll Ended", [f"**`»`** The poll has been ended."], color=0x57F287))


async def setup(bot):
    await bot.add_cog(Polls(bot))
