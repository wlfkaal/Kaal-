import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite, re
from datetime import datetime, timezone, timedelta
from collections import defaultdict
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import err, wrn, make_embed, action_embed, DB_PATH, FOOTER_TEXT

INVITE_RE  = re.compile(r"(discord\.gg|discord\.com/invite)/\S+", re.IGNORECASE)
LINK_RE    = re.compile(r"https?://\S+", re.IGNORECASE)
CAPS_RATIO = 0.75   # 75% uppercase = caps spam


async def ensure_automod_table():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS automod (
                guild_id       INTEGER PRIMARY KEY,
                enabled        INTEGER DEFAULT 1,
                anti_spam      INTEGER DEFAULT 1,
                anti_links     INTEGER DEFAULT 0,
                anti_invites   INTEGER DEFAULT 1,
                anti_caps      INTEGER DEFAULT 1,
                anti_mentions  INTEGER DEFAULT 1,
                spam_threshold INTEGER DEFAULT 5,
                mention_limit  INTEGER DEFAULT 5,
                log_channel    INTEGER DEFAULT NULL,
                whitelist_roles TEXT DEFAULT '[]'
            )
        """)
        await db.commit()


async def get_automod(guild_id):
    await ensure_automod_table()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT * FROM automod WHERE guild_id=?", (guild_id,)) as cur:
            return await cur.fetchone()



def _ze(title, lines, color=0x2B2D31, thumb=None):
    from main import _FOOT_ICON, BOT_NAME, FOOTER_TEXT
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=FOOTER_TEXT, icon_url=_FOOT_ICON)
    return e

class AutoMod(commands.Cog):
    """🤖 AutoMod / Anti-Spam"""

    def __init__(self, bot):
        self.bot = bot
        # {(guild_id, user_id): [timestamps]}
        self._msg_cache: dict = defaultdict(list)

    def _is_whitelisted(self, member: discord.Member, whitelist_roles: list) -> bool:
        if member.guild_permissions.manage_messages:
            return True
        return any(r.id in whitelist_roles for r in member.roles)

    async def _log(self, guild, log_ch_id, action, member, reason, msg_content=""):
        if not log_ch_id:
            return
        ch = guild.get_channel(log_ch_id)
        if not ch:
            return
        e = discord.Embed(title=f"🤖  AutoMod — {action}", color=0xE74C3C,
                          timestamp=datetime.now(timezone.utc))
        e.add_field(name="User", value=f"{member.mention} (`{member.id}`)", inline=True)
        e.add_field(name="Channel", value=member.guild.get_channel(
            member.guild.id) if hasattr(member, "guild") else "DM", inline=True)
        e.add_field(name="Reason", value=reason, inline=False)
        if msg_content:
            e.add_field(name="Message", value=f"```{msg_content[:300]}```", inline=False)
        e.set_footer(text=FOOTER_TEXT)
        try:
            await ch.send(embed=e)
        except:
            pass

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return

        cfg = await get_automod(message.guild.id)
        if not cfg or not cfg[1]:  # enabled check
            return

        import json
        wl_roles = json.loads(cfg[10]) if cfg[10] else []
        member = message.author

        if self._is_whitelisted(member, wl_roles):
            return

        content = message.content
        guild_id = message.guild.id
        user_id  = member.id
        log_ch   = cfg[9]

        # ── Anti-Spam (flood) ────────────────────────────────────────────────
        if cfg[2]:
            now = datetime.now(timezone.utc).timestamp()
            key = (guild_id, user_id)
            self._msg_cache[key] = [t for t in self._msg_cache[key] if now - t < 5]
            self._msg_cache[key].append(now)
            if len(self._msg_cache[key]) >= cfg[7]:  # spam_threshold
                self._msg_cache[key].clear()
                await message.channel.purge(limit=cfg[7],
                    check=lambda m: m.author == member)
                try:
                    await member.timeout(timedelta(minutes=2), reason="AutoMod: Message spam")
                except:
                    pass
                try:
                    await member.send(embed=_ze("⚠️  AutoMod", [f"**`»`** You were timed out in **{message.guild.name}** for spamming."], color=0xFEE75C))
                except:
                    pass
                await self._log(message.guild, log_ch, "Spam Detected", member,
                    f"Sent {cfg[7]}+ messages in 5s")
                return

        # ── Anti-Invites ─────────────────────────────────────────────────────
        if cfg[4] and INVITE_RE.search(content):
            await message.delete()
            m = await message.channel.send(
                embed=_ze("⚠️  ⛔ No Invites", [f"**`»`** {member.mention}, Discord invites are not allowed here!"], color=0xFEE75C))
            import asyncio; await asyncio.sleep(5); await m.delete()
            await self._log(message.guild, log_ch, "Invite Blocked", member,
                "Posted a Discord invite", content)
            return

        # ── Anti-Links ────────────────────────────────────────────────────────
        if cfg[3] and LINK_RE.search(content):
            await message.delete()
            m = await message.channel.send(
                embed=_ze("⚠️  ⛔ No Links", [f"**`»`** {member.mention}, links are not allowed in this channel!"], color=0xFEE75C))
            import asyncio; await asyncio.sleep(5); await m.delete()
            await self._log(message.guild, log_ch, "Link Blocked", member, "Posted a link", content)
            return

        # ── Anti-Caps ─────────────────────────────────────────────────────────
        if cfg[5] and len(content) > 10:
            upper = sum(1 for c in content if c.isupper())
            if upper / len(content) >= CAPS_RATIO:
                await message.delete()
                m = await message.channel.send(
                    embed=_ze("⚠️  ⛔ Caps Lock", [f"**`»`** {member.mention}, please don't use excessive caps!"], color=0xFEE75C))
                import asyncio; await asyncio.sleep(5); await m.delete()
                await self._log(message.guild, log_ch, "Caps Spam", member, "Excessive CAPS")
                return

        # ── Anti-Mass Mentions ────────────────────────────────────────────────
        if cfg[6]:
            mention_count = len(message.mentions) + len(message.role_mentions)
            if mention_count >= cfg[8]:  # mention_limit
                await message.delete()
                try:
                    await member.timeout(timedelta(minutes=5), reason="AutoMod: Mass mentions")
                except:
                    pass
                m = await message.channel.send(
                    embed=_ze("⚠️  ⛔ Mass Mentions", [f"**`»`** {member.mention}, mass mentioning is not allowed!"], color=0xFEE75C))
                import asyncio; await asyncio.sleep(5); await m.delete()
                await self._log(message.guild, log_ch, "Mass Mentions", member,
                    f"Mentioned {mention_count} users/roles", content)
                return

    # ── Commands ──────────────────────────────────────────────────────────────
    @commands.group(name="automod", aliases=["am"], invoke_without_command=True,
                    help="AutoMod control panel")
    @commands.has_permissions(manage_guild=True)
    async def automod_cmd(self, ctx):
        cfg = await get_automod(ctx.guild.id)
        log_ch = ctx.guild.get_channel(cfg[9]) if cfg and cfg[9] else None

        def status(val): return "🟢 ON" if val else "🔴 OFF"

        e = discord.Embed(title="🤖  AutoMod Settings", color=0x7B2FBE)
        e.add_field(name="System",        value=status(cfg[1] if cfg else 0), inline=True)
        e.add_field(name="Anti-Spam",     value=status(cfg[2] if cfg else 0), inline=True)
        e.add_field(name="Anti-Links",    value=status(cfg[3] if cfg else 0), inline=True)
        e.add_field(name="Anti-Invites",  value=status(cfg[4] if cfg else 0), inline=True)
        e.add_field(name="Anti-Caps",     value=status(cfg[5] if cfg else 0), inline=True)
        e.add_field(name="Anti-Mentions", value=status(cfg[6] if cfg else 0), inline=True)
        e.add_field(name="Spam Threshold",value=f"`{cfg[7] if cfg else 5}` msgs/5s", inline=True)
        e.add_field(name="Mention Limit", value=f"`{cfg[8] if cfg else 5}` mentions", inline=True)
        e.add_field(name="Log Channel",   value=log_ch.mention if log_ch else "Not Set", inline=True)
        e.set_footer(text=f"Use .automod <toggle> to change settings | {FOOTER_TEXT}")
        await ctx.send(embed=e)

    async def _toggle(self, ctx, col: str, label: str):
        cfg = await get_automod(ctx.guild.id)
        cols = ["enabled","anti_spam","anti_links","anti_invites",
                "anti_caps","anti_mentions","spam_threshold","mention_limit","log_channel","whitelist_roles"]
        idx = cols.index(col) + 1
        current = cfg[idx] if cfg else 0
        new_val = 0 if current else 1
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                f"INSERT INTO automod(guild_id, {col}) VALUES(?,?) "
                f"ON CONFLICT(guild_id) DO UPDATE SET {col}=?",
                    (ctx.guild.id, new_val, new_val))
            await db.commit()
        state = "🟢 Enabled" if new_val else "🔴 Disabled"
        await ctx.send(embed=success(f"{label} Toggled", f"{label} is now **{state}**."))

    @automod_cmd.command(name="toggle",  help="Enable/disable AutoMod entirely")
    @commands.has_permissions(manage_guild=True)
    async def am_toggle(self, ctx): await self._toggle(ctx, "enabled", "AutoMod")

    @automod_cmd.command(name="spam",    help="Toggle anti-spam")
    @commands.has_permissions(manage_guild=True)
    async def am_spam(self, ctx): await self._toggle(ctx, "anti_spam", "Anti-Spam")

    @automod_cmd.command(name="links",   help="Toggle anti-links")
    @commands.has_permissions(manage_guild=True)
    async def am_links(self, ctx): await self._toggle(ctx, "anti_links", "Anti-Links")

    @automod_cmd.command(name="invites", help="Toggle anti-invites")
    @commands.has_permissions(manage_guild=True)
    async def am_invites(self, ctx): await self._toggle(ctx, "anti_invites", "Anti-Invites")

    @automod_cmd.command(name="caps",    help="Toggle anti-caps")
    @commands.has_permissions(manage_guild=True)
    async def am_caps(self, ctx): await self._toggle(ctx, "anti_caps", "Anti-Caps")

    @automod_cmd.command(name="mentions", help="Toggle anti-mass-mentions")
    @commands.has_permissions(manage_guild=True)
    async def am_mentions(self, ctx): await self._toggle(ctx, "anti_mentions", "Anti-Mentions")

    @automod_cmd.command(name="spamcount", help="Set spam threshold (messages per 5s)")
    @commands.has_permissions(manage_guild=True)
    async def am_spamcount(self, ctx, count: int):
        if not 2 <= count <= 20:
            return await ctx.send(embed=_ze("❌  Invalid", [f"**`»`** Threshold must be 2–20."], color=0xED4245))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO automod(guild_id, spam_threshold) VALUES(?,?) "
                "ON CONFLICT(guild_id) DO UPDATE SET spam_threshold=?",
                    (ctx.guild.id, count, count))
            await db.commit()
        await ctx.send(embed=_ze("✅  Threshold Set", [f"**`»`** Spam threshold set to **{count}** messages/5s."], color=0x57F287))

    @automod_cmd.command(name="mentionlimit", help="Set max mentions per message")
    @commands.has_permissions(manage_guild=True)
    async def am_mentionlimit(self, ctx, limit: int):
        if not 2 <= limit <= 20:
            return await ctx.send(embed=_ze("❌  Invalid", [f"**`»`** Limit must be 2–20."], color=0xED4245))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO automod(guild_id, mention_limit) VALUES(?,?) "
                "ON CONFLICT(guild_id) DO UPDATE SET mention_limit=?",
                    (ctx.guild.id, limit, limit))
            await db.commit()
        await ctx.send(embed=_ze("✅  Mention Limit Set", [f"**`»`** Max mentions per message: **{limit}**."], color=0x57F287))

    @automod_cmd.command(name="logchannel", help="Set AutoMod log channel")
    @commands.has_permissions(manage_guild=True)
    async def am_log(self, ctx, channel: discord.TextChannel):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO automod(guild_id, log_channel) VALUES(?,?) "
                "ON CONFLICT(guild_id) DO UPDATE SET log_channel=?",
                    (ctx.guild.id, channel.id, channel.id))
            await db.commit()
        await ctx.send(embed=_ze("✅  Log Channel Set", [f"**`»`** AutoMod logs will go to {channel.mention}."], color=0x57F287))


async def setup(bot):
    await bot.add_cog(AutoMod(bot))
