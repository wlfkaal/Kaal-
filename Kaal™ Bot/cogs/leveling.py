"""
leveling.py — Kaal™
════════════════════════════════════════════════════════════════════════════════
Full leveling system with:
  • XP per message  (configurable min/max + cooldown)
  • Message counter (every message, no cooldown)
  • Level-up notifications  (custom message + channel)
  • Level Roles  (auto-assign role when member hits a level)
  • Role Stacking  (keep old level roles or remove them)
  • XP Multipliers  (specific roles earn bonus XP)
  • Double XP mode  (server-wide toggle for events)
  • Ignored channels  (no XP earned in those channels)
  • Rank card  (progress bar, rank#, msgs, total XP, next level)
  • Leaderboard  (top 10 by XP with medals)
  • Admin tools: givexp, takexp, resetxp, resetall, setlevelchannel
  • Toggle leveling on/off per server
════════════════════════════════════════════════════════════════════════════════
"""

import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite
import random
import time
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import err, wrn, _FOOT_ICON, BOT_NAME, DB_PATH, C_LEVEL, C_INFO, ACCENT

MOD = "Leveling"

# ── XP formula ────────────────────────────────────────────────────────────────
def xp_for_level(level: int) -> int:
    """XP needed to reach `level` from `level-1`."""
    return int(100 * (level ** 1.5))

def total_xp_for_level(level: int) -> int:
    """Cumulative XP needed to reach this level from 0."""
    return sum(xp_for_level(l) for l in range(1, level + 1))

def level_from_xp(total_xp: int) -> int:
    level = 0
    xp = total_xp
    while True:
        needed = xp_for_level(level + 1)
        if xp < needed:
            break
        xp -= needed
        level += 1
    return level

def xp_progress(total_xp: int) -> tuple[int, int, int]:
    """Returns (current_level, xp_into_level, xp_needed_for_next)."""
    level = level_from_xp(total_xp)
    used  = total_xp - total_xp_for_level(level)
    needed = xp_for_level(level + 1)
    return level, max(0, used), needed

def progress_bar(used: int, needed: int, length: int = 20) -> str:
    pct    = used / needed if needed else 0
    filled = int(length * pct)
    return "█" * filled + "░" * (length - filled)

# ── DB helpers ─────────────────────────────────────────────────────────────────

async def _ensure_tables():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS level_settings(
                guild_id        INTEGER PRIMARY KEY,
                enabled         INTEGER DEFAULT 1,
                xp_min          INTEGER DEFAULT 10,
                xp_max          INTEGER DEFAULT 25,
                xp_cooldown     INTEGER DEFAULT 60,
                double_xp       INTEGER DEFAULT 0,
                levelup_channel INTEGER DEFAULT NULL,
                levelup_msg     TEXT DEFAULT '{user} just leveled up to **Level {level}**! 🎉',
                stack_roles     INTEGER DEFAULT 0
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

async def _get_settings(guild_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT * FROM level_settings WHERE guild_id=?", (guild_id,)
        ) as cur:
            row = await cur.fetchone()
    if not row:
        return {
            "enabled": 1, "xp_min": 10, "xp_max": 25,
            "xp_cooldown": 60, "double_xp": 0,
            "levelup_channel": None,
            "levelup_msg": "{user} just leveled up to **Level {level}**! 🎉",
            "stack_roles": 0,
        }
    cols = ["guild_id","enabled","xp_min","xp_max","xp_cooldown",
            "double_xp","levelup_channel","levelup_msg","stack_roles"]
    return dict(zip(cols, row))

async def _save_setting(guild_id: int, key: str, value):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"INSERT INTO level_settings(guild_id, {key}) VALUES(?,?) "
            f"ON CONFLICT(guild_id) DO UPDATE SET {key}=?",
            (guild_id, value, value)
        )
        await db.commit()

async def _get_member_data(user_id: int, guild_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT xp, level, messages FROM levels WHERE user_id=? AND guild_id=?",
            (user_id, guild_id)
        ) as cur:
            row = await cur.fetchone()
    return row if row else (0, 0, 0)

async def _add_xp(user_id: int, guild_id: int, amount: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO levels(user_id,guild_id,xp,level,messages) VALUES(?,?,?,0,0) "
            "ON CONFLICT(user_id,guild_id) DO UPDATE SET xp=xp+?",
            (user_id, guild_id, amount, amount)
        )
        await db.commit()

async def _add_message(user_id: int, guild_id: int):
    """Increment message count — no cooldown, every message."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO levels(user_id,guild_id,xp,level,messages) VALUES(?,?,0,0,1) "
            "ON CONFLICT(user_id,guild_id) DO UPDATE SET messages=messages+1",
            (user_id, guild_id)
        )
        await db.commit()

async def _set_level(user_id: int, guild_id: int, level: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE levels SET level=? WHERE user_id=? AND guild_id=?",
            (level, user_id, guild_id)
        )
        await db.commit()

async def _get_rank(user_id: int, guild_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT COUNT(*)+1 FROM levels WHERE guild_id=? AND xp > "
            "(SELECT COALESCE(xp,0) FROM levels WHERE user_id=? AND guild_id=?)",
            (guild_id, user_id, guild_id)
        ) as cur:
            row = await cur.fetchone()
    return row[0] if row else 1

async def _get_ignored(guild_id: int) -> set:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT channel_id FROM level_ignore WHERE guild_id=?", (guild_id,)
        ) as cur:
            rows = await cur.fetchall()
    return {r[0] for r in rows}

async def _get_multiplier(guild_id: int, role_ids: list[int]) -> float:
    if not role_ids:
        return 1.0
    async with aiosqlite.connect(DB_PATH) as db:
        placeholders = ",".join("?" * len(role_ids))
        async with db.execute(
            f"SELECT MAX(mult) FROM xp_multipliers WHERE guild_id=? AND role_id IN ({placeholders})",
            [guild_id] + role_ids
        ) as cur:
            row = await cur.fetchone()
    return row[0] if row and row[0] else 1.0

async def _get_level_roles(guild_id: int) -> list[tuple[int, int]]:
    """Returns [(level, role_id), ...] sorted by level."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT level, role_id FROM level_roles WHERE guild_id=? ORDER BY level ASC",
            (guild_id,)
        ) as cur:
            return await cur.fetchall()

async def _assign_level_roles(member: discord.Member, new_level: int, stack: bool):
    """Give the right level role(s) to a member."""
    all_level_roles = await _get_level_roles(member.guild.id)
    if not all_level_roles:
        return

    # roles the member should now have
    earned = [(lvl, rid) for lvl, rid in all_level_roles if lvl <= new_level]
    if not earned:
        return

    if stack:
        # give all earned roles
        for _, rid in earned:
            role = member.guild.get_role(rid)
            if role and role not in member.roles:
                try:
                    await member.add_roles(role, reason=f"Level {new_level} reward")
                except:
                    pass
    else:
        # give only the highest earned role, remove older level roles
        highest_lvl, highest_rid = earned[-1]
        all_role_ids = {rid for _, rid in all_level_roles}
        for rid in all_role_ids:
            role = member.guild.get_role(rid)
            if role and role in member.roles and rid != highest_rid:
                try:
                    await member.remove_roles(role, reason="Level role replaced")
                except:
                    pass
        highest_role = member.guild.get_role(highest_rid)
        if highest_role and highest_role not in member.roles:
            try:
                await member.add_roles(highest_role, reason=f"Level {new_level} reward")
            except:
                pass

# ── Embed builder ─────────────────────────────────────────────────────────────

def _e(title: str, lines: list[str], color: int = C_LEVEL, thumb: str = None) -> discord.Embed:
    e = discord.Embed(
        title=title,
        description="\n".join(f"> {l}" for l in lines),
        color=color
    )
    if thumb:
        e.set_thumbnail(url=thumb)
    e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
    return e


# ══════════════════════════════════════════════════════════════════════════════
#  COG
# ══════════════════════════════════════════════════════════════════════════════

class Leveling(commands.Cog):
    """⭐ Leveling"""

    def __init__(self, bot: commands.Bot):
        self.bot   = bot
        # XP cooldown: {(user_id, guild_id): last_xp_timestamp}
        self._xp_cd: dict[tuple, float] = {}
        bot.loop.create_task(self._init())

    async def _init(self):
        await self.bot.wait_until_ready()
        await _ensure_tables()

    # ── on_message ────────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        if message.content.startswith(self.bot.command_prefix):
            return

        uid = message.author.id
        gid = message.guild.id

        # Always count the message
        await _add_message(uid, gid)

        # Check leveling enabled
        cfg = await _get_settings(gid)
        if not cfg["enabled"]:
            return

        # Ignored channel?
        ignored = await _get_ignored(gid)
        if message.channel.id in ignored:
            return

        # XP cooldown
        now = time.time()
        cooldown = cfg["xp_cooldown"]
        key = (uid, gid)
        if now - self._xp_cd.get(key, 0) < cooldown:
            return
        self._xp_cd[key] = now

        # XP amount
        xp_gain = random.randint(cfg["xp_min"], cfg["xp_max"])

        # Double XP toggle
        if cfg["double_xp"]:
            xp_gain *= 2

        # Role multiplier
        role_ids = [r.id for r in message.author.roles]
        mult = await _get_multiplier(gid, role_ids)
        xp_gain = int(xp_gain * mult)

        # Add XP
        await _add_xp(uid, gid, xp_gain)

        # Check level up
        xp_now, old_level, msgs_now = await _get_member_data(uid, gid)
        new_level = level_from_xp(xp_now)

        if new_level > old_level:
            await _set_level(uid, gid, new_level)

            # Assign level roles
            stack = bool(cfg["stack_roles"])
            await _assign_level_roles(message.author, new_level, stack)

            # Level-up message
            lvl_ch = message.channel
            if cfg["levelup_channel"]:
                ch2 = message.guild.get_channel(cfg["levelup_channel"])
                if ch2:
                    lvl_ch = ch2

            msg_template = cfg["levelup_msg"]
            formatted = (msg_template
                         .replace("{user}", message.author.mention)
                         .replace("{level}", str(new_level))
                         .replace("{username}", message.author.display_name)
                         .replace("{server}", message.guild.name))

            # Check if there's a level role reward
            level_roles = await _get_level_roles(gid)
            role_reward = next((r for lvl, r in level_roles if lvl == new_level), None)
            reward_line = ""
            if role_reward:
                role = message.guild.get_role(role_reward)
                if role:
                    reward_line = f"\n> **`»`** **Role Reward** — {role.mention} 🎁"

            e = discord.Embed(
                title="⭐  Level Up!",
                description=(
                    f"> **`»`** **User** — {message.author.mention}\n"
                    f"> **`»`** **New Level** — `{new_level}`\n"
                    f"> **`»`** **Total XP** — `{xp_now:,}`\n"
                    f"> **`»`** **Messages** — `{msgs_now:,}`\n"
                    f"{reward_line}\n"
                    f"-# {formatted}"
                ),
                color=C_LEVEL
            )
            e.set_thumbnail(url=message.author.display_avatar.url)
            e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)

            try:
                await lvl_ch.send(embed=e)
            except:
                pass

    # ── RANK ──────────────────────────────────────────────────────────────────
    @commands.command(name="rank", aliases=["level", "xp", "profile"],
                      help="View your rank card")
    async def rank(self, ctx, member: discord.Member = None):
        m = member or ctx.author
        total_xp, _, msgs = await _get_member_data(m.id, ctx.guild.id)
        rank_pos = await _get_rank(m.id, ctx.guild.id)
        lvl, used, needed = xp_progress(total_xp)
        bar = progress_bar(used, needed, 18)
        pct = round(used / needed * 100 if needed else 0, 1)

        # Next level role?
        level_roles = await _get_level_roles(ctx.guild.id)
        next_role_info = ""
        for req_lvl, rid in sorted(level_roles):
            if req_lvl > lvl:
                role = ctx.guild.get_role(rid)
                if role:
                    next_role_info = f"**`»`** **Next Role** — {role.mention} at Level `{req_lvl}`"
                break

        lines = [
            f"**`»`** **Server Rank** — `#{rank_pos}`",
            f"**`»`** **Level** — `{lvl}`",
            f"**`»`** **Total Messages** — `{msgs:,}`",
            f"**`»`** **Total XP** — `{total_xp:,}`",
            f"**`»`** **XP Progress** — `{used:,}` / `{needed:,}` (`{pct}%`)",
            f"**`»`** **Progress Bar** — `[{bar}]`",
        ]
        if next_role_info:
            lines.append(next_role_info)
        lines.append(f"-# Keep chatting to reach Level `{lvl + 1}`!")

        await ctx.send(embed=_e(f"⭐  {m.display_name}'s Rank Card", lines,
                                thumb=m.display_avatar.url))

    @app_commands.command(name="rank", description="View your rank card")
    async def slash_rank(self, i: discord.Interaction, member: discord.Member = None):
        m = member or i.user
        total_xp, _, msgs = await _get_member_data(m.id, i.guild.id)
        rank_pos = await _get_rank(m.id, i.guild.id)
        lvl, used, needed = xp_progress(total_xp)
        bar = progress_bar(used, needed, 18)
        pct = round(used / needed * 100 if needed else 0, 1)
        await i.response.send_message(embed=_e(f"⭐  {m.display_name}'s Rank Card", [
            f"**`»`** **Rank** — `#{rank_pos}`",
            f"**`»`** **Level** — `{lvl}`",
            f"**`»`** **Messages** — `{msgs:,}`",
            f"**`»`** **XP** — `{used:,}` / `{needed:,}` (`{pct}%`)",
            f"**`»`** **Bar** — `[{bar}]`",
            f"-# Keep chatting to level up!",
        ], thumb=m.display_avatar.url))

    # ── MESSAGES ──────────────────────────────────────────────────────────────
    @commands.command(name="messages", aliases=["msgcount", "msgs"],
                      help="Check message count for a member")
    async def messages_cmd(self, ctx, member: discord.Member = None):
        m = member or ctx.author
        _, _, msgs = await _get_member_data(m.id, ctx.guild.id)

        # Rank by messages
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT COUNT(*)+1 FROM levels WHERE guild_id=? AND messages > "
                "(SELECT COALESCE(messages,0) FROM levels WHERE user_id=? AND guild_id=?)",
                (ctx.guild.id, m.id, ctx.guild.id)
            ) as cur:
                msg_rank = (await cur.fetchone())[0]

        await ctx.send(embed=_e(f"💬  {m.display_name}'s Messages", [
            f"**`»`** **User** — {m.mention}",
            f"**`»`** **Total Messages** — `{msgs:,}`",
            f"**`»`** **Message Rank** — `#{msg_rank}`",
            f"-# Every message counts — keep it up!",
        ], thumb=m.display_avatar.url))

    @app_commands.command(name="messages", description="Check a member's message count")
    async def slash_messages(self, i: discord.Interaction, member: discord.Member = None):
        m = member or i.user
        _, _, msgs = await _get_member_data(m.id, i.guild.id)
        await i.response.send_message(embed=_e(f"💬  {m.display_name}'s Messages", [
            f"**`»`** **Messages** — `{msgs:,}`",
        ], thumb=m.display_avatar.url))

    # ── XP LEADERBOARD ────────────────────────────────────────────────────────
    @commands.command(name="xplb", aliases=["levellb", "top"],
                      help="Server XP leaderboard")
    async def xplb(self, ctx):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT user_id, xp, level, messages FROM levels "
                "WHERE guild_id=? ORDER BY xp DESC LIMIT 10",
                (ctx.guild.id,)
            ) as cur:
                rows = await cur.fetchall()

        if not rows:
            return await ctx.send(embed=err("Empty", "No XP data yet. Start chatting!", MOD))

        medals = ["🥇", "🥈", "🥉"] + ["🔹"] * 7
        lines = []
        for idx, (uid, xp, lvl, msgs) in enumerate(rows):
            member = ctx.guild.get_member(uid)
            name   = member.display_name if member else f"User#{uid}"
            lines.append(
                f"**`»`** {medals[idx]} **{name}**\n"
                f">     Level `{lvl}` · `{xp:,}` XP · `{msgs:,}` msgs"
            )

        e = discord.Embed(
            title="⭐  XP Leaderboard",
            description="\n".join(f"> {l}" for l in lines),
            color=C_LEVEL
        )
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}  •  Top 10", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    @app_commands.command(name="xplb", description="Server XP leaderboard")
    async def slash_xplb(self, i: discord.Interaction):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT user_id, xp, level FROM levels WHERE guild_id=? ORDER BY xp DESC LIMIT 10",
                (i.guild.id,)
            ) as cur:
                rows = await cur.fetchall()
        if not rows:
            return await i.response.send_message(embed=err("Empty", "No data yet.", MOD))
        medals = ["🥇","🥈","🥉"]+["🔹"]*7
        lines = [f"**`»`** {medals[idx]} **{i.guild.get_member(uid).display_name if i.guild.get_member(uid) else uid}** — Lvl `{lvl}` · `{xp:,}` XP"
                 for idx,(uid,xp,lvl) in enumerate(rows)]
        e = discord.Embed(title="⭐  XP Leaderboard",
                          description="\n".join(f"> {l}" for l in lines), color=C_LEVEL)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await i.response.send_message(embed=e)

    # ── MESSAGE LEADERBOARD ───────────────────────────────────────────────────
    @commands.command(name="msglb", aliases=["messagelb", "chatters"],
                      help="Top chatters by message count")
    async def msglb(self, ctx):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT user_id, messages, xp, level FROM levels "
                "WHERE guild_id=? ORDER BY messages DESC LIMIT 10",
                (ctx.guild.id,)
            ) as cur:
                rows = await cur.fetchall()

        if not rows:
            return await ctx.send(embed=err("Empty", "No message data yet.", MOD))

        medals = ["🥇", "🥈", "🥉"] + ["🔹"] * 7
        lines = []
        for idx, (uid, msgs, xp, lvl) in enumerate(rows):
            member = ctx.guild.get_member(uid)
            name   = member.display_name if member else f"User#{uid}"
            lines.append(
                f"**`»`** {medals[idx]} **{name}**\n"
                f">     `{msgs:,}` messages · Level `{lvl}` · `{xp:,}` XP"
            )

        e = discord.Embed(
            title="💬  Message Leaderboard",
            description="\n".join(f"> {l}" for l in lines),
            color=0x5865F2
        )
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}  •  Top Chatters", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    # ── LEVEL SETTINGS PANEL ──────────────────────────────────────────────────
    @commands.command(name="levelsettings", aliases=["levelconfig", "levelcfg"],
                      help="Show leveling system settings")
    @commands.has_permissions(manage_guild=True)
    async def levelsettings(self, ctx):
        cfg = await _get_settings(ctx.guild.id)
        level_roles = await _get_level_roles(ctx.guild.id)
        ignored = await _get_ignored(ctx.guild.id)

        lvl_ch = ctx.guild.get_channel(cfg["levelup_channel"]) if cfg["levelup_channel"] else None
        role_lines = [
            f"Level `{lvl}` → {ctx.guild.get_role(rid).mention if ctx.guild.get_role(rid) else f'@deleted({rid})'}"
            for lvl, rid in level_roles
        ] or ["None set"]

        ign_lines = [
            ctx.guild.get_channel(cid).mention if ctx.guild.get_channel(cid) else f"#{cid}"
            for cid in ignored
        ] or ["None"]

        e = discord.Embed(title="⭐  Leveling Settings", color=C_LEVEL)
        e.description = "\n".join(f"> {l}" for l in [
            f"**`»`** **Status** — {'🟢 Enabled' if cfg['enabled'] else '🔴 Disabled'}",
            f"**`»`** **XP per Message** — `{cfg['xp_min']}–{cfg['xp_max']}`",
            f"**`»`** **XP Cooldown** — `{cfg['xp_cooldown']}s`",
            f"**`»`** **Double XP** — {'🟢 Active' if cfg['double_xp'] else '🔴 Off'}",
            f"**`»`** **Level-Up Channel** — {lvl_ch.mention if lvl_ch else 'Same channel'}",
            f"**`»`** **Stack Roles** — {'Yes' if cfg['stack_roles'] else 'No'}",
            f"**`»`** **Level-Up Message** — {cfg['levelup_msg'][:80]}",
            f"**`»`** **Level Roles** — {', '.join(role_lines[:5])}",
            f"**`»`** **Ignored Channels** — {', '.join(ign_lines[:5])}",
            f"-# Use `.levelhelp` for all configuration commands.",
        ])
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    # ── LEVEL HELP ────────────────────────────────────────────────────────────
    @commands.command(name="levelhelp", help="Show all leveling commands")
    async def levelhelp(self, ctx):
        p = ctx.prefix
        lines = [
            f"**`»`** `{p}rank [@user]` — View rank card",
            f"**`»`** `{p}messages [@user]` — Check message count",
            f"**`»`** `{p}xplb` — XP leaderboard",
            f"**`»`** `{p}msglb` — Message count leaderboard",
            f"**`»`** `{p}levelsettings` — View all settings",
            f"",
            f"**`»`** `{p}setlevelchannel #ch` — Set level-up channel",
            f"**`»`** `{p}levelmsg <text>` — Set level-up message",
            f"**`»`** `{p}levelxp <min> <max>` — Set XP range",
            f"**`»`** `{p}levelcooldown <seconds>` — Set XP cooldown",
            f"**`»`** `{p}leveltoggle` — Enable/disable leveling",
            f"**`»`** `{p}doublexp` — Toggle double XP event",
            f"**`»`** `{p}stackroles` — Toggle role stacking",
            f"",
            f"**`»`** `{p}levelrole add <level> @role` — Add level role",
            f"**`»`** `{p}levelrole remove <level>` — Remove level role",
            f"**`»`** `{p}levelrole list` — List all level roles",
            f"",
            f"**`»`** `{p}ignorechannel #ch` — Ignore channel for XP",
            f"**`»`** `{p}unignorechannel #ch` — Remove ignore",
            f"**`»`** `{p}xpmult add @role <mult>` — Add XP multiplier",
            f"**`»`** `{p}xpmult remove @role` — Remove multiplier",
            f"",
            f"**`»`** `{p}givexp @user <amount>` — Give XP (admin)",
            f"**`»`** `{p}takexp @user <amount>` — Remove XP (admin)",
            f"**`»`** `{p}resetxp @user` — Reset member XP (admin)",
            f"**`»`** `{p}resetallxp` — Reset ALL XP (admin)",
        ]
        e = discord.Embed(title="⭐  Leveling Commands", color=C_LEVEL)
        e.description = "\n".join(f"> {l}" for l in lines)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    # ── SETLEVELCHANNEL ───────────────────────────────────────────────────────
    @commands.command(name="setlevelchannel", help="Set level-up announcement channel")
    @commands.has_permissions(manage_guild=True)
    async def setlevelchannel(self, ctx, channel: discord.TextChannel):
        await _save_setting(ctx.guild.id, "levelup_channel", channel.id)
        await ctx.send(embed=_e("✅  Level-Up Channel Set", [
            f"**`»`** **Channel** — {channel.mention}",
            f"-# Level-up messages will be sent here.",
        ], color=0x57F287))

    @app_commands.command(name="setlevelchannel", description="Set level-up announcement channel")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def slash_setlevelchannel(self, i: discord.Interaction, channel: discord.TextChannel):
        await _save_setting(i.guild.id, "levelup_channel", channel.id)
        await i.response.send_message(embed=_e("✅  Level-Up Channel Set", [
            f"**`»`** **Channel** — {channel.mention}",
        ], color=0x57F287))

    # ── LEVEL MESSAGE ─────────────────────────────────────────────────────────
    @commands.command(name="levelmsg", help="Set level-up message. Use {user}, {level}, {server}")
    @commands.has_permissions(manage_guild=True)
    async def levelmsg(self, ctx, *, msg: str):
        await _save_setting(ctx.guild.id, "levelup_msg", msg)
        await ctx.send(embed=_e("✅  Level-Up Message Set", [
            f"**`»`** **Message** — {msg}",
            f"**`»`** **Variables** — `{{user}}` `{{level}}` `{{username}}` `{{server}}`",
        ], color=0x57F287))

    # ── XP RANGE ─────────────────────────────────────────────────────────────
    @commands.command(name="levelxp", help="Set XP range per message: .levelxp <min> <max>")
    @commands.has_permissions(manage_guild=True)
    async def levelxp(self, ctx, xp_min: int, xp_max: int):
        if xp_min < 1 or xp_max < xp_min or xp_max > 500:
            return await ctx.send(embed=err("Invalid Range", "Min must be < max, max ≤ 500.", MOD))
        await _save_setting(ctx.guild.id, "xp_min", xp_min)
        await _save_setting(ctx.guild.id, "xp_max", xp_max)
        await ctx.send(embed=_e("✅  XP Range Updated", [
            f"**`»`** **Range** — `{xp_min}` – `{xp_max}` XP per message",
        ], color=0x57F287))

    # ── COOLDOWN ─────────────────────────────────────────────────────────────
    @commands.command(name="levelcooldown", help="Set XP cooldown in seconds (default 60)")
    @commands.has_permissions(manage_guild=True)
    async def levelcooldown(self, ctx, seconds: int):
        if seconds < 5 or seconds > 3600:
            return await ctx.send(embed=err("Invalid", "Cooldown must be 5–3600 seconds.", MOD))
        await _save_setting(ctx.guild.id, "xp_cooldown", seconds)
        await ctx.send(embed=_e("✅  XP Cooldown Updated", [
            f"**`»`** **Cooldown** — `{seconds}s`",
            f"-# Members earn XP once every {seconds} seconds.",
        ], color=0x57F287))

    # ── TOGGLE ───────────────────────────────────────────────────────────────
    @commands.command(name="leveltoggle", aliases=["togglelevel"],
                      help="Enable or disable the leveling system")
    @commands.has_permissions(manage_guild=True)
    async def leveltoggle(self, ctx):
        cfg = await _get_settings(ctx.guild.id)
        new = 0 if cfg["enabled"] else 1
        await _save_setting(ctx.guild.id, "enabled", new)
        state = "🟢 Enabled" if new else "🔴 Disabled"
        await ctx.send(embed=_e(f"{'✅' if new else '⚠️'}  Leveling {state}", [
            f"**`»`** **Status** — {state}",
            f"-# {'XP and levels are now active.' if new else 'No XP will be earned.'}",
        ], color=0x57F287 if new else 0xFEE75C))

    # ── DOUBLE XP ────────────────────────────────────────────────────────────
    @commands.command(name="doublexp", aliases=["2xp", "xpevent"],
                      help="Toggle double XP event (server-wide)")
    @commands.has_permissions(manage_guild=True)
    async def doublexp(self, ctx):
        cfg = await _get_settings(ctx.guild.id)
        new = 0 if cfg["double_xp"] else 1
        await _save_setting(ctx.guild.id, "double_xp", new)
        state = "🟢 ACTIVE" if new else "🔴 Off"
        await ctx.send(embed=_e(f"{'🎉' if new else '🔴'}  Double XP {state}", [
            f"**`»`** **Status** — Double XP is now **{state}**",
            f"-# {'All members earn 2x XP until toggled off!' if new else 'XP rates are back to normal.'}",
        ], color=0xF1C40F if new else 0x64748B))

    @app_commands.command(name="doublexp", description="Toggle server-wide double XP event")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def slash_doublexp(self, i: discord.Interaction):
        cfg = await _get_settings(i.guild.id)
        new = 0 if cfg["double_xp"] else 1
        await _save_setting(i.guild.id, "double_xp", new)
        state = "🟢 ACTIVE" if new else "🔴 Off"
        await i.response.send_message(embed=_e(f"Double XP {state}", [
            f"**`»`** Double XP is now **{state}**"], color=0xF1C40F if new else 0x64748B))

    # ── STACK ROLES ──────────────────────────────────────────────────────────
    @commands.command(name="stackroles", help="Toggle whether old level roles are kept when leveling up")
    @commands.has_permissions(manage_guild=True)
    async def stackroles(self, ctx):
        cfg = await _get_settings(ctx.guild.id)
        new = 0 if cfg["stack_roles"] else 1
        await _save_setting(ctx.guild.id, "stack_roles", new)
        await ctx.send(embed=_e("✅  Role Stacking Updated", [
            f"**`»`** **Stack Roles** — {'Enabled — members keep all earned roles' if new else 'Disabled — only highest role assigned'}",
        ], color=0x57F287))

    # ── LEVEL ROLES ───────────────────────────────────────────────────────────
    @commands.group(name="levelrole", aliases=["lr"], invoke_without_command=True,
                    help="Manage level roles")
    @commands.has_permissions(manage_guild=True)
    async def levelrole(self, ctx):
        await self.lr_list(ctx)

    @levelrole.command(name="add", help="Add a level role: .levelrole add <level> @role")
    @commands.has_permissions(manage_guild=True)
    async def lr_add(self, ctx, level: int, role: discord.Role):
        if level < 1 or level > 999:
            return await ctx.send(embed=err("Invalid Level", "Level must be 1–999.", MOD))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO level_roles(guild_id,level,role_id) VALUES(?,?,?) "
                "ON CONFLICT(guild_id,level) DO UPDATE SET role_id=?",
                (ctx.guild.id, level, role.id, role.id)
            )
            await db.commit()
        await ctx.send(embed=_e("✅  Level Role Added", [
            f"**`»`** **Level** — `{level}`",
            f"**`»`** **Role** — {role.mention}",
            f"-# Members will receive this role when they reach Level {level}.",
        ], color=0x57F287))

    @levelrole.command(name="remove", help="Remove a level role: .levelrole remove <level>")
    @commands.has_permissions(manage_guild=True)
    async def lr_remove(self, ctx, level: int):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "DELETE FROM level_roles WHERE guild_id=? AND level=?",
                (ctx.guild.id, level)
            )
            await db.commit()
        await ctx.send(embed=_e("✅  Level Role Removed", [
            f"**`»`** **Level** — `{level}`",
            f"-# Role reward for Level {level} removed.",
        ], color=0x57F287))

    @levelrole.command(name="list", help="List all level roles")
    async def lr_list(self, ctx):
        rows = await _get_level_roles(ctx.guild.id)
        if not rows:
            return await ctx.send(embed=_e("📋  Level Roles", [
                "**`»`** No level roles configured.",
                f"-# Use `.levelrole add <level> @role` to add one.",
            ]))
        lines = []
        for lvl, rid in rows:
            role = ctx.guild.get_role(rid)
            name = role.mention if role else f"@deleted({rid})"
            lines.append(f"**`»`** Level `{lvl}` → {name}")
        await ctx.send(embed=_e(f"📋  Level Roles ({len(rows)})", lines))

    # ── IGNORE CHANNEL ────────────────────────────────────────────────────────
    @commands.command(name="ignorechannel", aliases=["levelignore"],
                      help="Ignore a channel for XP gain")
    @commands.has_permissions(manage_guild=True)
    async def ignorechannel(self, ctx, channel: discord.TextChannel = None):
        ch = channel or ctx.channel
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR IGNORE INTO level_ignore(guild_id,channel_id) VALUES(?,?)",
                (ctx.guild.id, ch.id)
            )
            await db.commit()
        await ctx.send(embed=_e("✅  Channel Ignored", [
            f"**`»`** **Channel** — {ch.mention}",
            f"-# No XP will be earned from messages in this channel.",
        ], color=0x57F287))

    @commands.command(name="unignorechannel", aliases=["levelunignore"],
                      help="Remove channel from XP ignore list")
    @commands.has_permissions(manage_guild=True)
    async def unignorechannel(self, ctx, channel: discord.TextChannel = None):
        ch = channel or ctx.channel
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "DELETE FROM level_ignore WHERE guild_id=? AND channel_id=?",
                (ctx.guild.id, ch.id)
            )
            await db.commit()
        await ctx.send(embed=_e("✅  Channel Unignored", [
            f"**`»`** **Channel** — {ch.mention}",
            f"-# XP is earned from messages here again.",
        ], color=0x57F287))

    # ── XP MULTIPLIERS ────────────────────────────────────────────────────────
    @commands.group(name="xpmult", aliases=["xpmultiplier"], invoke_without_command=True,
                    help="Manage XP multipliers for roles")
    @commands.has_permissions(manage_guild=True)
    async def xpmult(self, ctx):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT role_id, mult FROM xp_multipliers WHERE guild_id=?",
                (ctx.guild.id,)
            ) as cur:
                rows = await cur.fetchall()
        if not rows:
            return await ctx.send(embed=_e("📋  XP Multipliers", [
                "**`»`** No multipliers set.",
                f"-# Use `.xpmult add @role <multiplier>` to add one.",
            ]))
        lines = []
        for rid, mult in rows:
            role = ctx.guild.get_role(rid)
            name = role.mention if role else f"@deleted({rid})"
            lines.append(f"**`»`** {name} — `{mult}x` XP")
        await ctx.send(embed=_e(f"📋  XP Multipliers ({len(rows)})", lines))

    @xpmult.command(name="add", help="Add XP multiplier for a role: .xpmult add @role 2.0")
    @commands.has_permissions(manage_guild=True)
    async def xpmult_add(self, ctx, role: discord.Role, multiplier: float):
        if multiplier < 1.0 or multiplier > 10.0:
            return await ctx.send(embed=err("Invalid", "Multiplier must be 1.0–10.0.", MOD))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO xp_multipliers(guild_id,role_id,mult) VALUES(?,?,?) "
                "ON CONFLICT(guild_id,role_id) DO UPDATE SET mult=?",
                (ctx.guild.id, role.id, multiplier, multiplier)
            )
            await db.commit()
        await ctx.send(embed=_e("✅  XP Multiplier Added", [
            f"**`»`** **Role** — {role.mention}",
            f"**`»`** **Multiplier** — `{multiplier}x`",
            f"-# Members with this role earn {multiplier}x XP per message.",
        ], color=0x57F287))

    @xpmult.command(name="remove", help="Remove XP multiplier for a role")
    @commands.has_permissions(manage_guild=True)
    async def xpmult_remove(self, ctx, role: discord.Role):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "DELETE FROM xp_multipliers WHERE guild_id=? AND role_id=?",
                (ctx.guild.id, role.id)
            )
            await db.commit()
        await ctx.send(embed=_e("✅  Multiplier Removed", [
            f"**`»`** **Role** — {role.mention}",
            f"-# That role's XP bonus has been removed.",
        ], color=0x57F287))

    # ── GIVEXP ────────────────────────────────────────────────────────────────
    @commands.command(name="givexp", help="Give XP to a member (admin)")
    @commands.has_permissions(administrator=True)
    async def givexp(self, ctx, member: discord.Member, amount: int):
        if amount < 1:
            return await ctx.send(embed=err("Invalid", "Amount must be positive.", MOD))
        await _add_xp(member.id, ctx.guild.id, amount)
        xp_now, _, _ = await _get_member_data(member.id, ctx.guild.id)
        new_level = level_from_xp(xp_now)
        await _set_level(member.id, ctx.guild.id, new_level)
        await ctx.send(embed=_e("✅  XP Given", [
            f"**`»`** **User** — {member.mention}",
            f"**`»`** **Given** — `{amount:,}` XP",
            f"**`»`** **Total XP** — `{xp_now:,}`",
            f"**`»`** **Level** — `{new_level}`",
        ], color=0x57F287, thumb=member.display_avatar.url))

    @app_commands.command(name="givexp", description="Give XP to a member (admin)")
    @app_commands.checks.has_permissions(administrator=True)
    async def slash_givexp(self, i: discord.Interaction, member: discord.Member, amount: int):
        await _add_xp(member.id, i.guild.id, amount)
        xp_now, _, _ = await _get_member_data(member.id, i.guild.id)
        await _set_level(member.id, i.guild.id, level_from_xp(xp_now))
        await i.response.send_message(embed=_e("✅  XP Given", [
            f"**`»`** **User** — {member.mention}",
            f"**`»`** **Given** — `{amount:,}` XP",
        ], color=0x57F287))

    # ── TAKEXP ────────────────────────────────────────────────────────────────
    @commands.command(name="takexp", aliases=["removexp"],
                      help="Remove XP from a member (admin)")
    @commands.has_permissions(administrator=True)
    async def takexp(self, ctx, member: discord.Member, amount: int):
        xp_now, _, _ = await _get_member_data(member.id, ctx.guild.id)
        new_xp = max(0, xp_now - amount)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE levels SET xp=?, level=? WHERE user_id=? AND guild_id=?",
                (new_xp, level_from_xp(new_xp), member.id, ctx.guild.id)
            )
            await db.commit()
        await ctx.send(embed=_e("✅  XP Removed", [
            f"**`»`** **User** — {member.mention}",
            f"**`»`** **Removed** — `{amount:,}` XP",
            f"**`»`** **Remaining XP** — `{new_xp:,}`",
            f"**`»`** **Level** — `{level_from_xp(new_xp)}`",
        ], color=0x57F287, thumb=member.display_avatar.url))

    # ── RESETXP ───────────────────────────────────────────────────────────────
    @commands.command(name="resetxp", help="Reset a member's XP and messages (admin)")
    @commands.has_permissions(administrator=True)
    async def resetxp(self, ctx, member: discord.Member):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE levels SET xp=0, level=0, messages=0 WHERE user_id=? AND guild_id=?",
                (member.id, ctx.guild.id)
            )
            await db.commit()
        await ctx.send(embed=_e("✅  XP Reset", [
            f"**`»`** **User** — {member.mention}",
            f"-# XP, level, and message count all wiped.",
        ], color=0x57F287))

    # ── RESET ALL ─────────────────────────────────────────────────────────────
    @commands.command(name="resetallxp", help="Reset ALL member XP in the server (admin)")
    @commands.has_permissions(administrator=True)
    async def resetallxp(self, ctx):
        # Confirm step
        await ctx.send(embed=_e("⚠️  Confirm Reset", [
            "**`»`** This will wipe **ALL** member XP and levels in this server.",
            "**`»`** Type `CONFIRM` within 15 seconds to proceed.",
            "-# This action **cannot** be undone!",
        ], color=0xFEE75C))

        def check(m):
            return m.author == ctx.author and m.channel == ctx.channel

        import asyncio
        try:
            msg = await self.bot.wait_for("message", timeout=15.0, check=check)
            if msg.content.strip() != "CONFIRM":
                return await ctx.send(embed=_e("🚫  Cancelled", [
                    "**`»`** Reset cancelled.",
                ], color=0xED4245))
        except asyncio.TimeoutError:
            return await ctx.send(embed=_e("⏰  Timed Out", [
                "**`»`** Reset cancelled — took too long.",
            ], color=0xED4245))

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE levels SET xp=0, level=0, messages=0 WHERE guild_id=?",
                (ctx.guild.id,)
            )
            await db.commit()
        await ctx.send(embed=_e("✅  All XP Reset", [
            f"**`»`** **Server** — {ctx.guild.name}",
            f"-# All member XP, levels, and message counts cleared.",
        ], color=0x57F287))

    # ── SERVER STATS ─────────────────────────────────────────────────────────
    @commands.command(name="levelstats", aliases=["serverstats", "xpstats"],
                      help="Show server-wide leveling stats")
    async def levelstats(self, ctx):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT COUNT(*), SUM(xp), SUM(messages), MAX(level), AVG(xp) "
                "FROM levels WHERE guild_id=?", (ctx.guild.id,)
            ) as cur:
                row = await cur.fetchone()
            async with db.execute(
                "SELECT user_id, xp FROM levels WHERE guild_id=? ORDER BY xp DESC LIMIT 1",
                (ctx.guild.id,)
            ) as cur:
                top = await cur.fetchone()
            async with db.execute(
                "SELECT user_id, messages FROM levels WHERE guild_id=? ORDER BY messages DESC LIMIT 1",
                (ctx.guild.id,)
            ) as cur:
                top_msg = await cur.fetchone()

        count, total_xp, total_msgs, max_lvl, avg_xp = row or (0,0,0,0,0)
        top_user = ctx.guild.get_member(top[0]) if top else None
        top_chatter = ctx.guild.get_member(top_msg[0]) if top_msg else None

        await ctx.send(embed=_e(f"📊  {ctx.guild.name} — Level Stats", [
            f"**`»`** **Active Members** — `{count:,}`",
            f"**`»`** **Total XP Earned** — `{(total_xp or 0):,}`",
            f"**`»`** **Total Messages** — `{(total_msgs or 0):,}`",
            f"**`»`** **Highest Level** — `{max_lvl or 0}`",
            f"**`»`** **Average XP** — `{int(avg_xp or 0):,}`",
            f"**`»`** **Top XP** — {top_user.mention if top_user else 'None'} (`{top[1]:,}` XP)" if top else "**`»`** **Top XP** — None",
            f"**`»`** **Top Chatter** — {top_chatter.mention if top_chatter else 'None'} (`{top_msg[1]:,}` msgs)" if top_msg else "**`»`** **Top Chatter** — None",
        ], color=ACCENT))


async def setup(bot: commands.Bot):
    await bot.add_cog(Leveling(bot))
