import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite, random
from datetime import datetime, timedelta
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import err, wrn, make_embed, DB_PATH, C_ECO, C_MOD, _FOOT_ICON, BOT_NAME

MOD = "Economy"
CUR = "🪙"

SHOP = {
    "vip":     {"price": 5000,  "emoji": "👑", "desc": "VIP badge for your profile"},
    "shield":  {"price": 2000,  "emoji": "🛡️", "desc": "Protects from 1 rob attempt"},
    "lucky":   {"price": 1500,  "emoji": "🍀", "desc": "+25% coins from work"},
    "lootbox": {"price": 500,   "emoji": "📦", "desc": "Random coins (100–2000)"},
    "trophy":  {"price": 10000, "emoji": "🏆", "desc": "Ultimate flex item"},
}
WORK_MSGS = [
    ("delivered packages", 200, 500), ("coded for a startup", 400, 900),
    ("walked dogs", 150, 350),        ("tutored students", 300, 700),
    ("drove Uber", 250, 600),         ("flipped burgers", 100, 300),
    ("streamed games", 200, 800),     ("wrote an article", 300, 650),
]

def _eco_embed(title: str, lines: list[str], color=C_ECO, thumb=None):
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
    return e

async def _ensure(uid, gid):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO economy(user_id,guild_id) VALUES(?,?)", (uid, gid))
        await db.commit()

async def _bal(uid, gid):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT wallet,bank FROM economy WHERE user_id=? AND guild_id=?", (uid,gid)) as c:
            r = await c.fetchone()
    return r if r else (0, 0)

async def _add(uid, gid, amount):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE economy SET wallet=MAX(0,wallet+?) WHERE user_id=? AND guild_id=?", (amount,uid,gid))
        await db.commit()

class Economy(commands.Cog):
    def __init__(self, bot): self.bot = bot

    # ── BALANCE ──────────────────────────────────────────────────────────────
    @commands.command(name="balance", aliases=["bal","wallet"], help="Check your balance")
    async def balance(self, ctx, member: discord.Member = None):
        m = member or ctx.author
        await _ensure(m.id, ctx.guild.id)
        wallet, bank = await _bal(m.id, ctx.guild.id)
        e = _eco_embed(f"💰  {m.display_name}'s Balance", [
            f"**`»`** **Wallet** — `{wallet:,}` {CUR}",
            f"**`»`** **Bank** — `{bank:,}` {CUR}",
            f"**`»`** **Net Worth** — `{wallet+bank:,}` {CUR}",
        ], thumb=m.display_avatar.url)
        await ctx.send(embed=e)

    @app_commands.command(name="balance", description="Check your coin balance")
    async def slash_balance(self, i: discord.Interaction, member: discord.Member = None):
        m = member or i.user
        await _ensure(m.id, i.guild.id)
        wallet, bank = await _bal(m.id, i.guild.id)
        e = _eco_embed(f"💰  {m.display_name}'s Balance", [
            f"**`»`** **Wallet** — `{wallet:,}` {CUR}",
            f"**`»`** **Bank** — `{bank:,}` {CUR}",
            f"**`»`** **Net Worth** — `{wallet+bank:,}` {CUR}",
        ], thumb=m.display_avatar.url)
        await i.response.send_message(embed=e)

    # ── DAILY ────────────────────────────────────────────────────────────────
    @commands.command(name="daily", help="Claim your daily coins")
    async def daily(self, ctx):
        await _ensure(ctx.author.id, ctx.guild.id)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT last_daily FROM economy WHERE user_id=? AND guild_id=?",
                                  (ctx.author.id, ctx.guild.id)) as c:
                row = await c.fetchone()
        now = datetime.utcnow()
        if row and row[0]:
            diff = now - datetime.fromisoformat(row[0])
            if diff < timedelta(hours=24):
                rem = timedelta(hours=24) - diff
                h, m = divmod(int(rem.total_seconds()), 3600); m //= 60
                return await ctx.send(embed=wrn("Already Claimed",
                    f"Come back in **{h}h {m}m** for your next daily.", MOD))
        reward = random.randint(200, 500)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE economy SET wallet=wallet+?,last_daily=? WHERE user_id=? AND guild_id=?",
                             (reward, now.isoformat(), ctx.author.id, ctx.guild.id))
            await db.commit()
        await ctx.send(embed=_eco_embed("🎁  Daily Reward Claimed!", [
            f"**`»`** **Reward** — `{reward:,}` {CUR}",
            f"**`»`** **User** — {ctx.author.mention}",
            f"-# Come back in **24 hours** for more!",
        ], color=0x57F287))

    # ── WORK ─────────────────────────────────────────────────────────────────
    @commands.command(name="work", help="Work to earn coins (1h cooldown)")
    async def work(self, ctx):
        await _ensure(ctx.author.id, ctx.guild.id)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT last_work FROM economy WHERE user_id=? AND guild_id=?",
                                  (ctx.author.id, ctx.guild.id)) as c:
                row = await c.fetchone()
        now = datetime.utcnow()
        if row and row[0]:
            diff = now - datetime.fromisoformat(row[0])
            if diff < timedelta(hours=1):
                m = int((timedelta(hours=1)-diff).total_seconds()//60)
                return await ctx.send(embed=wrn("Too Tired", f"Come back in **{m}m** to work again.", MOD))
        job, mn, mx = random.choice(WORK_MSGS)
        pay = random.randint(mn, mx)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE economy SET wallet=wallet+?,last_work=? WHERE user_id=? AND guild_id=?",
                             (pay, now.isoformat(), ctx.author.id, ctx.guild.id))
            await db.commit()
        await ctx.send(embed=_eco_embed("💼  Work Complete!", [
            f"**`»`** **Job** — You {job}",
            f"**`»`** **Earned** — `{pay:,}` {CUR}",
            f"-# Cooldown: **1 hour**",
        ], color=0x57F287))

    # ── DEPOSIT ──────────────────────────────────────────────────────────────
    @commands.command(name="deposit", aliases=["dep"], help="Deposit coins to bank")
    async def deposit(self, ctx, amount: str = "all"):
        await _ensure(ctx.author.id, ctx.guild.id)
        wallet, _ = await _bal(ctx.author.id, ctx.guild.id)
        amt = wallet if amount.lower() == "all" else int(amount)
        if amt <= 0 or amt > wallet:
            return await ctx.send(embed=err("Insufficient Funds", f"You only have `{wallet:,}` {CUR} in your wallet.", MOD))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE economy SET wallet=wallet-?,bank=bank+? WHERE user_id=? AND guild_id=?",
                             (amt, amt, ctx.author.id, ctx.guild.id))
            await db.commit()
        await ctx.send(embed=_eco_embed("🏦  Deposit Successful", [
            f"**`»`** **Deposited** — `{amt:,}` {CUR}",
            f"-# Safely stored in your bank.",
        ], color=0x57F287))

    # ── WITHDRAW ─────────────────────────────────────────────────────────────
    @commands.command(name="withdraw", aliases=["with"], help="Withdraw coins from bank")
    async def withdraw(self, ctx, amount: str = "all"):
        await _ensure(ctx.author.id, ctx.guild.id)
        _, bank = await _bal(ctx.author.id, ctx.guild.id)
        amt = bank if amount.lower() == "all" else int(amount)
        if amt <= 0 or amt > bank:
            return await ctx.send(embed=err("Insufficient Funds", f"You only have `{bank:,}` {CUR} in your bank.", MOD))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE economy SET wallet=wallet+?,bank=bank-? WHERE user_id=? AND guild_id=?",
                             (amt, amt, ctx.author.id, ctx.guild.id))
            await db.commit()
        await ctx.send(embed=_eco_embed("💵  Withdrawal Successful", [
            f"**`»`** **Withdrawn** — `{amt:,}` {CUR}",
            f"-# Coins are now in your wallet.",
        ], color=0x57F287))

    # ── GIVE ─────────────────────────────────────────────────────────────────
    @commands.command(name="give", aliases=["pay","transfer"], help="Give coins to someone")
    async def give(self, ctx, member: discord.Member, amount: int):
        if member == ctx.author: return await ctx.send(embed=err("Invalid", "You can't pay yourself.", MOD))
        await _ensure(ctx.author.id, ctx.guild.id); await _ensure(member.id, ctx.guild.id)
        wallet, _ = await _bal(ctx.author.id, ctx.guild.id)
        if amount <= 0 or amount > wallet:
            return await ctx.send(embed=err("Insufficient Funds", f"You only have `{wallet:,}` {CUR}.", MOD))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE economy SET wallet=wallet-? WHERE user_id=? AND guild_id=?", (amount, ctx.author.id, ctx.guild.id))
            await db.execute("UPDATE economy SET wallet=wallet+? WHERE user_id=? AND guild_id=?", (amount, member.id, ctx.guild.id))
            await db.commit()
        await ctx.send(embed=_eco_embed("💸  Transfer Complete", [
            f"**`»`** **From** — {ctx.author.mention}",
            f"**`»`** **To** — {member.mention}",
            f"**`»`** **Amount** — `{amount:,}` {CUR}",
        ], color=0x57F287))

    # ── ROB ──────────────────────────────────────────────────────────────────
    @commands.command(name="rob", help="Try to rob a member's wallet")
    async def rob(self, ctx, member: discord.Member):
        if member == ctx.author: return await ctx.send(embed=err("Invalid", "You can't rob yourself!", MOD))
        await _ensure(ctx.author.id, ctx.guild.id); await _ensure(member.id, ctx.guild.id)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT last_rob FROM economy WHERE user_id=? AND guild_id=?",
                                  (ctx.author.id, ctx.guild.id)) as c: row = await c.fetchone()
        now = datetime.utcnow()
        if row and row[0] and now - datetime.fromisoformat(row[0]) < timedelta(minutes=30):
            m = int((timedelta(minutes=30)-(now-datetime.fromisoformat(row[0]))).total_seconds()//60)
            return await ctx.send(embed=wrn("Cooldown", f"Wait **{m}m** before robbing again.", MOD))
        victim_wallet, _ = await _bal(member.id, ctx.guild.id)
        if victim_wallet < 100: return await ctx.send(embed=err("Too Poor", f"**{member.display_name}** is too broke to rob!", MOD))
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE economy SET last_rob=? WHERE user_id=? AND guild_id=?", (now.isoformat(), ctx.author.id, ctx.guild.id))
            await db.commit()
        if random.random() > 0.45:
            stolen = random.randint(int(victim_wallet*0.1), int(victim_wallet*0.4))
            async with aiosqlite.connect(DB_PATH) as db:
                await db.execute("UPDATE economy SET wallet=wallet-? WHERE user_id=? AND guild_id=?", (stolen, member.id, ctx.guild.id))
                await db.execute("UPDATE economy SET wallet=wallet+? WHERE user_id=? AND guild_id=?", (stolen, ctx.author.id, ctx.guild.id))
                await db.commit()
            await ctx.send(embed=_eco_embed("🦹  Rob Successful!", [
                f"**`»`** **Target** — {member.mention}",
                f"**`»`** **Stolen** — `{stolen:,}` {CUR}",
                f"-# Don't spend it all at once!",
            ], color=0xA855F7))
        else:
            fine = random.randint(100, 400)
            await _add(ctx.author.id, ctx.guild.id, -fine)
            await ctx.send(embed=_eco_embed("👮  Caught Red-Handed!", [
                f"**`»`** **Target** — {member.mention}",
                f"**`»`** **Fine** — `{fine:,}` {CUR}",
                f"-# You were caught and fined!",
            ], color=C_MOD))

    # ── SHOP ─────────────────────────────────────────────────────────────────
    @commands.command(name="shop", help="Browse the item shop")
    async def shop(self, ctx):
        lines = [f"**`»`** {d['emoji']} **{item.title()}** — `{d['price']:,}` {CUR}\n>     *{d['desc']}*" for item, d in SHOP.items()]
        e = discord.Embed(title="🛒  Kaal™ Shop", description="\n".join(f"> {l}" for l in lines), color=C_ECO)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}  •  Use .buy <item>", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    # ── BUY ──────────────────────────────────────────────────────────────────
    @commands.command(name="buy", help="Buy an item from the shop")
    async def buy(self, ctx, *, item: str):
        item = item.lower()
        if item not in SHOP: return await ctx.send(embed=err("Invalid Item", "Use `.shop` to see available items.", MOD))
        await _ensure(ctx.author.id, ctx.guild.id)
        wallet, _ = await _bal(ctx.author.id, ctx.guild.id)
        price = SHOP[item]["price"]
        if wallet < price: return await ctx.send(embed=err("Insufficient Funds", f"You need `{price:,}` {CUR} but have `{wallet:,}`.", MOD))
        await _add(ctx.author.id, ctx.guild.id, -price)
        if item == "lootbox":
            reward = random.randint(100, 2000)
            await _add(ctx.author.id, ctx.guild.id, reward)
            return await ctx.send(embed=_eco_embed("📦  Loot Box Opened!", [
                f"**`»`** **Found** — `{reward:,}` {CUR}",
                f"-# Lucky you!", ], color=0xA855F7))
        d = SHOP[item]
        await ctx.send(embed=_eco_embed(f"✅  Purchased {d['emoji']} {item.title()}", [
            f"**`»`** **Item** — {item.title()}",
            f"**`»`** **Paid** — `{price:,}` {CUR}",
            f"-# Item added to your inventory!", ], color=0x57F287))

    # ── GAMBLE ───────────────────────────────────────────────────────────────
    @commands.command(name="gamble", aliases=["bet"], help="Gamble your coins (50/50)")
    async def gamble(self, ctx, amount: str):
        await _ensure(ctx.author.id, ctx.guild.id)
        wallet, _ = await _bal(ctx.author.id, ctx.guild.id)
        amt = wallet if amount.lower() == "all" else int(amount)
        if amt <= 0 or amt > wallet: return await ctx.send(embed=err("Invalid Amount", f"You have `{wallet:,}` {CUR}.", MOD))
        if random.random() > 0.5:
            await _add(ctx.author.id, ctx.guild.id, amt)
            await ctx.send(embed=_eco_embed("🎰  You Won!", [
                f"**`»`** **Bet** — `{amt:,}` {CUR}",
                f"**`»`** **Won** — `{amt:,}` {CUR}",
                f"**`»`** **Result** — 🟢 Doubled!",
                f"-# Lucky! Don't push it.", ], color=0x57F287))
        else:
            await _add(ctx.author.id, ctx.guild.id, -amt)
            await ctx.send(embed=_eco_embed("🎰  You Lost!", [
                f"**`»`** **Bet** — `{amt:,}` {CUR}",
                f"**`»`** **Lost** — `{amt:,}` {CUR}",
                f"**`»`** **Result** — 🔴 Gone!",
                f"-# Better luck next time.", ], color=C_MOD))

    # ── SLOTS ────────────────────────────────────────────────────────────────
    @commands.command(name="slots", help="Play the slot machine")
    async def slots(self, ctx, amount: str):
        await _ensure(ctx.author.id, ctx.guild.id)
        wallet, _ = await _bal(ctx.author.id, ctx.guild.id)
        amt = wallet if amount.lower() == "all" else int(amount)
        if amt <= 0 or amt > wallet: return await ctx.send(embed=err("Invalid Amount", f"You have `{wallet:,}` {CUR}.", MOD))
        syms = ["🍒","🍋","🍊","🍇","💎","7️⃣"]
        wts  = [30, 25, 20, 15, 7, 3]
        r = random.choices(syms, weights=wts, k=3)
        display = f"[ {r[0]} {r[1]} {r[2]} ]"
        if r[0]==r[1]==r[2]:
            mult, res = (10,"🎰 **JACKPOT!!!** `10x`") if r[0]=="7️⃣" else (5,"💎 **DIAMONDS!** `5x`") if r[0]=="💎" else (3,"✨ **Three of a Kind!** `3x`")
            win = amt*mult; await _add(ctx.author.id, ctx.guild.id, win-amt)
        elif r[0]==r[1] or r[1]==r[2]:
            win = int(amt*1.5); res = "🎲 **Two of a Kind!** `1.5x`"; await _add(ctx.author.id, ctx.guild.id, win-amt)
        else:
            win = 0; res = "❌ **No Match**"; await _add(ctx.author.id, ctx.guild.id, -amt)
        color = 0x57F287 if win > amt else (0xFEE75C if win > 0 else C_MOD)
        await ctx.send(embed=_eco_embed("🎰  Slot Machine", [
            f"**`»`** **Reels** — `{display}`",
            f"**`»`** **Result** — {res}",
            f"**`»`** **Bet** — `{amt:,}` {CUR}",
            f"**`»`** **Payout** — `{win:,}` {CUR}",
        ], color=color))

    # ── LEADERBOARD ──────────────────────────────────────────────────────────
    @commands.command(name="leaderboard", aliases=["lb","richest"], help="Top richest members")
    async def leaderboard(self, ctx):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT user_id,wallet+bank FROM economy WHERE guild_id=? ORDER BY wallet+bank DESC LIMIT 10",
                                  (ctx.guild.id,)) as c: rows = await c.fetchall()
        if not rows: return await ctx.send(embed=err("Empty", "No economy data yet.", MOD))
        medals = ["🥇","🥈","🥉"]+["🔹"]*7
        lines = [f"**`»`** {medals[i]} **{(ctx.guild.get_member(uid) or await self.bot.fetch_user(uid)).display_name if ctx.guild.get_member(uid) else f'User#{uid}'}** — `{total:,}` {CUR}" for i,(uid,total) in enumerate(rows)]
        e = discord.Embed(title="💰  Economy Leaderboard", description="\n".join(f"> {l}" for l in lines), color=C_ECO)
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}  •  Top 10", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

async def setup(bot):
    await bot.add_cog(Economy(bot))
