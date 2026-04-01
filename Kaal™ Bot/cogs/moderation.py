import discord
from discord import app_commands
from discord.ext import commands
from datetime import timedelta
import aiosqlite, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import ok, err, wrn, inf, make_embed, DB_PATH, C_MOD, _FOOT_ICON, BOT_NAME, PREFIX

MOD = "Moderation"

class Moderation(commands.Cog):
    def __init__(self, bot): self.bot = bot

    def can_act(self, a, t): return a.top_role > t.top_role

    # ── BAN ──────────────────────────────────────────────────────────────────
    @commands.command(name="ban", help="Ban a member from the server")
    @commands.has_permissions(ban_members=True)
    async def ban(self, ctx, member: discord.Member, *, reason="No reason provided"):
        if not self.can_act(ctx.author, member):
            return await ctx.send(embed=err("Cannot Ban", "That member has a higher or equal role.", MOD))
        await member.ban(reason=reason)
        e = discord.Embed(
            title="🔨  Member Banned",
            description=(
                f"> **`»`** **User** — {member.mention} (`{member.id}`)\n"
                f"> **`»`** **Reason** — {reason}\n"
                f"> **`»`** **Moderator** — {ctx.author.mention}\n"
                f"-# {member} has been permanently banned."
            ), color=C_MOD)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    @app_commands.command(name="ban", description="Ban a member from the server")
    @app_commands.checks.has_permissions(ban_members=True)
    async def slash_ban(self, i: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        if not self.can_act(i.user, member): return await i.response.send_message(embed=err("Cannot Ban","Higher role.", MOD), ephemeral=True)
        await member.ban(reason=reason)
        e = discord.Embed(title="🔨  Member Banned", description=(
            f"> **`»`** **User** — {member.mention}\n"
            f"> **`»`** **Reason** — {reason}\n"
            f"-# Banned by {i.user}"), color=C_MOD)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await i.response.send_message(embed=e)

    # ── KICK ─────────────────────────────────────────────────────────────────
    @commands.command(name="kick", help="Kick a member from the server")
    @commands.has_permissions(kick_members=True)
    async def kick(self, ctx, member: discord.Member, *, reason="No reason provided"):
        if not self.can_act(ctx.author, member):
            return await ctx.send(embed=err("Cannot Kick", "That member has a higher or equal role.", MOD))
        await member.kick(reason=reason)
        e = discord.Embed(title="👢  Member Kicked", description=(
            f"> **`»`** **User** — {member.mention} (`{member.id}`)\n"
            f"> **`»`** **Reason** — {reason}\n"
            f"> **`»`** **Moderator** — {ctx.author.mention}\n"
            f"-# {member} has been kicked from the server."), color=0xFF8C00)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    @app_commands.command(name="kick", description="Kick a member")
    @app_commands.checks.has_permissions(kick_members=True)
    async def slash_kick(self, i: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        await member.kick(reason=reason)
        e = discord.Embed(title="👢  Member Kicked", description=(
            f"> **`»`** **User** — {member.mention}\n"
            f"> **`»`** **Reason** — {reason}"), color=0xFF8C00)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await i.response.send_message(embed=e)

    # ── MUTE ─────────────────────────────────────────────────────────────────
    @commands.command(name="mute", aliases=["timeout"], help="Timeout a member (minutes)")
    @commands.has_permissions(moderate_members=True)
    async def mute(self, ctx, member: discord.Member, minutes: int = 10, *, reason="No reason provided"):
        if not self.can_act(ctx.author, member):
            return await ctx.send(embed=err("Cannot Mute", "Higher role.", MOD))
        await member.timeout(timedelta(minutes=minutes), reason=reason)
        e = discord.Embed(title="⏳  Member Muted", description=(
            f"> **`»`** **User** — {member.mention} (`{member.id}`)\n"
            f"> **`»`** **Duration** — {minutes} minute(s)\n"
            f"> **`»`** **Reason** — {reason}\n"
            f"> **`»`** **Moderator** — {ctx.author.mention}\n"
            f"-# Timeout will expire automatically."), color=0xFB923C)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    @app_commands.command(name="mute", description="Timeout a member (in minutes)")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def slash_mute(self, i: discord.Interaction, member: discord.Member, minutes: int = 10, reason: str = "No reason provided"):
        await member.timeout(timedelta(minutes=minutes), reason=reason)
        e = discord.Embed(title="⏳  Member Muted", description=(
            f"> **`»`** **User** — {member.mention}\n"
            f"> **`»`** **Duration** — {minutes}m\n"
            f"> **`»`** **Reason** — {reason}"), color=0xFB923C)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await i.response.send_message(embed=e)

    # ── UNMUTE ───────────────────────────────────────────────────────────────
    @commands.command(name="unmute", help="Remove timeout from a member")
    @commands.has_permissions(moderate_members=True)
    async def unmute(self, ctx, member: discord.Member):
        await member.timeout(None)
        await ctx.send(embed=discord.Embed(title="✅  Timeout Removed", description=(
            f"> **`»`** **User** — {member.mention}\n"
            f"-# Timeout has been lifted."), color=0x57F287).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON))

    # ── WARN ─────────────────────────────────────────────────────────────────
    @commands.command(name="warn", help="Warn a member")
    @commands.has_permissions(manage_messages=True)
    async def warn_cmd(self, ctx, member: discord.Member, *, reason="No reason provided"):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT INTO warnings(user_id,guild_id,reason,mod_id) VALUES(?,?,?,?)",
                             (member.id, ctx.guild.id, reason, ctx.author.id))
            await db.commit()
        try:
            dm = discord.Embed(title="⚠️  You Have Been Warned", description=(
                f"> **`»`** **Server** — {ctx.guild.name}\n"
                f"> **`»`** **Reason** — {reason}\n"
                f"-# Please follow the server rules."), color=0xFEE75C)
            dm.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
            await member.send(embed=dm)
        except discord.Forbidden: pass
        e = discord.Embed(title="⚠️  Member Warned", description=(
            f"> **`»`** **User** — {member.mention} (`{member.id}`)\n"
            f"> **`»`** **Reason** — {reason}\n"
            f"> **`»`** **Moderator** — {ctx.author.mention}\n"
            f"-# Warning has been logged and DM sent."), color=0xFEE75C)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    # ── WARNINGS ─────────────────────────────────────────────────────────────
    @commands.command(name="warnings", aliases=["warns"], help="View a member's warnings")
    async def warnings(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT id,reason,mod_id,created_at FROM warnings WHERE user_id=? AND guild_id=?",
                                  (member.id, ctx.guild.id)) as cur:
                rows = await cur.fetchall()
        if not rows:
            return await ctx.send(embed=discord.Embed(title="📋  Warnings", description=(
                f"> **`»`** **User** — {member.mention}\n"
                f"> **`»`** **Warnings** — None\n"
                f"-# This member has a clean record."), color=0x57F287).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON))
        lines = "\n".join(f"> **`#{r[0]}`** {r[1]} — <@{r[2]}>" for r in rows)
        e = discord.Embed(title=f"⚠️  Warnings — {member.display_name}",
            description=f"> **`»`** **Total** — {len(rows)} warning(s)\n\n{lines}\n-# Use `.clearwarns` to remove all.",
            color=0xFEE75C)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    # ── CLEARWARNS ───────────────────────────────────────────────────────────
    @commands.command(name="clearwarns", help="Clear all warnings for a member")
    @commands.has_permissions(manage_messages=True)
    async def clearwarns(self, ctx, member: discord.Member):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("DELETE FROM warnings WHERE user_id=? AND guild_id=?", (member.id, ctx.guild.id))
            await db.commit()
        await ctx.send(embed=discord.Embed(title="✅  Warnings Cleared", description=(
            f"> **`»`** **User** — {member.mention}\n"
            f"-# All warnings have been removed."), color=0x57F287).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON))

    # ── PURGE ────────────────────────────────────────────────────────────────
    @commands.command(name="purge", aliases=["clear"], help="Bulk delete messages")
    @commands.has_permissions(manage_messages=True)
    async def purge(self, ctx, amount: int = 1000):
        amount = min(max(amount, 1), 100)
        deleted = await ctx.channel.purge(limit=amount + 1)
        msg = await ctx.send(embed=discord.Embed(title="🗑️  Messages Purged", description=(
            f"> **`»`** **Deleted** — {len(deleted)-1} message(s)\n"
            f"> **`»`** **Channel** — {ctx.channel.mention}\n"
            f"-# Messages have been permanently removed."), color=0x57F287).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON))
        import asyncio; await asyncio.sleep(4); await msg.delete()

    @app_commands.command(name="purge", description="Bulk delete messages (max 100)")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def slash_purge(self, i: discord.Interaction, amount: int = 1000):
        await i.response.defer(ephemeral=True)
        deleted = await i.channel.purge(limit=min(amount, 100))
        await i.followup.send(embed=discord.Embed(title="🗑️  Messages Purged", description=(
            f"> **`»`** **Deleted** — {len(deleted)} message(s)"), color=0x57F287).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON), ephemeral=True)

    # ── SLOWMODE ─────────────────────────────────────────────────────────────
    @commands.command(name="slowmode", help="Set channel slowmode (seconds)")
    @commands.has_permissions(manage_channels=True)
    async def slowmode(self, ctx, seconds: int = 0):
        await ctx.channel.edit(slowmode_delay=seconds)
        status = f"{seconds}s" if seconds else "Disabled"
        await ctx.send(embed=discord.Embed(title="🐢  Slowmode Updated", description=(
            f"> **`»`** **Channel** — {ctx.channel.mention}\n"
            f"> **`»`** **Status** — {status}\n"
            f"-# Slowmode has been updated."), color=0x57F287).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON))

    # ── LOCK ─────────────────────────────────────────────────────────────────
    @commands.command(name="lock", help="Lock a channel")
    @commands.has_permissions(manage_channels=True)
    async def lock(self, ctx, channel: discord.TextChannel = None):
        ch = channel or ctx.channel
        await ch.set_permissions(ctx.guild.default_role, send_messages=False)
        await ctx.send(embed=discord.Embed(title="🔒  Channel Locked", description=(
            f"> **`»`** **Channel** — {ch.mention}\n"
            f"> **`»`** **By** — {ctx.author.mention}\n"
            f"-# Members can no longer send messages here."), color=C_MOD).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON))

    @app_commands.command(name="lock", description="Lock a channel")
    @app_commands.checks.has_permissions(manage_channels=True)
    async def slash_lock(self, i: discord.Interaction, channel: discord.TextChannel = None):
        ch = channel or i.channel
        await ch.set_permissions(i.guild.default_role, send_messages=False)
        await i.response.send_message(embed=discord.Embed(title="🔒  Channel Locked", description=(
            f"> **`»`** **Channel** — {ch.mention}\n-# Locked."), color=C_MOD).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON))

    # ── UNLOCK ───────────────────────────────────────────────────────────────
    @commands.command(name="unlock", help="Unlock a channel")
    @commands.has_permissions(manage_channels=True)
    async def unlock(self, ctx, channel: discord.TextChannel = None):
        ch = channel or ctx.channel
        await ch.set_permissions(ctx.guild.default_role, send_messages=True)
        await ctx.send(embed=discord.Embed(title="🔓  Channel Unlocked", description=(
            f"> **`»`** **Channel** — {ch.mention}\n"
            f"-# Members can send messages again."), color=0x57F287).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON))

    # ── UNBAN ────────────────────────────────────────────────────────────────
    @commands.command(name="unban", help="Unban a user by ID")
    @commands.has_permissions(ban_members=True)
    async def unban(self, ctx, user_id: int):
        try:
            user = await self.bot.fetch_user(user_id)
            await ctx.guild.unban(user)
            await ctx.send(embed=discord.Embed(title="✅  User Unbanned", description=(
                f"> **`»`** **User** — {user} (`{user.id}`)\n"
                f"-# User can now rejoin the server."), color=0x57F287).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON))
        except discord.NotFound:
            await ctx.send(embed=err("Not Found", "That user isn't banned or doesn't exist.", MOD))

    # ── SOFTBAN ──────────────────────────────────────────────────────────────
    @commands.command(name="softban", help="Ban + immediately unban (clears messages)")
    @commands.has_permissions(ban_members=True)
    async def softban(self, ctx, member: discord.Member, *, reason="No reason provided"):
        if not self.can_act(ctx.author, member):
            return await ctx.send(embed=err("Cannot Softban", "Higher role.", MOD))
        await member.ban(reason=f"Softban: {reason}", delete_message_days=7)
        await ctx.guild.unban(member)
        await ctx.send(embed=discord.Embed(title="🔨  Member Softbanned", description=(
            f"> **`»`** **User** — {member.mention} (`{member.id}`)\n"
            f"> **`»`** **Reason** — {reason}\n"
            f"-# Messages purged. User can still rejoin."), color=C_MOD).set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON))

async def setup(bot):
    await bot.add_cog(Moderation(bot))
