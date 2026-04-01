import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite
from datetime import datetime, timezone
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import err, make_embed, _FOOT_ICON, BOT_NAME, DB_PATH

MOD = "AFK"
async def _ensure():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS afk(
            user_id INTEGER, guild_id INTEGER, reason TEXT DEFAULT 'AFK',
            set_at TEXT, PRIMARY KEY(user_id,guild_id))""")
        await db.commit()

def _e(title, lines, color=0xF39C12):
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
    return e

class AFK(commands.Cog):
    def __init__(self, bot): self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message):
        if not message.guild or message.author.bot: return
        await _ensure()
        uid, gid = message.author.id, message.guild.id
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT reason,set_at FROM afk WHERE user_id=? AND guild_id=?", (uid,gid)) as c:
                row = await c.fetchone()
        if row and not message.content.lower().startswith(".afk"):
            delta = datetime.now(timezone.utc) - datetime.fromisoformat(row[1])
            h, rem = divmod(int(delta.total_seconds()),3600); m = rem//60
            async with aiosqlite.connect(DB_PATH) as db:
                await db.execute("DELETE FROM afk WHERE user_id=? AND guild_id=?", (uid,gid))
                await db.commit()
            try:
                nick = message.author.display_name
                if nick.startswith("[AFK] "): await message.author.edit(nick=nick[6:])
            except: pass
            import asyncio
            msg = await message.channel.send(embed=_e("👋  Welcome Back!", [
                f"**`»`** **User** — {message.author.mention}",
                f"**`»`** **Was AFK for** — `{h}h {m}m`",
                f"-# Your AFK has been removed.",
            ], color=0x57F287))
            await asyncio.sleep(8); await msg.delete()
        for mention in message.mentions:
            if mention.bot or mention.id == uid: continue
            async with aiosqlite.connect(DB_PATH) as db:
                async with db.execute("SELECT reason,set_at FROM afk WHERE user_id=? AND guild_id=?", (mention.id,gid)) as c:
                    afk = await c.fetchone()
            if afk:
                delta = datetime.now(timezone.utc) - datetime.fromisoformat(afk[1])
                ago = int(delta.total_seconds()//60)
                ago_str = f"{ago}m ago" if ago<60 else f"{ago//60}h ago"
                import asyncio
                msg = await message.channel.send(embed=_e("💤  User is AFK", [
                    f"**`»`** **User** — {mention.mention}",
                    f"**`»`** **Reason** — {afk[0]}",
                    f"**`»`** **Since** — {ago_str}",
                    f"-# They will be back soon.",
                ]))
                await asyncio.sleep(8); await msg.delete()

    @commands.command(name="afk", help="Set yourself as AFK")
    async def afk(self, ctx, *, reason: str = "AFK"):
        await _ensure()
        now = datetime.now(timezone.utc).isoformat()
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT INTO afk VALUES(?,?,?,?) ON CONFLICT(user_id,guild_id) DO UPDATE SET reason=?,set_at=?",
                             (ctx.author.id,ctx.guild.id,reason,now,reason,now))
            await db.commit()
        try:
            if not ctx.author.display_name.startswith("[AFK] "):
                await ctx.author.edit(nick=f"[AFK] {ctx.author.display_name}"[:32])
        except: pass
        await ctx.send(embed=_e("💤  AFK Set", [
            f"**`»`** **User** — {ctx.author.mention}",
            f"**`»`** **Reason** — {reason}",
            f"-# You will be marked as AFK until you send a message.",
        ]))

    @app_commands.command(name="afk", description="Set yourself as AFK")
    async def slash_afk(self, i: discord.Interaction, reason: str = "AFK"):
        await _ensure()
        now = datetime.now(timezone.utc).isoformat()
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT INTO afk VALUES(?,?,?,?) ON CONFLICT(user_id,guild_id) DO UPDATE SET reason=?,set_at=?",
                             (i.user.id,i.guild.id,reason,now,reason,now))
            await db.commit()
        await i.response.send_message(embed=_e("💤  AFK Set", [
            f"**`»`** **User** — {i.user.mention}",
            f"**`»`** **Reason** — {reason}",
            f"-# You are now AFK.",
        ]))

async def setup(bot): await bot.add_cog(AFK(bot))
