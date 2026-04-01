import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite, re
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import success, error, info, warn, make_embed, action_embed, DB_PATH, FOOTER_TEXT, ACCENT


async def ensure_ar_table():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS autorespond (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id   INTEGER,
                trigger    TEXT,
                response   TEXT,
                match_type TEXT DEFAULT 'contains',
                enabled    INTEGER DEFAULT 1
            )
        """)
        await db.commit()



def _ze(title, lines, color=0x2B2D31, thumb=None):
    from main import _FOOT_ICON, BOT_NAME, FOOTER_TEXT
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=FOOTER_TEXT, icon_url=_FOOT_ICON)
    return e

class AutoResponder(commands.Cog):
    """🗨️ Auto-Responder"""

    def __init__(self, bot):
        self.bot = bot
        # Cache: guild_id -> list of (trigger, response, match_type)
        self._cache: dict = {}

    async def _load_cache(self, guild_id: int):
        await ensure_ar_table()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT trigger, response, match_type FROM autorespond "
                "WHERE guild_id=? AND enabled=1", (guild_id,)) as cur:
                rows = await cur.fetchall()
        self._cache[guild_id] = rows

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        if message.content.startswith(self.bot.command_prefix):
            return

        gid = message.guild.id
        if gid not in self._cache:
            await self._load_cache(gid)

        content = message.content.lower()
        for trigger, response, match_type in self._cache.get(gid, []):
            t = trigger.lower()
            matched = False
            if match_type == "exact"    and content == t:
                matched = True
            elif match_type == "starts" and content.startswith(t):
                matched = True
            elif match_type == "ends"   and content.endswith(t):
                matched = True
            elif match_type == "regex":
                try:
                    matched = bool(re.search(t, content))
                except:
                    pass
            else:  # contains (default)
                matched = t in content

            if matched:
                # Replace variables
                resp = (response
                    .replace("{user}", message.author.mention)
                    .replace("{username}", message.author.display_name)
                    .replace("{server}", message.guild.name)
                    .replace("{channel}", message.channel.mention))
                await message.channel.send(resp)
                break

    # ── ARCREATE ──────────────────────────────────────────────────────────────
    @commands.command(name="arcreate", aliases=["addresponse", "ar"],
                      help="Create an auto-response: .arcreate <match_type> | trigger | response\n"
                           "Match types: contains, exact, starts, ends, regex")
    @commands.has_permissions(manage_messages=True)
    async def arcreate(self, ctx, *, args: str):
        await ensure_ar_table()
        parts = [p.strip() for p in args.split("|")]

        if len(parts) == 2:
            match_type, trigger, response = "contains", parts[0], parts[1]
        elif len(parts) == 3:
            match_type, trigger, response = parts[0], parts[1], parts[2]
        else:
            return await ctx.send(embed=error("Invalid Format",
                "Usage:\n"
                "`.arcreate trigger | response`\n"
                "`.arcreate exact | trigger | response`\n"
                "**Match types:** `contains` `exact` `starts` `ends` `regex`"))

        valid_types = ("contains", "exact", "starts", "ends", "regex")
        if match_type not in valid_types:
            return await ctx.send(embed=_ze("❌  Invalid Match Type", [f"**`»`** Choose from: {', '.join(f'`{t}`' for t in valid_types)}"], color=0xED4245))

        if len(trigger) > 200:
            return await ctx.send(embed=_ze("❌  Too Long", [f"**`»`** Trigger must be under 200 characters."], color=0xED4245))

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO autorespond(guild_id, trigger, response, match_type) VALUES(?,?,?,?)",
                    (ctx.guild.id, trigger, response, match_type))
            await db.commit()

        # Invalidate cache
        self._cache.pop(ctx.guild.id, None)

        e = success("Auto-Response Created",
            f"**Trigger:** `{trigger}`\n"
            f"**Response:** {response[:200]}\n"
            f"**Match:** `{match_type}`")
        await ctx.send(embed=e)

    @app_commands.command(name="arcreate",
                          description="Create an auto-response (match: contains/exact/starts/ends)")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def slash_arcreate(self, i: discord.Interaction,
                             trigger: str, response: str,
                             match_type: str = "contains"):
        await ensure_ar_table()
        valid_types = ("contains", "exact", "starts", "ends", "regex")
        if match_type not in valid_types:
            return await i.response.send_message(
                embed=_ze("❌  Invalid Match Type", [f"**`»`** Choose: {', '.join(valid_types)}"], color=0xED4245), ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO autorespond(guild_id, trigger, response, match_type) VALUES(?,?,?,?)",
                    (i.guild.id, trigger, response, match_type))
            await db.commit()
        self._cache.pop(i.guild.id, None)
        await i.response.send_message(embed=_ze("✅  Created", [f"**`»`** Trigger: `{trigger}` → {response[:100]}"], color=0x57F287))

    # ── ARLIST ────────────────────────────────────────────────────────────────
    @commands.command(name="arlist", aliases=["listresponses"],
                      help="List all auto-responses")
    async def arlist(self, ctx):
        await ensure_ar_table()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT id, trigger, response, match_type, enabled "
                "FROM autorespond WHERE guild_id=? ORDER BY id",
                    (ctx.guild.id,)) as cur:
                rows = await cur.fetchall()
        if not rows:
            return await ctx.send(embed=_ze("ℹ️  No Auto-Responses", [f"**`»`** Create one with `.arcreate trigger | response`"], color=0x5865F2))
        lines = []
        for rid, trig, resp, mtype, enabled in rows:
            status = "🟢" if enabled else "🔴"
            lines.append(f"{status} `#{rid}` [`{mtype}`] **{trig[:30]}** → {resp[:40]}…")
        e = make_embed(f"🗨️  Auto-Responses ({len(rows)})", "\n".join(lines))
        e.set_footer(text=f"Use .ardelete <id> to remove | {FOOTER_TEXT}")
        await ctx.send(embed=e)

    # ── ARDELETE ──────────────────────────────────────────────────────────────
    @commands.command(name="ardelete", aliases=["delresponse", "arremove"],
                      help="Delete an auto-response by ID")
    @commands.has_permissions(manage_messages=True)
    async def ardelete(self, ctx, response_id: int):
        await ensure_ar_table()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT id FROM autorespond WHERE id=? AND guild_id=?",
                    (response_id, ctx.guild.id)) as cur:
                row = await cur.fetchone()
        if not row:
            return await ctx.send(embed=_ze("❌  Not Found", [f"**`»`** Auto-response `#{response_id}` not found."], color=0xED4245))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("DELETE FROM autorespond WHERE id=?", (response_id,))
            await db.commit()
        self._cache.pop(ctx.guild.id, None)
        await ctx.send(embed=_ze("✅  Deleted", [f"**`»`** Auto-response `#{response_id}` deleted."], color=0x57F287))

    # ── ARTOGGLE ──────────────────────────────────────────────────────────────
    @commands.command(name="artoggle",
                      help="Enable/disable a specific auto-response by ID")
    @commands.has_permissions(manage_messages=True)
    async def artoggle(self, ctx, response_id: int):
        await ensure_ar_table()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT enabled FROM autorespond WHERE id=? AND guild_id=?",
                    (response_id, ctx.guild.id)) as cur:
                row = await cur.fetchone()
        if not row:
            return await ctx.send(embed=_ze("❌  Not Found", [f"**`»`** Auto-response `#{response_id}` not found."], color=0xED4245))
        new_val = 0 if row[0] else 1
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE autorespond SET enabled=? WHERE id=?",
                             (new_val, response_id))
            await db.commit()
        self._cache.pop(ctx.guild.id, None)
        state = "🟢 Enabled" if new_val else "🔴 Disabled"
        await ctx.send(embed=_ze("✅  Toggled", [f"**`»`** Auto-response `#{response_id}` is now **{state}**."], color=0x57F287))

    # ── ARTEST ────────────────────────────────────────────────────────────────
    @commands.command(name="artest",
                      help="Test what auto-response triggers for a message")
    async def artest(self, ctx, *, test_msg: str):
        await ensure_ar_table()
        gid = ctx.guild.id
        if gid not in self._cache:
            await self._load_cache(gid)

        content = test_msg.lower()
        for trigger, response, match_type in self._cache.get(gid, []):
            t = trigger.lower()
            matched = False
            if match_type == "exact"    and content == t:         matched = True
            elif match_type == "starts" and content.startswith(t): matched = True
            elif match_type == "ends"   and content.endswith(t):   matched = True
            elif match_type == "regex":
                try: matched = bool(re.search(t, content))
                except: pass
            else: matched = t in content

            if matched:
                return await ctx.send(embed=make_embed("✅  Match Found!",
                    f"**Trigger:** `{trigger}` (`{match_type}`)\n"
                    f"**Response:** {response[:300]}"))

        await ctx.send(embed=_ze("ℹ️  No Match", [f"**`»`** No auto-response triggers for: `{test_msg}`"], color=0x5865F2))


async def setup(bot):
    await bot.add_cog(AutoResponder(bot))
