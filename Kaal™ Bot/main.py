import discord
from discord.ext import commands
import os, asyncio, aiosqlite
from dotenv import load_dotenv
import platform

load_dotenv()

PREFIX    = os.getenv("PREFIX", ".")
TOKEN     = os.getenv("DISCORD_TOKEN")
DB_PATH   = "kaal.db"
BOT_NAME  = "Kaal™"
BOT_VER   = "8.0"   # ✅ FIXED (added version)

# ── Colors ─────────────────────────────────────────────────
C_MAIN    = 0x2B2D31
C_SUCCESS = 0x57F287
C_ERROR   = 0xED4245
C_WARN    = 0xFEE75C
C_INFO    = 0x5865F2
C_MOD     = 0xFF4757
C_ECO     = 0xF1C40F
C_FUN     = 0xA855F7
C_MUSIC   = 0x1DB954
C_LEVEL   = 0xF97316
C_TICKET  = 0x06B6D4
C_LOG     = 0x64748B
C_NUKE    = 0xFF0000
C_GOLD    = 0xF1C40F
ACCENT    = 0x7C3AED

# ── COLORS (cogs compatibility) ──
COLOR_PRIMARY = 0x5865F2
COLOR_LOG     = 0x2B2D31
COLOR_MUSIC   = 0x1DB954
COLOR_TICKET  = 0xF1C40F

FOOTER_TEXT = f"{BOT_NAME}  •  Your Ultimate Discord Bot"
_FOOT_ICON  = None

intents = discord.Intents.all()
bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)


# ═══════════════════════════════════════════════════════════
#   UNIVERSAL ZEON-STYLE EMBED BUILDER
#
#   Every embed in the bot uses one of these functions.
#   Style rules:
#     • title  = "emoji  Title"
#     • body   = blockquote lines  "> **`»`** key — value"
#     • small text = "-# note"
#     • thumbnail = bot avatar (top-right)
#     • footer = BOT_NAME • module name
# ═══════════════════════════════════════════════════════════

def _foot(module: str = "") -> str:
    return f"{BOT_NAME}  •  {module}" if module else FOOTER_TEXT

def _e(title: str, desc: str, color: int, module: str = "",
       thumbnail: str = None) -> discord.Embed:
    """Base embed — ZeoN dark style."""
    e = discord.Embed(title=title, description=desc, color=color)
    if thumbnail:
        e.set_thumbnail(url=thumbnail)
    e.set_footer(text=_foot(module), icon_url=_FOOT_ICON)
    return e

# ── Shorthand constructors ────────────────────────────────────────────────────

def ok(emoji: str, title: str, lines: list[str],
       module: str = "", thumb: str = None) -> discord.Embed:
    """Green success embed.  lines = list of body text rows."""
    body = "\n".join(f"> {l}" for l in lines)
    return _e(f"{emoji}  {title}", body, C_SUCCESS, module, thumb)

def err(title: str, reason: str, module: str = "") -> discord.Embed:
    """Red error embed."""
    return _e(
        f"❌  {title}",
        f"> **`»`** {reason}\n-# Use `{PREFIX}help` for command info.",
        C_ERROR, module
    )

def wrn(title: str, reason: str, module: str = "") -> discord.Embed:
    """Yellow warning embed."""
    return _e(f"⚠️  {title}", f"> **`»`** {reason}", C_WARN, module)

def inf(emoji: str, title: str, lines: list[str],
        module: str = "", thumb: str = None, color: int = C_INFO) -> discord.Embed:
    """Informational embed — custom color."""
    body = "\n".join(f"> {l}" for l in lines)
    return _e(f"{emoji}  {title}", body, color, module, thumb)

def make_embed(title="", description="", color=C_MAIN, **kwargs) -> discord.Embed:
    """Raw embed (used where full control needed)."""
    e = discord.Embed(title=title, description=description, color=color, **kwargs)
    e.set_footer(text=FOOTER_TEXT, icon_url=_FOOT_ICON)
    return e

# legacy aliases so old cog code still works during transition
def success(title, desc=""): return ok("✅", title, [desc] if desc else ["Done."])
def error(title, desc=""):   return err(title, desc or "An error occurred.")
def warn(title, desc=""):    return wrn(title, desc or "Warning.")
def info(title, desc=""):    return inf("ℹ️", title, [desc] if desc else [""])
def action_embed(*a, **k):   return make_embed()   # not used in v6

# ── DB ────────────────────────────────────────────────────────────────────────
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS economy(
                user_id INTEGER, guild_id INTEGER,
                wallet INTEGER DEFAULT 0, bank INTEGER DEFAULT 0,
                last_daily TEXT, last_work TEXT, last_rob TEXT,
                PRIMARY KEY(user_id,guild_id));
            CREATE TABLE IF NOT EXISTS levels(
                user_id INTEGER, guild_id INTEGER,
                xp INTEGER DEFAULT 0, level INTEGER DEFAULT 0, messages INTEGER DEFAULT 0,
                PRIMARY KEY(user_id,guild_id));
            CREATE TABLE IF NOT EXISTS guild_settings(
                guild_id INTEGER PRIMARY KEY,
                welcome_channel INTEGER, leave_channel INTEGER,
                welcome_msg TEXT DEFAULT 'Welcome {user} to **{server}**!',
                leave_msg TEXT DEFAULT '{user} has left **{server}**.',
                levelup_channel INTEGER, log_channel INTEGER,
                ticket_category INTEGER, ticket_log INTEGER);
            CREATE TABLE IF NOT EXISTS giveaways(
                message_id INTEGER PRIMARY KEY, channel_id INTEGER,
                guild_id INTEGER, host_id INTEGER, prize TEXT,
                winners INTEGER DEFAULT 1, ends_at TEXT, ended INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS warnings(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER, guild_id INTEGER, reason TEXT,
                mod_id INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS tickets(
                ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_id INTEGER, guild_id INTEGER, user_id INTEGER,
                status TEXT DEFAULT 'open', created_at TEXT);
            CREATE TABLE IF NOT EXISTS level_settings(
                guild_id         INTEGER PRIMARY KEY,
                enabled          INTEGER DEFAULT 1,
                xp_min           INTEGER DEFAULT 10,
                xp_max           INTEGER DEFAULT 25,
                xp_cooldown      INTEGER DEFAULT 60,
                double_xp        INTEGER DEFAULT 0,
                levelup_channel  INTEGER DEFAULT NULL,
                levelup_msg      TEXT DEFAULT '{user} leveled up to **Level {level}**! 🎉',
                stack_roles      INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS level_roles(
                guild_id  INTEGER,
                level     INTEGER,
                role_id   INTEGER,
                PRIMARY KEY(guild_id, level)
            );
            CREATE TABLE IF NOT EXISTS level_ignore(
                guild_id   INTEGER,
                channel_id INTEGER,
                PRIMARY KEY(guild_id, channel_id)
            );
            CREATE TABLE IF NOT EXISTS xp_multipliers(
                guild_id  INTEGER,
                role_id   INTEGER,
                mult      REAL DEFAULT 1.5,
                PRIMARY KEY(guild_id, role_id)
            );
        """)
        await db.commit()

# ── READY EVENT ────────────────────────────────────────────
@bot.event
async def on_ready():
    global _FOOT_ICON
    _FOOT_ICON = str(bot.user.display_avatar.url)

    await init_db()  # ✅ FIXED

    # ✅ safe member count
    total_members = sum(g.member_count or 0 for g in bot.guilds)

    # ✅ streaming status
    await bot.change_presence(
        status=discord.Status.online,
        activity=discord.Streaming(
            name=f"Kaal™ is dominating servers ⚡ | {PREFIX}help",
            url="https://twitch.tv/kaal"
        )
    )

    print(f"""
╔══════════════════════════════════════════════╗
║         {BOT_NAME} v{BOT_VER}  —  Online      ║
╠══════════════════════════════════════════════╣
║  User    : {str(bot.user):<34}║
║  ID      : {str(bot.user.id):<34}║
║  Servers : {str(len(bot.guilds)):<34}║
║  Members : {str(total_members):<34}║
║  Cogs    : {str(len(bot.cogs)):<34}║
║  Python  : {platform.python_version():<34}║
╚══════════════════════════════════════════════╝
""")


@bot.event
async def on_command_error(ctx, e):
    if isinstance(e, commands.CommandNotFound): return
    if isinstance(e, commands.MissingPermissions):
        return await ctx.send(embed=err("No Permission",
            "You don't have permission to use this command.", "System"))
    if isinstance(e, commands.MissingRequiredArgument):
        return await ctx.send(embed=wrn("Missing Argument",
            f"Usage: `{ctx.prefix}{ctx.command.name} {ctx.command.signature}`", "System"))
    if isinstance(e, commands.MemberNotFound):
        return await ctx.send(embed=err("Member Not Found",
            "Could not find that member. Try mentioning them.", "System"))
    if isinstance(e, commands.BotMissingPermissions):
        return await ctx.send(embed=err("Bot Missing Permissions",
            "I need more permissions for this action.", "System"))
    if isinstance(e, commands.BadArgument):
        return await ctx.send(embed=wrn("Invalid Input",
            f"Usage: `{ctx.prefix}{ctx.command.name} {ctx.command.signature}`", "System"))

async def load_cogs():
    for f in os.listdir("./cogs"):
        if f.endswith(".py"):
            try:
                await bot.load_extension(f"cogs.{f[:-3]}")
                print(f"  ✔  {f[:-3]}")
            except Exception as ex:
                print(f"  ✘  {f[:-3]}: {ex}")

async def main():
    async with bot:
        await load_cogs()
        await bot.start(TOKEN)

if __name__ == "__main__":
    asyncio.run(main())
