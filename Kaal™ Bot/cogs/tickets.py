import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite
from datetime import datetime, timezone
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import success, error, info, warn, make_embed, action_embed, DB_PATH, FOOTER_TEXT, COLOR_PRIMARY, COLOR_TICKET, ACCENT



def _ze(title, lines, color=0x2B2D31, thumb=None):
    from main import _FOOT_ICON, BOT_NAME, FOOTER_TEXT
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=FOOTER_TEXT, icon_url=_FOOT_ICON)
    return e

class TicketView(discord.ui.View):
    """Persistent view with Close button inside a ticket."""
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🔒  Close Ticket", style=discord.ButtonStyle.danger,
                       custom_id="ticket:close")
    async def close_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        channel = interaction.channel
        if not channel.name.startswith("ticket-"):
            return await interaction.response.send_message("This is not a ticket channel.", ephemeral=True)

        await interaction.response.send_message(embed=make_embed("🔒  Closing Ticket",
            "This ticket will be closed in 5 seconds..."))

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE tickets SET status='closed' WHERE channel_id=?", (channel.id,))
            await db.commit()

        import asyncio
        await asyncio.sleep(5)
        await channel.delete(reason=f"Ticket closed by {interaction.user}")


class OpenTicketView(discord.ui.View):
    """Persistent view in the ticket panel to open a ticket."""
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🎫  Open a Ticket", style=discord.ButtonStyle.primary,
                       custom_id="ticket:open")
    async def open_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        user  = interaction.user

        # Check if user already has an open ticket
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT channel_id FROM tickets WHERE guild_id=? AND user_id=? AND status='open'",
                    (guild.id, user.id)) as cur:
                row = await cur.fetchone()
        if row:
            ch = guild.get_channel(row[0])
            if ch:
                return await interaction.response.send_message(
                    embed=_ze("❌  Already Open", [f"**`»`** You already have a ticket open: {ch.mention}"], color=0xED4245),
                    ephemeral=True)

        # Get category
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT ticket_category FROM guild_settings WHERE guild_id=?", (guild.id,)) as cur:
                cfg = await cur.fetchone()

        category = None
        if cfg and cfg[0]:
            category = guild.get_channel(cfg[0])

        # Create channel
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
        }
        # Add staff roles (anyone with manage_guild)
        for role in guild.roles:
            if role.permissions.manage_guild:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        channel_name = f"ticket-{user.name.lower().replace(' ', '-')}"
        try:
            ch = await guild.create_text_channel(
                channel_name, overwrites=overwrites,
                category=category, reason="Support Ticket")
        except discord.Forbidden:
            return await interaction.response.send_message(
                embed=_ze("❌  Permission Error", [f"**`»`** I can't create channels. Check my permissions."], color=0xED4245),
                ephemeral=True)

        now = datetime.now(timezone.utc)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO tickets (channel_id, guild_id, user_id, created_at) VALUES (?,?,?,?)",
                    (ch.id, guild.id, user.id, now.isoformat()))
            await db.commit()

        e = discord.Embed(
            title="🎫  Support Ticket",
            description=(
                f"Welcome {user.mention}!\n\n"
                "Please describe your issue in detail and a staff member will assist you soon.\n\n"
                "**Click the button below to close this ticket.**"
            ),
            color=COLOR_PRIMARY)
        e.set_footer(text=FOOTER_TEXT)
        view = TicketView()
        await ch.send(content=user.mention, embed=e, view=view)

        await interaction.response.send_message(
            embed=_ze("✅  Ticket Created", [f"**`»`** Your ticket is open: {ch.mention}"], color=0x57F287),
            ephemeral=True)

        # Log
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT ticket_log FROM guild_settings WHERE guild_id=?", (guild.id,)) as cur:
                log_cfg = await cur.fetchone()
        if log_cfg and log_cfg[0]:
            log_ch = guild.get_channel(log_cfg[0])
            if log_ch:
                le = discord.Embed(title="🎫  Ticket Opened", color=0x3498DB)
                le.add_field(name="User", value=user.mention)
                le.add_field(name="Channel", value=ch.mention)
                le.add_field(name="Time", value=discord.utils.format_dt(now))
                le.set_footer(text=FOOTER_TEXT)
                await log_ch.send(embed=le)


class Tickets(commands.Cog):
    """🎫 Tickets"""

    def __init__(self, bot):
        self.bot = bot
        bot.add_view(TicketView())
        bot.add_view(OpenTicketView())

    # ── TICKET ────────────────────────────────────────────────────────────────
    @commands.command(name="ticket", help="Open a support ticket")
    async def ticket(self, ctx):
        """Opens a support ticket via command."""
        view = OpenTicketView()
        # Simulate button click by calling directly
        class FakeInteraction:
            pass

        # Just create directly
        guild = ctx.guild
        user  = ctx.author

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT channel_id FROM tickets WHERE guild_id=? AND user_id=? AND status='open'",
                    (guild.id, user.id)) as cur:
                row = await cur.fetchone()
        if row:
            ch = guild.get_channel(row[0])
            if ch:
                return await ctx.send(embed=_ze("❌  Already Open", [f"**`»`** You already have a ticket: {ch.mention}"], color=0xED4245))

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT ticket_category FROM guild_settings WHERE guild_id=?", (guild.id,)) as cur:
                cfg = await cur.fetchone()

        category = guild.get_channel(cfg[0]) if cfg and cfg[0] else None
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
        }
        for role in guild.roles:
            if role.permissions.manage_guild:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        ch = await guild.create_text_channel(
            f"ticket-{user.name.lower()}", overwrites=overwrites, category=category)

        now = datetime.now(timezone.utc)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO tickets (channel_id, guild_id, user_id, created_at) VALUES (?,?,?,?)",
                    (ch.id, guild.id, user.id, now.isoformat()))
            await db.commit()

        e = discord.Embed(title="🎫  Support Ticket",
            description=f"Welcome {user.mention}! Please describe your issue.\n\nClick below to close.",
            color=COLOR_PRIMARY)
        e.set_footer(text=FOOTER_TEXT)
        await ch.send(content=user.mention, embed=e, view=TicketView())
        await ctx.send(embed=_ze("✅  Ticket Created", [f"**`»`** Your ticket: {ch.mention}"], color=0x57F287))

    # ── CLOSE ─────────────────────────────────────────────────────────────────
    @commands.command(name="close", help="Close a ticket channel")
    async def close(self, ctx):
        if not ctx.channel.name.startswith("ticket-"):
            return await ctx.send(embed=_ze("❌  Not a Ticket", [f"**`»`** Run this inside a ticket channel."], color=0xED4245))
        await ctx.send(embed=make_embed("🔒  Closing...", "Ticket will be deleted in 5 seconds."))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE tickets SET status='closed' WHERE channel_id=?", (ctx.channel.id,))
            await db.commit()
        import asyncio
        await asyncio.sleep(5)
        await ctx.channel.delete(reason=f"Closed by {ctx.author}")

    # ── ADDUSER ───────────────────────────────────────────────────────────────
    @commands.command(name="adduser", help="Add a member to the ticket")
    @commands.has_permissions(manage_channels=True)
    async def adduser(self, ctx, member: discord.Member):
        if not ctx.channel.name.startswith("ticket-"):
            return await ctx.send(embed=_ze("❌  Not a Ticket", [f"**`»`** Use inside a ticket."], color=0xED4245))
        await ctx.channel.set_permissions(member, view_channel=True, send_messages=True)
        await ctx.send(embed=_ze("✅  User Added", [f"**`»`** {member.mention} added to the ticket."], color=0x57F287))

    # ── REMOVEUSER ────────────────────────────────────────────────────────────
    @commands.command(name="removeuser", help="Remove a member from the ticket")
    @commands.has_permissions(manage_channels=True)
    async def removeuser(self, ctx, member: discord.Member):
        if not ctx.channel.name.startswith("ticket-"):
            return await ctx.send(embed=_ze("❌  Not a Ticket", [f"**`»`** Use inside a ticket."], color=0xED4245))
        await ctx.channel.set_permissions(member, overwrite=None)
        await ctx.send(embed=_ze("✅  User Removed", [f"**`»`** {member.mention} removed from the ticket."], color=0x57F287))

    # ── TICKETSETUP ───────────────────────────────────────────────────────────
    @commands.command(name="ticketsetup", help="Send a ticket panel to a channel")
    @commands.has_permissions(manage_guild=True)
    async def ticketsetup(self, ctx, channel: discord.TextChannel = None, category: discord.CategoryChannel = None):
        channel = channel or ctx.channel
        if category:
            async with aiosqlite.connect(DB_PATH) as db:
                await db.execute(
                    "INSERT INTO guild_settings(guild_id, ticket_category) VALUES(?,?) "
                    "ON CONFLICT(guild_id) DO UPDATE SET ticket_category=?",
                        (ctx.guild.id, category.id, category.id))
                await db.commit()

        e = discord.Embed(
            title="🎫  Support Center",
            description=(
                "Need help? Our support team is here for you!\n\n"
                "Click the button below to open a private support ticket.\n"
                "A staff member will assist you as soon as possible."
            ),
            color=COLOR_PRIMARY)
        e.set_footer(text=FOOTER_TEXT)
        await channel.send(embed=e, view=OpenTicketView())
        await ctx.send(embed=_ze("✅  Panel Sent", [f"**`»`** Ticket panel sent to {channel.mention}."], color=0x57F287))

    # ── TICKETLOG ─────────────────────────────────────────────────────────────
    @commands.command(name="ticketlog", help="Set ticket log channel")
    @commands.has_permissions(manage_guild=True)
    async def ticketlog(self, ctx, channel: discord.TextChannel):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO guild_settings(guild_id, ticket_log) VALUES(?,?) "
                "ON CONFLICT(guild_id) DO UPDATE SET ticket_log=?",
                    (ctx.guild.id, channel.id, channel.id))
            await db.commit()
        await ctx.send(embed=_ze("✅  Ticket Log Set", [f"**`»`** Ticket logs will go to {channel.mention}."], color=0x57F287))


async def setup(bot):
    await bot.add_cog(Tickets(bot))
