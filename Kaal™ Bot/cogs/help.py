"""
help.py — Kaal™
Exact ZeoN layout:
  • title / description / bullet prefix info
  • emoji » Category  (one per line)
  • Pro Tip
  • Links
  • -# Powered by footer
  • > Select Category  dropdown + Home / Invite / Support buttons
"""

import discord
from discord import app_commands
from discord.ext import commands
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import ACCENT, BOT_NAME, PREFIX

# ─────────────────────────────────────────────────────────────────────────────
#  ZeoN emoji  →  closest Unicode replacement
#  :anti_308:          → 🛡️   (shield / security)
#  :GirlOwners_361:    → 👑   (permit / owner)
#  :arrkiii_11053:     → ⚙️   (automod / cog)
#  :Mods_1641:         → 🔨   (moderation / hammer)
#  :Snap_9742:         → 🌐   (general / globe)
#  :sponsor_18110:     → 📝   (embed system / notepad)
#  :config_14386:      → 🔧   (utility / wrench)
#  :links_15056:       → 🔗   (automations / link)
#  :OxP_16908:         → 💬   (autoresponders / speech)
#  :welc_7862:         → 👋   (greetings / wave)
#  :music_8962:        → 🎵   (music / note)
#  :Partners_12142:    → 🎮   (fun / gamepad)
#  :Staffs_2197:       → 🎨   (customrole / palette)
#  :volumehigh_5313:   → 🔊   (voice commands / speaker-high)
#  :profile_6431:      → 🎫   (tickets / ticket)
#  :Voters_14336:      → 📋   (logging / clipboard)
#  :volumelow_3771:    → 🔉   (voice master / speaker-low)
#  :ping_4647:         → 🏓   (bot settings / ping)
#  :Founder_17319:     → 👑   (owner / crown)
#  :ne_9242:           → ✨   (sparkle)
#  :w__1450:           → 🌟   (star)
#  :link:              → 🔗
#  :space:             → (blank line)
# ─────────────────────────────────────────────────────────────────────────────

# ── Total command count (update freely) ──────────────────────────────────────
TOTAL_CMDS = 130

# ── Category rows — (emoji, label, id, color, desc, commands[]) ──────────────
CATEGORIES = [
    {
        "id": "security", "label": "Security", "emoji": "🛡️",
        "color": 0xFF6B6B,
        "desc": "AntiNuke & server protection system.",
        "commands": [
            (".antinuke",                     "Show antinuke panel"),
            (".antinuke enable",              "Enable antinuke"),
            (".antinuke disable",             "Disable antinuke"),
            (".antinuke logchannel <#ch>",    "Set alert channel"),
            (".antinuke whitelist <@user>",   "Whitelist a trusted user"),
            (".antinuke unwhitelist <@user>", "Remove from whitelist"),
        ],
    },
    {
        "id": "permit", "label": "Permit Commands", "emoji": "👑",
        "color": 0xF59E0B,
        "desc": "Permission & role-based command access.",
        "commands": [
            (".permitrole <@role> <cmd>",  "Permit a role to use a command"),
            (".unpermit <@role> <cmd>",    "Remove role permission"),
            (".permits",                   "List all permit rules"),
        ],
    },
    {
        "id": "automod", "label": "Automod", "emoji": "⚙️",
        "color": 0x6366F1,
        "desc": "Auto-moderation & spam protection.",
        "commands": [
            (".automod",                    "Show automod settings"),
            (".automod toggle",             "Enable / disable automod"),
            (".automod spam",               "Toggle anti-spam"),
            (".automod links",              "Toggle anti-links"),
            (".automod invites",            "Toggle anti-invites"),
            (".automod caps",               "Toggle anti-caps"),
            (".automod mentions",           "Toggle anti-mass-mentions"),
            (".automod spamcount <n>",      "Set spam threshold"),
            (".automod mentionlimit <n>",   "Set mention limit"),
            (".automod logchannel <#ch>",   "Set automod log channel"),
        ],
    },
    {
        "id": "moderation", "label": "Moderation", "emoji": "🔨",
        "color": 0xFF4757,
        "desc": "Keep your server safe and clean.",
        "commands": [
            (".ban <@user> [reason]",         "Ban a member"),
            (".kick <@user> [reason]",        "Kick a member"),
            (".mute <@user> [min] [reason]",  "Timeout a member"),
            (".unmute <@user>",               "Remove timeout"),
            (".warn <@user> <reason>",        "Warn a member via DM"),
            (".warnings [@user]",             "View member warnings"),
            (".clearwarns <@user>",           "Clear all warnings"),
            (".purge [amount]",               "Bulk delete messages"),
            (".slowmode [seconds]",           "Set channel slowmode"),
            (".lock [#channel]",              "Lock a channel"),
            (".unlock [#channel]",            "Unlock a channel"),
            (".unban <user_id>",              "Unban a user"),
            (".softban <@user> [reason]",     "Softban — clears messages"),
        ],
    },
    {
        "id": "general", "label": "General", "emoji": "🌐",
        "color": 0x3B82F6,
        "desc": "General & everyday commands.",
        "commands": [
            (".help [command]",  "Show this help menu"),
            (".ping",            "Check bot latency"),
            (".invite",          "Get bot invite link"),
            (".afk [reason]",    "Set yourself as AFK"),
        ],
    },
    {
        "id": "embed", "label": "Embed System", "emoji": "📝",
        "color": 0x8B5CF6,
        "desc": "Create & send custom embed messages.",
        "commands": [
            (".embed <title> | <desc>",       "Send a custom embed"),
            (".editembed <msg_id> <field>",   "Edit an existing embed"),
            (".embedcolor <msg_id> <color>",  "Change embed color"),
        ],
    },
    {
        "id": "utility", "label": "Utility", "emoji": "🔧",
        "color": 0x94A3B8,
        "desc": "Server & user information tools.",
        "commands": [
            (".serverinfo",        "Display server info"),
            (".userinfo [@user]",  "Display user info"),
            (".avatar [@user]",    "Show member avatar"),
            (".botinfo",           "About Kaal™"),
            (".uptime",            "Bot uptime"),
            (".channelinfo [#ch]", "Channel information"),
            (".roleinfo <role>",   "Role information"),
        ],
    },
    {
        "id": "automations", "label": "Automations", "emoji": "🔗",
        "color": 0x06B6D4,
        "desc": "Automated server actions & triggers.",
        "commands": [
            (".setwelcome <#ch>",      "Set welcome channel"),
            (".setleave <#ch>",        "Set leave channel"),
            (".setlevelchannel <#ch>", "Set level-up channel"),
            (".testwelcome",           "Preview welcome message"),
            (".testleave",             "Preview leave message"),
        ],
    },
    {
        "id": "autoresponders", "label": "Autoresponders", "emoji": "💬",
        "color": 0x10B981,
        "desc": "Custom trigger → response pairs.",
        "commands": [
            (".arcreate [type] | trigger | response", "Create auto-response"),
            (".arlist",              "List all auto-responses"),
            (".ardelete <id>",       "Delete an auto-response"),
            (".artoggle <id>",       "Enable / disable a response"),
            (".artest <message>",    "Test what triggers"),
        ],
    },
    {
        "id": "greetings", "label": "Greetings", "emoji": "👋",
        "color": 0xF59E0B,
        "desc": "Welcome & goodbye message system.",
        "commands": [
            (".setwelcome <#ch>",   "Set welcome channel"),
            (".setleave <#ch>",     "Set leave channel"),
            (".welcomemsg <msg>",   "Customize welcome text"),
            (".leavemsg <msg>",     "Customize leave text"),
            (".testwelcome",        "Preview welcome"),
            (".testleave",          "Preview leave"),
        ],
    },
    {
        "id": "music", "label": "Music", "emoji": "🎵",
        "color": 0x1DB954,
        "desc": "Play music in voice channels.",
        "commands": [
            (".play <song|url>",  "Play a song"),
            (".pause",            "Pause playback"),
            (".resume",           "Resume playback"),
            (".skip",             "Skip current song"),
            (".stop",             "Stop & clear queue"),
            (".queue",            "View the queue"),
            (".nowplaying",       "Current song info"),
            (".volume <1-100>",   "Set volume"),
            (".loop",             "Toggle loop"),
            (".shuffle",          "Shuffle the queue"),
            (".remove <pos>",     "Remove from queue"),
            (".join",             "Join voice channel"),
            (".leave",            "Leave voice channel"),
        ],
    },
    {
        "id": "fun", "label": "Fun Commands", "emoji": "🎮",
        "color": 0xA855F7,
        "desc": "Games, trivia & entertainment.",
        "commands": [
            (".8ball <question>",  "Ask the magic 8-ball"),
            (".roll [dice]",       "Roll dice  e.g. 2d6"),
            (".coinflip",          "Flip a coin"),
            (".rps <choice>",      "Rock Paper Scissors"),
            (".trivia",            "Random trivia question"),
            (".joke",              "Random joke"),
            (".meme",              "Random meme"),
            (".choose a | b | c",  "Choose between options"),
            (".wyr",               "Would you rather?"),
            (".roast <@user>",     "Roast someone"),
            (".hug / .slap / .pat","Anime actions"),
        ],
    },
    {
        "id": "customrole", "label": "CustomRole", "emoji": "🎨",
        "color": 0xEC4899,
        "desc": "Reaction & button role panels.",
        "commands": [
            (".rrpanel #ch Title | Desc | @role emoji", "Create role panel"),
            (".rradd <msg_id> <emoji> <@role>",         "Add reaction role"),
            (".rrremove <msg_id> <emoji>",              "Remove reaction role"),
            (".rrlist",                                  "List all reaction roles"),
        ],
    },
    {
        "id": "voice", "label": "Voice Commands", "emoji": "🔊",
        "color": 0x8B5CF6,
        "desc": "Voice channel controls.",
        "commands": [
            (".join",            "Join your voice channel"),
            (".leave",           "Leave voice channel"),
            (".volume <1-100>",  "Set playback volume"),
            (".loop",            "Toggle song loop"),
            (".shuffle",         "Shuffle queue"),
            (".nowplaying",      "Show current song"),
        ],
    },
    {
        "id": "tickets", "label": "Tickets", "emoji": "🎫",
        "color": 0x06B6D4,
        "desc": "Support ticket system.",
        "commands": [
            (".ticket",                "Open a support ticket"),
            (".close",                 "Close a ticket"),
            (".adduser <@user>",       "Add user to ticket"),
            (".removeuser <@user>",    "Remove user from ticket"),
            (".ticketsetup [#ch]",     "Send ticket panel"),
            (".ticketlog <#ch>",       "Set ticket log channel"),
        ],
    },
    {
        "id": "logging", "label": "Logging", "emoji": "📋",
        "color": 0x64748B,
        "desc": "Server activity logging.",
        "commands": [
            (".logs",                   "Logging control panel"),
            (".logs setchannel <#ch>",  "Set log channel"),
            (".logs joins",             "Toggle join logs"),
            (".logs leaves",            "Toggle leave logs"),
            (".logs bans",              "Toggle ban logs"),
            (".logs edits",             "Toggle message edit logs"),
            (".logs deletes",           "Toggle delete logs"),
            (".logs roles",             "Toggle role change logs"),
            (".logs voice",             "Toggle voice logs"),
        ],
    },
    {
        "id": "voicemaster", "label": "Voice Master", "emoji": "🔉",
        "color": 0x7C3AED,
        "desc": "Advanced voice channel management.",
        "commands": [
            (".vmsetup <#ch>",    "Setup voice master channel"),
            (".vmlimit <n>",      "Set user limit"),
            (".vmname <name>",    "Rename your VC"),
            (".vmlock",           "Lock your VC"),
            (".vmunlock",         "Unlock your VC"),
            (".vmkick <@user>",   "Kick user from VC"),
        ],
    },
    {
        "id": "botsettings", "label": "Bot Settings", "emoji": "🏓",
        "color": 0x475569,
        "desc": "Configure Kaal™ for your server.",
        "commands": [
            (".setlevelchannel <#ch>",  "Set level-up channel"),
            (".setwelcome <#ch>",       "Set welcome channel"),
            (".setleave <#ch>",         "Set leave channel"),
            (".ticketsetup",            "Setup ticket system"),
            (".antinuke enable",        "Enable antinuke"),
            (".automod toggle",         "Toggle automod"),
        ],
    },
    {
        "id": "owner", "label": "Owner", "emoji": "👑",
        "color": 0xF1C40F,
        "desc": "Bot owner only commands.",
        "commands": [
            (".reload <cog>",   "Reload a cog"),
            (".shutdown",       "Shutdown the bot"),
            (".announce <msg>", "Broadcast to all servers"),
            (".eval <code>",    "Evaluate Python code"),
            (".servers",        "List all servers"),
        ],
    },
]


# ─────────────────────────────────────────────────────────────────────────────
#  HOME EMBED  — exact ZeoN text / structure
# ─────────────────────────────────────────────────────────────────────────────
def build_home(bot_user: discord.ClientUser,
               guild: discord.Guild | None,
               prefix: str) -> discord.Embed:

    # ── Category list  (emoji » Label) ───────────────────────
    rows = "\n".join(
        f"> **{c['emoji']} `»` {c['label']}**"
        for c in CATEGORIES
    )

    desc = (
        f"A multipurpose useful bot to setup your dream community\n\n"
        f"- **My prefix for this server is** `{prefix}`\n"
        f"- **Type `{prefix}help` to get details**\n"
        f"- **Total commands:** `{TOTAL_CMDS}`\n\n"
        f"{rows}\n\n"
        f"** __ Pro Tip__**\n"
        f"Imagine with **{BOT_NAME}** AI ! ✨🌟\n\n"
        f"\n"
        f"🔗 __**Links**__\n"
        f"[Invite me](https://discord.com/oauth2/authorize?client_id=1485311843751952555&permissions=8&integration_type=0&scope=bot+applications.commands)"
        f" | [Support](https://discord.gg/TcQ3eEQTN3)"
        f" | [Vote](https://top.gg/bot/1485311843751952555)"
        f" | [Website](https://kaal.bot)\n"
        f"-# Powered By **{BOT_NAME}** Devs"
    )

    e = discord.Embed(
        title=f"Hey , I'm {BOT_NAME} ™",
        description=desc,
        color=0x2B2D31
    )
    e.set_thumbnail(url=bot_user.display_avatar.url)
    e.set_footer(
        text=f"{BOT_NAME}  •  Total Commands: {TOTAL_CMDS}",
        icon_url=bot_user.display_avatar.url
    )
    return e


# ─────────────────────────────────────────────────────────────────────────────
#  CATEGORY EMBED
# ─────────────────────────────────────────────────────────────────────────────
def build_category(cat: dict,
                   bot_user: discord.ClientUser,
                   prefix: str) -> discord.Embed:

    lines = "\n".join(
        f"> **`»`** `{cmd}` — {desc}"
        for cmd, desc in cat["commands"]
    )

    e = discord.Embed(
        title=f"{cat['emoji']}  {cat['label']}",
        description=(
            f"*{cat['desc']}*\n\n"
            f"{lines}\n\n"
            f"-# Use `{prefix}help <command>` for detailed usage."
        ),
        color=cat["color"]
    )
    e.set_thumbnail(url=bot_user.display_avatar.url)
    e.set_footer(
        text=f"{BOT_NAME}  •  {cat['label']}  •  {len(cat['commands'])} commands",
        icon_url=bot_user.display_avatar.url
    )
    return e


# ─────────────────────────────────────────────────────────────────────────────
#  UI COMPONENTS
# ─────────────────────────────────────────────────────────────────────────────
class CategorySelect(discord.ui.Select):
    def __init__(self, bot_user: discord.ClientUser, prefix: str):
        self._bot_user = bot_user
        self._prefix   = prefix
        options = [
            discord.SelectOption(
                label=c["label"],
                value=c["id"],
                emoji=c["emoji"],
                description=c["desc"][:50]
            )
            for c in CATEGORIES
        ]
        super().__init__(
            placeholder="⟩  Select Category",
            options=options,
            min_values=1, max_values=1,
            row=0
        )

    async def callback(self, interaction: discord.Interaction):
        cat = next((c for c in CATEGORIES if c["id"] == self.values[0]), None)
        if not cat:
            return await interaction.response.defer()
        await interaction.response.edit_message(
            embed=build_category(cat, self._bot_user, self._prefix),
            view=self.view
        )


class HelpView(discord.ui.View):
    def __init__(self, bot_user: discord.ClientUser,
                 prefix: str, author_id: int,
                 home_embed: discord.Embed):
        super().__init__(timeout=120)
        self._home   = home_embed
        self._author = author_id

        # Dropdown
        self.add_item(CategorySelect(bot_user, prefix))

        # ✅ Invite Button (FIXED)
        self.add_item(
            discord.ui.Button(
                label="📨  Invite",
                style=discord.ButtonStyle.link,
                url=f"https://discord.com/oauth2/authorize?client_id={bot_user.id}&scope=bot+applications.commands&permissions=8",
                row=1
            )
        )

        # ✅ Support Button (FIXED)
        self.add_item(
            discord.ui.Button(
                label="💬  Support",
                style=discord.ButtonStyle.link,
                url="https://discord.gg/kaal",
                row=1
            )
        )

    # ✅ Home button (works normally)
    @discord.ui.button(label="🏠  Home", style=discord.ButtonStyle.secondary, row=1)
    async def home_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(embed=self._home, view=self)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self._author:
            await interaction.response.send_message(
                "❌ This menu isn't yours. Run `.help` yourself.",
                ephemeral=True
            )
            return False
        return True

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True


# ─────────────────────────────────────────────────────────────────────────────
#  COG
# ─────────────────────────────────────────────────────────────────────────────
class Help(commands.Cog):
    """📖 Help"""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="help", aliases=["h", "cmds"],
                      help="Show the Kaal™ help menu")
    async def help_cmd(self, ctx: commands.Context, *, query: str = None):
        prefix = ctx.prefix

        if query:
            # ── exact command lookup ──────────────────────────
            cmd = self.bot.get_command(query)
            if cmd:
                e = discord.Embed(
                    title=f"📖  {prefix}{cmd.name}",
                    description=(
                        f"*{cmd.help or 'No description.'}*\n\n"
                        f"> **`»`** **Usage:** `{prefix}{cmd.name} {cmd.signature}`\n"
                        f"> **`»`** **Aliases:** "
                        f"{', '.join(f'`{a}`' for a in cmd.aliases) or 'None'}\n"
                        f"> **`»`** **Module:** {cmd.cog_name or 'Unknown'}\n\n"
                        f"-# Use `{prefix}help` to see all commands."
                    ),
                    color=ACCENT
                )
                e.set_thumbnail(url=self.bot.user.display_avatar.url)
                e.set_footer(
                    text=f"{BOT_NAME}  •  {prefix}help for full menu",
                    icon_url=self.bot.user.display_avatar.url
                )
                return await ctx.send(embed=e)

            # ── category lookup ───────────────────────────────
            cat = next(
                (c for c in CATEGORIES
                 if c["id"].lower() == query.lower()
                 or c["label"].lower() == query.lower()),
                None
            )
            if cat:
                return await ctx.send(
                    embed=build_category(cat, self.bot.user, prefix)
                )

            e = discord.Embed(
                description=(
                    f"### ❌  Not Found\n"
                    f"No command or category called `{query}`.\n\n"
                    f"-# Use `{prefix}help` to see all commands."
                ),
                color=0xED4245
            )
            e.set_footer(text=f"{BOT_NAME}  •  {prefix}help for full menu",
                         icon_url=self.bot.user.display_avatar.url)
            return await ctx.send(embed=e)

        # ── main menu ─────────────────────────────────────────
        home = build_home(self.bot.user, ctx.guild, prefix)
        view = HelpView(self.bot.user, prefix, ctx.author.id, home)
        await ctx.send(embed=home, view=view)

    @app_commands.command(name="help", description="Show the Kaal™ help menu")
    async def slash_help(self, interaction: discord.Interaction):
        prefix = self.bot.command_prefix
        home   = build_home(self.bot.user, interaction.guild, prefix)
        view   = HelpView(self.bot.user, prefix, interaction.user.id, home)
        await interaction.response.send_message(embed=home, view=view)


async def setup(bot: commands.Bot):
    await bot.add_cog(Help(bot))
