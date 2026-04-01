import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite
from datetime import datetime, timezone
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import success, error, info, warn, make_embed, action_embed, DB_PATH, FOOTER_TEXT, ACCENT, COLOR_LOG


async def ensure_log_table():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS server_logs (
                guild_id         INTEGER PRIMARY KEY,
                log_channel      INTEGER DEFAULT NULL,
                log_joins        INTEGER DEFAULT 1,
                log_leaves       INTEGER DEFAULT 1,
                log_bans         INTEGER DEFAULT 1,
                log_message_edit INTEGER DEFAULT 1,
                log_message_del  INTEGER DEFAULT 1,
                log_role_changes INTEGER DEFAULT 1,
                log_nickname     INTEGER DEFAULT 1,
                log_voice        INTEGER DEFAULT 1
            )
        """)
        await db.commit()


async def get_log_cfg(guild_id):
    await ensure_log_table()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT * FROM server_logs WHERE guild_id=?", (guild_id,)) as cur:
            return await cur.fetchone()


async def send_log(bot, guild_id, embed: discord.Embed):
    cfg = await get_log_cfg(guild_id)
    if not cfg or not cfg[1]:
        return
    guild = bot.get_guild(guild_id)
    if not guild:
        return
    ch = guild.get_channel(cfg[1])
    if ch:
        try:
            await ch.send(embed=embed)
        except:
            pass


def log_embed(title, description="", color=0x5865F2, **fields):
    e = discord.Embed(title=title, description=description, color=color,
                      timestamp=datetime.now(timezone.utc))
    for name, value in fields.items():
        e.add_field(name=name.replace("_", " ").title(), value=value, inline=True)
    e.set_footer(text=FOOTER_TEXT)
    return e



def _ze(title, lines, color=0x2B2D31, thumb=None):
    from main import _FOOT_ICON, BOT_NAME, FOOTER_TEXT
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=FOOTER_TEXT, icon_url=_FOOT_ICON)
    return e

class Logging(commands.Cog):
    """📋 Server Logging"""

    def __init__(self, bot):
        self.bot = bot

    # ── JOINS ─────────────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        cfg = await get_log_cfg(member.guild.id)
        if not cfg or not cfg[2]:
            return
        e = log_embed(
            "📥  Member Joined", color=0x2ECC71,
            user=f"{member.mention} (`{member.id}`)",
            account_age=discord.utils.format_dt(member.created_at, "R"),
            member_count=str(member.guild.member_count)
        )
        e.set_thumbnail(url=member.display_avatar.url)
        await send_log(self.bot, member.guild.id, e)

    # ── LEAVES ────────────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        cfg = await get_log_cfg(member.guild.id)
        if not cfg or not cfg[3]:
            return
        roles = [r.mention for r in member.roles if r.name != "@everyone"]
        e = log_embed(
            "📤  Member Left", color=0xE74C3C,
            user=f"{member} (`{member.id}`)",
            joined=discord.utils.format_dt(member.joined_at, "R") if member.joined_at else "?",
            roles=", ".join(roles) or "None"
        )
        e.set_thumbnail(url=member.display_avatar.url)
        await send_log(self.bot, member.guild.id, e)

    # ── BANS ──────────────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        cfg = await get_log_cfg(guild.id)
        if not cfg or not cfg[4]:
            return
        reason = "Unknown"
        mod    = "Unknown"
        async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.ban):
            reason = entry.reason or "No reason"
            mod    = str(entry.user)
        e = log_embed(
            "🔨  Member Banned", color=0xFF0000,
            user=f"{user} (`{user.id}`)",
            moderator=mod,
            reason=reason
        )
        e.set_thumbnail(url=user.display_avatar.url)
        await send_log(self.bot, guild.id, e)

    @commands.Cog.listener()
    async def on_member_unban(self, guild: discord.Guild, user: discord.User):
        cfg = await get_log_cfg(guild.id)
        if not cfg or not cfg[4]:
            return
        e = log_embed("✅  Member Unbanned", color=0x2ECC71,
                      user=f"{user} (`{user.id}`)")
        await send_log(self.bot, guild.id, e)

    # ── MESSAGE EDIT ──────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if not before.guild or before.author.bot:
            return
        if before.content == after.content:
            return
        cfg = await get_log_cfg(before.guild.id)
        if not cfg or not cfg[5]:
            return
        e = discord.Embed(title="✏️  Message Edited", color=0xF39C12,
                          timestamp=datetime.now(timezone.utc))
        e.add_field(name="Author", value=before.author.mention, inline=True)
        e.add_field(name="Channel", value=before.channel.mention, inline=True)
        e.add_field(name="Before", value=before.content[:512] or "*empty*", inline=False)
        e.add_field(name="After", value=after.content[:512] or "*empty*", inline=False)
        e.add_field(name="Jump", value=f"[Click here]({after.jump_url})", inline=True)
        e.set_footer(text=FOOTER_TEXT)
        await send_log(self.bot, before.guild.id, e)

    # ── MESSAGE DELETE ────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if not message.guild or message.author.bot:
            return
        cfg = await get_log_cfg(message.guild.id)
        if not cfg or not cfg[6]:
            return
        e = discord.Embed(title="🗑️  Message Deleted", color=0xE74C3C,
                          timestamp=datetime.now(timezone.utc))
        e.add_field(name="Author", value=message.author.mention, inline=True)
        e.add_field(name="Channel", value=message.channel.mention, inline=True)
        e.add_field(name="Content", value=message.content[:512] or "*empty*", inline=False)
        if message.attachments:
            e.add_field(name="Attachments",
                value="\n".join(a.filename for a in message.attachments), inline=False)
        e.set_footer(text=FOOTER_TEXT)
        await send_log(self.bot, message.guild.id, e)

    # ── ROLE CHANGES ──────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        cfg = await get_log_cfg(before.guild.id)
        if not cfg:
            return

        # Role changes
        if cfg[7]:
            added   = [r for r in after.roles if r not in before.roles]
            removed = [r for r in before.roles if r not in after.roles]
            if added or removed:
                e = discord.Embed(title="🎭  Roles Updated", color=0x9B59B6,
                                  timestamp=datetime.now(timezone.utc))
                e.add_field(name="Member", value=after.mention, inline=True)
                if added:
                    e.add_field(name="➕ Added",
                        value=", ".join(r.mention for r in added), inline=False)
                if removed:
                    e.add_field(name="➖ Removed",
                        value=", ".join(r.mention for r in removed), inline=False)
                e.set_footer(text=FOOTER_TEXT)
                await send_log(self.bot, before.guild.id, e)

        # Nickname changes
        if cfg[8] and before.nick != after.nick:
            e = discord.Embed(title="📝  Nickname Changed", color=0x3498DB,
                              timestamp=datetime.now(timezone.utc))
            e.add_field(name="Member", value=after.mention, inline=True)
            e.add_field(name="Before", value=before.nick or "*none*", inline=True)
            e.add_field(name="After", value=after.nick or "*none*", inline=True)
            e.set_footer(text=FOOTER_TEXT)
            await send_log(self.bot, before.guild.id, e)

    # ── VOICE STATE ───────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        cfg = await get_log_cfg(member.guild.id)
        if not cfg or not cfg[9]:
            return
        if before.channel == after.channel:
            return
        if not before.channel and after.channel:
            action = f"Joined **{after.channel.name}**"
            color  = 0x2ECC71
        elif before.channel and not after.channel:
            action = f"Left **{before.channel.name}**"
            color  = 0xE74C3C
        else:
            action = f"Moved **{before.channel.name}** → **{after.channel.name}**"
            color  = 0xF39C12
        e = discord.Embed(title="🔊  Voice Update", description=f"{member.mention} {action}",
                          color=color, timestamp=datetime.now(timezone.utc))
        e.set_footer(text=FOOTER_TEXT)
        await send_log(self.bot, member.guild.id, e)

    # ── COMMANDS ──────────────────────────────────────────────────────────────
    @commands.group(name="logs", invoke_without_command=True, help="Server logging control panel")
    @commands.has_permissions(manage_guild=True)
    async def logs(self, ctx):
        cfg = await get_log_cfg(ctx.guild.id)
        log_ch = ctx.guild.get_channel(cfg[1]) if cfg and cfg[1] else None
        def s(v): return "🟢" if v else "🔴"
        e = discord.Embed(title="📋  Server Logging", color=0x5865F2)
        e.add_field(name="Log Channel",     value=log_ch.mention if log_ch else "❌ Not Set", inline=False)
        e.add_field(name="📥 Joins",        value=s(cfg[2] if cfg else 0), inline=True)
        e.add_field(name="📤 Leaves",       value=s(cfg[3] if cfg else 0), inline=True)
        e.add_field(name="🔨 Bans",         value=s(cfg[4] if cfg else 0), inline=True)
        e.add_field(name="✏️ Msg Edits",    value=s(cfg[5] if cfg else 0), inline=True)
        e.add_field(name="🗑️ Msg Deletes",  value=s(cfg[6] if cfg else 0), inline=True)
        e.add_field(name="🎭 Role Changes", value=s(cfg[7] if cfg else 0), inline=True)
        e.add_field(name="📝 Nicknames",    value=s(cfg[8] if cfg else 0), inline=True)
        e.add_field(name="🔊 Voice",        value=s(cfg[9] if cfg else 0), inline=True)
        e.set_footer(text=FOOTER_TEXT)
        await ctx.send(embed=e)

    @logs.command(name="setchannel", help="Set the log channel")
    @commands.has_permissions(manage_guild=True)
    async def logs_setchannel(self, ctx, channel: discord.TextChannel):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO server_logs(guild_id, log_channel) VALUES(?,?) "
                "ON CONFLICT(guild_id) DO UPDATE SET log_channel=?",
                    (ctx.guild.id, channel.id, channel.id))
            await db.commit()
        await ctx.send(embed=_ze("✅  Log Channel Set", [f"**`»`** All logs will go to {channel.mention}."], color=0x57F287))

    async def _toggle_log(self, ctx, col: str, label: str):
        cfg = await get_log_cfg(ctx.guild.id)
        cols = [None,"log_channel","log_joins","log_leaves","log_bans",
                "log_message_edit","log_message_del","log_role_changes","log_nickname","log_voice"]
        idx = cols.index(col)
        current = cfg[idx] if cfg else 0
        new_val = 0 if current else 1
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                f"INSERT INTO server_logs(guild_id, {col}) VALUES(?,?) "
                f"ON CONFLICT(guild_id) DO UPDATE SET {col}=?",
                    (ctx.guild.id, new_val, new_val))
            await db.commit()
        state = "🟢 Enabled" if new_val else "🔴 Disabled"
        await ctx.send(embed=success(f"{label} Logging", f"{label} logging is now **{state}**."))

    @logs.command(name="joins")
    async def l_joins(self, ctx):
        await self._toggle_log(ctx, "log_joins", "Join")

    @logs.command(name="leaves")
    async def l_leaves(self, ctx):
        await self._toggle_log(ctx, "log_leaves", "Leave")

    @logs.command(name="bans")
    async def l_bans(self, ctx):
        await self._toggle_log(ctx, "log_bans", "Ban")

    @logs.command(name="edits")
    async def l_edits(self, ctx):
        await self._toggle_log(ctx, "log_message_edit", "Message Edit")

    @logs.command(name="deletes")
    async def l_deletes(self, ctx):
        await self._toggle_log(ctx, "log_message_del", "Message Delete")

    @logs.command(name="roles")
    async def l_roles(self, ctx):
        await self._toggle_log(ctx, "log_role_changes", "Role Changes")

    @logs.command(name="voice")
    async def l_voice(self, ctx):
        await self._toggle_log(ctx, "log_voice", "Voice")


async def setup(bot):
    await bot.add_cog(Logging(bot))
