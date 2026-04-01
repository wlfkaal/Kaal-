import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime, timezone
import platform, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import err, make_embed, C_INFO, _FOOT_ICON, BOT_NAME, PREFIX, ACCENT

MOD = "Utility"

def _e(title, lines, color=C_INFO, thumb=None, img=None):
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    if img:   e.set_image(url=img)
    e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
    return e

class Utility(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.start_time = datetime.now(timezone.utc)

    @commands.command(name="serverinfo", aliases=["si","server"], help="Display server information")
    async def serverinfo(self, ctx):
        await ctx.send(embed=self._server(ctx.guild))

    @app_commands.command(name="serverinfo", description="Display server information")
    async def slash_serverinfo(self, i: discord.Interaction):
        await i.response.send_message(embed=self._server(i.guild))

    def _server(self, g: discord.Guild):
        online = sum(1 for m in g.members if m.status != discord.Status.offline)
        e = discord.Embed(title=f"📊  {g.name}", color=ACCENT)
        if g.icon: e.set_thumbnail(url=g.icon.url)
        e.description = "\n".join(f"> {l}" for l in [
            f"**`»`** **Owner** — {g.owner.mention}",
            f"**`»`** **Server ID** — `{g.id}`",
            f"**`»`** **Created** — {discord.utils.format_dt(g.created_at,'D')}",
            f"**`»`** **Members** — `{g.member_count}` total  |  `{online}` online",
            f"**`»`** **Channels** — `{len(g.text_channels)}` text  |  `{len(g.voice_channels)}` voice",
            f"**`»`** **Roles** — `{len(g.roles)}`",
            f"**`»`** **Emojis** — `{len(g.emojis)}`",
            f"**`»`** **Boost Level** — Level `{g.premium_tier}`  |  `{g.premium_subscription_count}` boosts",
            f"**`»`** **Verification** — {str(g.verification_level).title()}",
            f"-# Use `{PREFIX}help` for more commands.",
        ])
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        return e

    @commands.command(name="userinfo", aliases=["ui","whois"], help="Show info about a member")
    async def userinfo(self, ctx, member: discord.Member = None):
        await ctx.send(embed=self._user(member or ctx.author))

    @app_commands.command(name="userinfo", description="Show info about a member")
    async def slash_userinfo(self, i: discord.Interaction, member: discord.Member = None):
        await i.response.send_message(embed=self._user(member or i.user))

    def _user(self, m: discord.Member):
        status_map = {discord.Status.online:"🟢 Online",discord.Status.idle:"🟡 Idle",
                      discord.Status.dnd:"🔴 DND",discord.Status.offline:"⚫ Offline"}
        roles = [r.mention for r in reversed(m.roles) if r.name!="@everyone"]
        badges = []
        if m.public_flags.staff: badges.append("👨‍💼 Staff")
        if m.public_flags.partner: badges.append("🤝 Partner")
        if m.bot: badges.append("🤖 Bot")
        if m.premium_since: badges.append("🚀 Booster")
        lines = [
            f"**`»`** **User** — {m.mention} (`{m.id}`)",
            f"**`»`** **Display Name** — {m.display_name}",
            f"**`»`** **Status** — {status_map.get(m.status,'Unknown')}",
            f"**`»`** **Account Created** — {discord.utils.format_dt(m.created_at,'D')} ({discord.utils.format_dt(m.created_at,'R')})",
            f"**`»`** **Joined Server** — {discord.utils.format_dt(m.joined_at,'D') if m.joined_at else '?'} ({discord.utils.format_dt(m.joined_at,'R') if m.joined_at else '?'})",
            f"**`»`** **Badges** — {' '.join(badges) or 'None'}",
            f"**`»`** **Top Role** — {m.top_role.mention if m.top_role.name!='@everyone' else 'None'}",
        ]
        if roles: lines.append(f"**`»`** **Roles ({len(roles)})** — {' '.join(roles[:10])}{'…' if len(roles)>10 else ''}")
        lines.append(f"-# ID: `{m.id}`")
        e = discord.Embed(title=f"👤  {m}", color=m.color or ACCENT)
        e.description = "\n".join(f"> {l}" for l in lines)
        e.set_thumbnail(url=m.display_avatar.url)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        return e

    @commands.command(name="avatar", aliases=["av","pfp"], help="Show a member's avatar")
    async def avatar(self, ctx, member: discord.Member = None):
        m = member or ctx.author
        await ctx.send(embed=self._av(m))

    @app_commands.command(name="avatar", description="Show a member's avatar")
    async def slash_avatar(self, i: discord.Interaction, member: discord.Member = None):
        await i.response.send_message(embed=self._av(member or i.user))

    def _av(self, m: discord.Member):
        e = discord.Embed(title=f"🖼️  {m.display_name}'s Avatar", color=ACCENT)
        e.set_image(url=m.display_avatar.url)
        e.description = "\n".join(f"> {l}" for l in [
            f"**`»`** **User** — {m.mention}",
            f"**`»`** **Format** — [PNG]({m.display_avatar.replace(format='png',size=1024).url})  |  [JPG]({m.display_avatar.replace(format='jpg',size=1024).url})  |  [WEBP]({m.display_avatar.replace(format='webp',size=1024).url})",
        ])
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        return e

    @commands.command(name="uptime", help="Show bot uptime")
    async def uptime(self, ctx):
        await ctx.send(embed=self._up())

    @app_commands.command(name="uptime", description="Show bot uptime")
    async def slash_uptime(self, i: discord.Interaction):
        await i.response.send_message(embed=self._up())

    def _up(self):
        delta = datetime.now(timezone.utc) - self.start_time
        d,rem = divmod(int(delta.total_seconds()),86400); h,rem = divmod(rem,3600); m,s = divmod(rem,60)
        pct = min(delta.total_seconds()/86400,1.0)
        bar = "█"*int(pct*20)+"░"*(20-int(pct*20))
        return _e("⏱️  Bot Uptime", [
            f"**`»`** **Duration** — `{d}d {h}h {m}m {s}s`",
            f"**`»`** **Progress** — `[{bar}]`",
            f"**`»`** **Since** — {discord.utils.format_dt(self.start_time,'R')}",
        ], color=ACCENT)

    @commands.command(name="botinfo", aliases=["about"], help="Show bot information")
    async def botinfo(self, ctx):
        await ctx.send(embed=self._bi())

    @app_commands.command(name="botinfo", description="Show information about Kaal™")
    async def slash_botinfo(self, i: discord.Interaction):
        await i.response.send_message(embed=self._bi())

    def _bi(self):
        e = discord.Embed(title=f"🤖  {BOT_NAME} — Bot Information", color=ACCENT)
        e.set_thumbnail(url=self.bot.user.display_avatar.url)
        e.description = "\n".join(f"> {l}" for l in [
            f"**`»`** **Name** — {self.bot.user}",
            f"**`»`** **ID** — `{self.bot.user.id}`",
            f"**`»`** **Servers** — `{len(self.bot.guilds)}`",
            f"**`»`** **Users** — `{len(self.bot.users)}`",
            f"**`»`** **Python** — `{platform.python_version()}`",
            f"**`»`** **discord.py** — `{discord.__version__}`",
            f"**`»`** **Prefix** — `{PREFIX}`",
            f"-# Made with ❤️ by {BOT_NAME} Devs",
        ])
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        return e

    @commands.command(name="channelinfo", aliases=["ci"], help="Show info about a channel")
    async def channelinfo(self, ctx, channel: discord.TextChannel = None):
        ch = channel or ctx.channel
        await ctx.send(embed=_e(f"📋  #{ch.name}", [
            f"**`»`** **ID** — `{ch.id}`",
            f"**`»`** **Created** — {discord.utils.format_dt(ch.created_at,'D')}",
            f"**`»`** **Slowmode** — {f'{ch.slowmode_delay}s' if ch.slowmode_delay else 'Off'}",
            f"**`»`** **NSFW** — {'Yes' if ch.is_nsfw() else 'No'}",
            f"**`»`** **Category** — {ch.category.name if ch.category else 'None'}",
            f"**`»`** **Topic** — {ch.topic[:80] if ch.topic else 'None'}",
        ], color=ACCENT))

    @commands.command(name="roleinfo", aliases=["ri"], help="Show information about a role")
    async def roleinfo(self, ctx, *, role: discord.Role):
        await ctx.send(embed=_e(f"🎭  {role.name}", [
            f"**`»`** **ID** — `{role.id}`",
            f"**`»`** **Color** — `{role.color}`",
            f"**`»`** **Created** — {discord.utils.format_dt(role.created_at,'D')}",
            f"**`»`** **Members** — `{len(role.members)}`",
            f"**`»`** **Hoisted** — {'Yes' if role.hoist else 'No'}",
            f"**`»`** **Mentionable** — {'Yes' if role.mentionable else 'No'}",
            f"**`»`** **Position** — `{role.position}`",
        ], color=role.color or ACCENT))

    @commands.command(name="invite", help="Get the bot's invite link")
    async def invite(self, ctx):
        perms = discord.Permissions(administrator=True)
        url = discord.utils.oauth_url(self.bot.user.id, permissions=perms)
        await ctx.send(embed=_e("🔗  Invite Kaal™", [
            f"**`»`** [Click here to invite {BOT_NAME} to your server!]({url})",
            f"-# Requires Administrator permission.",
        ], color=ACCENT))

async def setup(bot):
    await bot.add_cog(Utility(bot))
