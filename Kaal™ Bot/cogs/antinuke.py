import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite
from datetime import datetime, timezone, timedelta
from collections import defaultdict
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import err, wrn, make_embed, action_embed, DB_PATH, FOOTER_TEXT

# ── Thresholds (actions per X seconds before triggering) ──────────────────────
THRESHOLDS = {
    "ban":            (3, 10),   # 3 bans in 10s
    "kick":           (3, 10),
    "channel_delete": (2, 8),
    "channel_create": (4, 10),
    "role_delete":    (2, 8),
    "role_create":    (4, 10),
    "webhook_create": (2, 10),
    "member_update":  (5, 10),   # mass role-strip
}


async def ensure_antinuke_table():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS antinuke (
                guild_id   INTEGER PRIMARY KEY,
                enabled    INTEGER DEFAULT 1,
                log_channel INTEGER DEFAULT NULL,
                whitelist  TEXT DEFAULT '[]'
            )
        """)
        await db.commit()


async def get_antinuke(guild_id):
    await ensure_antinuke_table()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT enabled, log_channel, whitelist FROM antinuke WHERE guild_id=?",
                (guild_id,)) as cur:
            return await cur.fetchone()



def _ze(title, lines, color=0x2B2D31, thumb=None):
    from main import _FOOT_ICON, BOT_NAME, FOOTER_TEXT
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=FOOTER_TEXT, icon_url=_FOOT_ICON)
    return e

class AntiNuke(commands.Cog):
    """🛡️ AntiNuke"""

    def __init__(self, bot):
        self.bot = bot
        # {(guild_id, user_id, action): [timestamps]}
        self._action_log: dict = defaultdict(list)

    # ── Internal: check and punish ────────────────────────────────────────────
    async def _check(self, guild: discord.Guild, user: discord.Member | discord.User, action: str):
        if not guild or not user:
            return
        cfg = await get_antinuke(guild.id)
        if not cfg or not cfg[0]:
            return

        import json
        whitelist = json.loads(cfg[1] if cfg[1] else "[]") if cfg else []
        # Skip bots, owner, and whitelisted
        if user.id == guild.owner_id:
            return
        if user.id in whitelist:
            return
        if isinstance(user, discord.Member) and user.guild_permissions.administrator:
            if user.id in whitelist:
                return

        limit, window = THRESHOLDS.get(action, (5, 10))
        key = (guild.id, user.id, action)
        now = datetime.now(timezone.utc).timestamp()
        self._action_log[key] = [t for t in self._action_log[key] if now - t < window]
        self._action_log[key].append(now)

        if len(self._action_log[key]) >= limit:
            self._action_log[key].clear()
            await self._punish(guild, user, action, cfg)

    async def _punish(self, guild, user, action, cfg):
        """Remove all roles from the offender."""
        log_ch = guild.get_channel(cfg[1]) if cfg and cfg[1] else None

        try:
            member = guild.get_member(user.id) or await guild.fetch_member(user.id)
            if member:
                roles_to_remove = [r for r in member.roles
                                   if r != guild.default_role and not r.managed]
                await member.remove_roles(*roles_to_remove,
                    reason=f"[AntiNuke] Triggered by action: {action}")
                punish_msg = f"🔱 All roles stripped from **{member}** (`{member.id}`)"
            else:
                punish_msg = f"⚠️ Could not find member `{user.id}` in guild."
        except Exception as e:
            punish_msg = f"⚠️ Could not punish `{user}`: {e}"

        if log_ch:
            e = discord.Embed(
                title="🛡️  AntiNuke Triggered!",
                description=(
                    f"**Action Detected:** `{action}`\n"
                    f"**Offender:** {user.mention} (`{user.id}`)\n"
                    f"**Action Taken:** {punish_msg}"
                ),
                color=0xFF0000,
                timestamp=datetime.now(timezone.utc))
            e.set_footer(text=FOOTER_TEXT)
            try:
                await log_ch.send(embed=e)
            except:
                pass

    # ── Listeners ─────────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.ban):
            await self._check(guild, entry.user, "ban")

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        guild = member.guild
        async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.kick):
            if entry.target.id == member.id:
                await self._check(guild, entry.user, "kick")

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        async for entry in channel.guild.audit_logs(limit=1,
                action=discord.AuditLogAction.channel_delete):
            await self._check(channel.guild, entry.user, "channel_delete")

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel):
        async for entry in channel.guild.audit_logs(limit=1,
                action=discord.AuditLogAction.channel_create):
            await self._check(channel.guild, entry.user, "channel_create")

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        async for entry in role.guild.audit_logs(limit=1,
                action=discord.AuditLogAction.role_delete):
            await self._check(role.guild, entry.user, "role_delete")

    @commands.Cog.listener()
    async def on_guild_role_create(self, role):
        async for entry in role.guild.audit_logs(limit=1,
                action=discord.AuditLogAction.role_create):
            await self._check(role.guild, entry.user, "role_create")

    @commands.Cog.listener()
    async def on_webhooks_update(self, channel):
        async for entry in channel.guild.audit_logs(limit=1,
                action=discord.AuditLogAction.webhook_create):
            await self._check(channel.guild, entry.user, "webhook_create")

    # ── Commands ──────────────────────────────────────────────────────────────
    @commands.group(name="antinuke", aliases=["an"], invoke_without_command=True,
                    help="AntiNuke system control panel")
    @commands.has_permissions(administrator=True)
    async def antinuke(self, ctx):
        cfg = await get_antinuke(ctx.guild.id)
        import json
        enabled    = cfg[0] if cfg else False
        log_ch     = ctx.guild.get_channel(cfg[1]) if cfg and cfg[1] else None
        whitelist  = json.loads(cfg[2]) if cfg and cfg[2] else []
        wl_members = [f"<@{uid}>" for uid in whitelist] or ["None"]

        e = discord.Embed(title="🛡️  AntiNuke Status", color=0x7B2FBE)
        e.add_field(name="Status",   value="🟢 Enabled" if enabled else "🔴 Disabled", inline=True)
        e.add_field(name="Log Channel", value=log_ch.mention if log_ch else "Not Set", inline=True)
        e.add_field(name="Whitelist", value=", ".join(wl_members), inline=False)

        e.add_field(name="📋 Thresholds", inline=False, value="\n".join(
            f"`{act}` — {limit} actions in {win}s"
            for act, (limit, win) in THRESHOLDS.items()))
        e.add_field(name="📌 Punishment", value="Strip all roles from offender", inline=False)
        e.set_footer(text=FOOTER_TEXT)
        await ctx.send(embed=e)

    @antinuke.command(name="enable", help="Enable AntiNuke")
    @commands.has_permissions(administrator=True)
    async def an_enable(self, ctx):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO antinuke(guild_id, enabled) VALUES(?,1) "
                "ON CONFLICT(guild_id) DO UPDATE SET enabled=1", (ctx.guild.id,))
            await db.commit()
        await ctx.send(embed=_ze("✅  AntiNuke Enabled", [f"**`»`** 🛡️ Server is now protected."], color=0x57F287))

    @antinuke.command(name="disable", help="Disable AntiNuke")
    @commands.has_permissions(administrator=True)
    async def an_disable(self, ctx):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO antinuke(guild_id, enabled) VALUES(?,0) "
                "ON CONFLICT(guild_id) DO UPDATE SET enabled=0", (ctx.guild.id,))
            await db.commit()
        await ctx.send(embed=_ze("⚠️  AntiNuke Disabled", [f"**`»`** ⚠️ Server is no longer protected."], color=0xFEE75C))

    @antinuke.command(name="logchannel", help="Set the AntiNuke alert channel")
    @commands.has_permissions(administrator=True)
    async def an_logchannel(self, ctx, channel: discord.TextChannel):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO antinuke(guild_id, log_channel) VALUES(?,?) "
                "ON CONFLICT(guild_id) DO UPDATE SET log_channel=?",
                    (ctx.guild.id, channel.id, channel.id))
            await db.commit()
        await ctx.send(embed=_ze("✅  Log Channel Set", [f"**`»`** AntiNuke alerts will go to {channel.mention}."], color=0x57F287))

    @antinuke.command(name="whitelist", help="Whitelist a user from AntiNuke checks")
    @commands.has_permissions(administrator=True)
    async def an_whitelist(self, ctx, member: discord.Member):
        import json
        cfg = await get_antinuke(ctx.guild.id)
        whitelist = json.loads(cfg[2]) if cfg and cfg[2] else []
        if member.id in whitelist:
            return await ctx.send(embed=_ze("⚠️  Already Whitelisted", [f"**`»`** {member.mention} is already whitelisted."], color=0xFEE75C))
        whitelist.append(member.id)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO antinuke(guild_id, whitelist) VALUES(?,?) "
                "ON CONFLICT(guild_id) DO UPDATE SET whitelist=?",
                    (ctx.guild.id, json.dumps(whitelist), json.dumps(whitelist)))
            await db.commit()
        await ctx.send(embed=_ze("✅  Whitelisted", [f"**`»`** {member.mention} is now whitelisted."], color=0x57F287))

    @antinuke.command(name="unwhitelist", help="Remove a user from the whitelist")
    @commands.has_permissions(administrator=True)
    async def an_unwhitelist(self, ctx, member: discord.Member):
        import json
        cfg = await get_antinuke(ctx.guild.id)
        whitelist = json.loads(cfg[2]) if cfg and cfg[2] else []
        if member.id not in whitelist:
            return await ctx.send(embed=_ze("❌  Not Whitelisted", [f"**`»`** {member.mention} is not on the whitelist."], color=0xED4245))
        whitelist.remove(member.id)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE antinuke SET whitelist=? WHERE guild_id=?",
                    (json.dumps(whitelist), ctx.guild.id))
            await db.commit()
        await ctx.send(embed=_ze("✅  Removed", [f"**`»`** {member.mention} removed from whitelist."], color=0x57F287))


async def setup(bot):
    await bot.add_cog(AntiNuke(bot))
