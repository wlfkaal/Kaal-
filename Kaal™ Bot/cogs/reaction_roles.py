import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite, json
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import success, error, info, warn, make_embed, action_embed, DB_PATH, FOOTER_TEXT, COLOR_PRIMARY, ACCENT


async def ensure_rr_table():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS reaction_roles (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id   INTEGER,
                channel_id INTEGER,
                message_id INTEGER,
                emoji      TEXT,
                role_id    INTEGER
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS rr_panels (
                message_id  INTEGER PRIMARY KEY,
                guild_id    INTEGER,
                channel_id  INTEGER,
                title       TEXT,
                description TEXT
            )
        """)
        await db.commit()



def _ze(title, lines, color=0x2B2D31, thumb=None):
    from main import _FOOT_ICON, BOT_NAME, FOOTER_TEXT
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=FOOTER_TEXT, icon_url=_FOOT_ICON)
    return e

class RoleButton(discord.ui.Button):
    def __init__(self, role: discord.Role, emoji: str = None):
        super().__init__(
            label=role.name,
            emoji=emoji or None,
            style=discord.ButtonStyle.secondary,
            custom_id=f"rr:{role.id}"
        )
        self.role_id = role.id

    async def callback(self, interaction: discord.Interaction):
        role = interaction.guild.get_role(self.role_id)
        if not role:
            return await interaction.response.send_message(
                "❌ Role not found.", ephemeral=True)
        if role in interaction.user.roles:
            await interaction.user.remove_roles(role)
            await interaction.response.send_message(
                f"✅ Removed **{role.name}** from you.", ephemeral=True)
        else:
            await interaction.user.add_roles(role)
            await interaction.response.send_message(
                f"✅ Gave you **{role.name}**!", ephemeral=True)


class RRPanelView(discord.ui.View):
    def __init__(self, roles: list[tuple[discord.Role, str]]):
        super().__init__(timeout=None)
        for role, emoji in roles:
            self.add_item(RoleButton(role, emoji))


class ReactionRoles(commands.Cog):
    """🎭 Reaction Roles"""

    def __init__(self, bot):
        self.bot = bot
        bot.loop.create_task(self._restore_views())

    async def _restore_views(self):
        await self.bot.wait_until_ready()
        await ensure_rr_table()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT message_id, guild_id, channel_id FROM rr_panels") as cur:
                panels = await cur.fetchall()

        for msg_id, gid, cid in panels:
            guild = self.bot.get_guild(gid)
            if not guild:
                continue
            async with aiosqlite.connect(DB_PATH) as db:
                async with db.execute(
                    "SELECT role_id, emoji FROM reaction_roles WHERE message_id=? AND guild_id=?",
                        (msg_id, gid)) as cur:
                    rows = await cur.fetchall()
            roles = []
            for rid, emoji in rows:
                role = guild.get_role(rid)
                if role:
                    roles.append((role, emoji))
            if roles:
                self.bot.add_view(RRPanelView(roles), message_id=msg_id)

    # ── Emoji reaction listener ────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.user_id == self.bot.user.id:
            return
        await self._handle_reaction(payload, add=True)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent):
        if payload.user_id == self.bot.user.id:
            return
        await self._handle_reaction(payload, add=False)

    async def _handle_reaction(self, payload, add: bool):
        await ensure_rr_table()
        emoji_str = str(payload.emoji)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT role_id FROM reaction_roles WHERE message_id=? AND guild_id=? AND emoji=?",
                    (payload.message_id, payload.guild_id, emoji_str)) as cur:
                row = await cur.fetchone()
        if not row:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        role   = guild.get_role(row[0])
        member = guild.get_member(payload.user_id)
        if not role or not member:
            return
        try:
            if add:
                await member.add_roles(role, reason="Reaction Role")
            else:
                await member.remove_roles(role, reason="Reaction Role removed")
        except:
            pass

    # ── RRPANEL ───────────────────────────────────────────────────────────────
    @commands.command(name="rrpanel", help="Create a button-based role panel: .rrpanel #channel Title | Desc | @role1 emoji1 | @role2 emoji2")
    @commands.has_permissions(manage_roles=True)
    async def rrpanel(self, ctx, channel: discord.TextChannel, *, args: str):
        await ensure_rr_table()
        parts = [p.strip() for p in args.split("|")]
        if len(parts) < 3:
            return await ctx.send(embed=_ze("❌  Invalid Format", [f"**`»`** Usage: `.rrpanel #channel Title | Description | @role1 🎮 | @role2 🎨`"], color=0xED4245))

        title = parts[0]
        desc  = parts[1]
        role_parts = parts[2:]

        roles = []
        for rp in role_parts:
            rp = rp.strip()
            tokens = rp.split()
            if not tokens:
                continue
            # Last token is emoji if it's not a mention
            if len(tokens) >= 2 and not tokens[-1].startswith("<@&"):
                emoji = tokens[-1]
                role_str = " ".join(tokens[:-1])
            else:
                emoji = None
                role_str = rp

            try:
                role = await commands.RoleConverter().convert(ctx, role_str)
                roles.append((role, emoji))
            except:
                pass

        if not roles:
            return await ctx.send(embed=_ze("❌  No Valid Roles", [f"**`»`** Could not parse any roles."], color=0xED4245))

        e = discord.Embed(title=f"🎭  {title}", description=desc, color=COLOR_PRIMARY)
        lines = [f"{emoji or '•'} **{role.name}**" for role, emoji in roles]
        e.add_field(name="Available Roles", value="\n".join(lines), inline=False)
        e.set_footer(text=f"Click a button to get/remove a role! | {FOOTER_TEXT}")

        view = RRPanelView(roles)
        msg  = await channel.send(embed=e, view=view)

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR REPLACE INTO rr_panels VALUES(?,?,?,?,?)",
                    (msg.id, ctx.guild.id, channel.id, title, desc))
            for role, emoji in roles:
                await db.execute(
                    "INSERT INTO reaction_roles(guild_id, channel_id, message_id, emoji, role_id) "
                    "VALUES(?,?,?,?,?)",
                        (ctx.guild.id, channel.id, msg.id, emoji or "", role.id))
            await db.commit()

        await ctx.send(embed=_ze("✅  Panel Created", [f"**`»`** Reaction role panel created in {channel.mention} with **{len(roles)}** roles."], color=0x57F287))

    # ── RRADD (emoji-based) ───────────────────────────────────────────────────
    @commands.command(name="rradd",
                      help="Add reaction role to a message: .rradd <message_id> <emoji> <@role>")
    @commands.has_permissions(manage_roles=True)
    async def rradd(self, ctx, message_id: int, emoji: str, role: discord.Role):
        await ensure_rr_table()
        try:
            msg = await ctx.channel.fetch_message(message_id)
        except:
            return await ctx.send(embed=_ze("❌  Not Found", [f"**`»`** Message not found in this channel."], color=0xED4245))
        await msg.add_reaction(emoji)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO reaction_roles(guild_id, channel_id, message_id, emoji, role_id) "
                "VALUES(?,?,?,?,?)",
                    (ctx.guild.id, ctx.channel.id, message_id, emoji, role.id))
            await db.commit()
        await ctx.send(embed=_ze("✅  Reaction Role Added", [f"**`»`** React with {emoji} on that message to get **{role.name}**."], color=0x57F287))

    # ── RRREMOVE ──────────────────────────────────────────────────────────────
    @commands.command(name="rrremove",
                      help="Remove a reaction role: .rrremove <message_id> <emoji>")
    @commands.has_permissions(manage_roles=True)
    async def rrremove(self, ctx, message_id: int, emoji: str):
        await ensure_rr_table()
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "DELETE FROM reaction_roles WHERE message_id=? AND guild_id=? AND emoji=?",
                    (message_id, ctx.guild.id, emoji))
            await db.commit()
        await ctx.send(embed=_ze("✅  Reaction Role Removed", [f"**`»`** Removed reaction role for {emoji} from message `{message_id}`."], color=0x57F287))

    # ── RRLIST ────────────────────────────────────────────────────────────────
    @commands.command(name="rrlist", help="List all reaction roles in this server")
    async def rrlist(self, ctx):
        await ensure_rr_table()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT message_id, emoji, role_id FROM reaction_roles WHERE guild_id=?",
                    (ctx.guild.id,)) as cur:
                rows = await cur.fetchall()
        if not rows:
            return await ctx.send(embed=_ze("ℹ️  No Reaction Roles", [f"**`»`** None set up yet."], color=0x5865F2))
        lines = []
        for mid, emoji, rid in rows:
            role = ctx.guild.get_role(rid)
            lines.append(f"Msg `{mid}` • {emoji} → **{role.name if role else rid}**")
        await ctx.send(embed=make_embed("🎭  Reaction Roles", "\n".join(lines)))


async def setup(bot):
    await bot.add_cog(ReactionRoles(bot))
