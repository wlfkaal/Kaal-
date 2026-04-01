import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import err, _FOOT_ICON, BOT_NAME, DB_PATH

MOD = "Greetings"

def _e(title, lines, color=0x3B82F6, thumb=None):
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
    return e

def _fmt(template, member):
    return (template
        .replace("{user}", member.mention)
        .replace("{username}", member.display_name)
        .replace("{server}", member.guild.name)
        .replace("{count}", str(member.guild.member_count)))

async def _cfg(gid):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT welcome_channel,leave_channel,welcome_msg,leave_msg FROM guild_settings WHERE guild_id=?", (gid,)) as c:
            return await c.fetchone()

class Welcome(commands.Cog):
    def __init__(self, bot): self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member):
        row = await _cfg(member.guild.id)
        if not row or not row[0]: return
        ch = member.guild.get_channel(row[0])
        if not ch: return
        msg = row[2] or "Welcome {user} to **{server}**!"
        e = discord.Embed(title="👋  Welcome!", description=(
            f"> **`»`** {_fmt(msg, member)}\n"
            f"> **`»`** **Account Created** — {discord.utils.format_dt(member.created_at,'R')}\n"
            f"> **`»`** **Member Count** — You are member **#{member.guild.member_count}**\n"
            f"-# Enjoy your stay in **{member.guild.name}**!"), color=0x57F287)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ch.send(embed=e)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        row = await _cfg(member.guild.id)
        if not row or not row[1]: return
        ch = member.guild.get_channel(row[1])
        if not ch: return
        msg = row[3] or "{username} has left **{server}**."
        e = discord.Embed(title="👋  Goodbye!", description=(
            f"> **`»`** {_fmt(msg, member)}\n"
            f"-# We hope to see them again."), color=0x95A5A6)
        e.set_thumbnail(url=member.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ch.send(embed=e)

    @commands.command(name="setwelcome", help="Set the welcome channel")
    @commands.has_permissions(manage_guild=True)
    async def setwelcome(self, ctx, channel: discord.TextChannel):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT INTO guild_settings(guild_id,welcome_channel) VALUES(?,?) ON CONFLICT(guild_id) DO UPDATE SET welcome_channel=?",
                             (ctx.guild.id,channel.id,channel.id))
            await db.commit()
        await ctx.send(embed=_e("✅  Welcome Channel Set",[
            f"**`»`** **Channel** — {channel.mention}",
            f"-# Welcome messages will go here."], color=0x57F287))

    @app_commands.command(name="setwelcome", description="Set the welcome channel")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def slash_setwelcome(self, i: discord.Interaction, channel: discord.TextChannel):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT INTO guild_settings(guild_id,welcome_channel) VALUES(?,?) ON CONFLICT(guild_id) DO UPDATE SET welcome_channel=?",
                             (i.guild.id,channel.id,channel.id))
            await db.commit()
        await i.response.send_message(embed=_e("✅  Welcome Channel Set",[f"**`»`** **Channel** — {channel.mention}"], color=0x57F287))

    @commands.command(name="setleave", help="Set the leave channel")
    @commands.has_permissions(manage_guild=True)
    async def setleave(self, ctx, channel: discord.TextChannel):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT INTO guild_settings(guild_id,leave_channel) VALUES(?,?) ON CONFLICT(guild_id) DO UPDATE SET leave_channel=?",
                             (ctx.guild.id,channel.id,channel.id))
            await db.commit()
        await ctx.send(embed=_e("✅  Leave Channel Set",[f"**`»`** **Channel** — {channel.mention}"], color=0x57F287))

    @commands.command(name="welcomemsg", help="Set welcome message. Use {user},{server},{count}")
    @commands.has_permissions(manage_guild=True)
    async def welcomemsg(self, ctx, *, msg: str):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT INTO guild_settings(guild_id,welcome_msg) VALUES(?,?) ON CONFLICT(guild_id) DO UPDATE SET welcome_msg=?",
                             (ctx.guild.id,msg,msg))
            await db.commit()
        await ctx.send(embed=_e("✅  Welcome Message Set",[
            f"**`»`** **Message** — {msg}",
            f"**`»`** **Variables** — `{{user}}` `{{username}}` `{{server}}` `{{count}}`",
        ], color=0x57F287))

    @commands.command(name="leavemsg", help="Set leave message. Use {user},{server}")
    @commands.has_permissions(manage_guild=True)
    async def leavemsg(self, ctx, *, msg: str):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT INTO guild_settings(guild_id,leave_msg) VALUES(?,?) ON CONFLICT(guild_id) DO UPDATE SET leave_msg=?",
                             (ctx.guild.id,msg,msg))
            await db.commit()
        await ctx.send(embed=_e("✅  Leave Message Set",[f"**`»`** **Message** — {msg}"], color=0x57F287))

    @commands.command(name="testwelcome", help="Preview the welcome message")
    @commands.has_permissions(manage_guild=True)
    async def testwelcome(self, ctx):
        row = await _cfg(ctx.guild.id)
        if not row or not row[0]: return await ctx.send(embed=err("Not Configured","Set a welcome channel first.", MOD))
        msg = row[2] or "Welcome {user} to **{server}**!"
        e = discord.Embed(title="👋  Welcome! [PREVIEW]", description=(
            f"> **`»`** {_fmt(msg, ctx.author)}\n"
            f"-# This is a preview — not a real join event."), color=0x3B82F6)
        e.set_thumbnail(url=ctx.author.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}  •  Preview", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    @commands.command(name="testleave", help="Preview the leave message")
    @commands.has_permissions(manage_guild=True)
    async def testleave(self, ctx):
        row = await _cfg(ctx.guild.id)
        if not row or not row[1]: return await ctx.send(embed=err("Not Configured","Set a leave channel first.", MOD))
        msg = row[3] or "{username} has left **{server}**."
        e = discord.Embed(title="👋  Goodbye! [PREVIEW]", description=(
            f"> **`»`** {_fmt(msg, ctx.author)}\n"
            f"-# This is a preview — not a real leave event."), color=0x95A5A6)
        e.set_thumbnail(url=ctx.author.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}  •  Preview", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

async def setup(bot):
    await bot.add_cog(Welcome(bot))
