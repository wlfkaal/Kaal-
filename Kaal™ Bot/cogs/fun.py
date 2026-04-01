import discord
from discord import app_commands
from discord.ext import commands
import random, aiohttp, asyncio
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import err, make_embed, C_FUN, _FOOT_ICON, BOT_NAME

MOD = "Fun"
def _e(title, lines, color=C_FUN, thumb=None):
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
    return e

BALL = ["✅ It is certain.","✅ Without a doubt.","✅ Definitely yes!","✅ Most likely.",
        "🔮 Reply hazy, try again.","🔮 Ask again later.","🔮 Cannot predict now.",
        "❌ Don't count on it.","❌ My reply is no.","❌ Very doubtful."]
JOKES = [
    ("Why don't scientists trust atoms?","Because they make up everything! 😄"),
    ("Why do programmers prefer dark mode?","Because light attracts bugs! 🐛"),
    ("What do you call cheese that isn't yours?","Nacho cheese! 🧀"),
    ("Why did the scarecrow win an award?","He was outstanding in his field! 🌾"),
    ("Why did the bicycle fall over?","Because it was two-tired! 🚲"),
    ("I'm reading a book on anti-gravity.","It's impossible to put down! 📚"),
]
ROASTS = [
    "You're the reason shampoo has instructions.",
    "I'd agree with you but then we'd both be wrong.",
    "You're proof that even evolution makes mistakes.",
    "I've seen better looking faces on a clock.",
    "If brains were petrol you wouldn't have enough to drive an ant's motorbike.",
]
WYR = [
    ("Have super speed ⚡","Have super strength 💪"),
    ("Be able to fly ✈️","Be invisible 👻"),
    ("Know when you'll die 💀","Know how you'll die 💀"),
    ("Only eat pizza for life 🍕","Never eat pizza again 🚫"),
    ("Speak every language 🗣️","Play every instrument 🎸"),
]
TRIVIA = [
    {"q":"What is the capital of Japan?","a":"tokyo","h":"Starts with T"},
    {"q":"How many sides does a hexagon have?","a":"6","h":"Single digit"},
    {"q":"What planet is known as the Red Planet?","a":"mars","h":"Named after a Roman god"},
    {"q":"Who wrote Romeo and Juliet?","a":"shakespeare","h":"William ___"},
    {"q":"What is 12 × 12?","a":"144","h":"Greater than 100"},
    {"q":"What element has the symbol O?","a":"oxygen","h":"You breathe it"},
]
HUG  = ["https://media.tenor.com/I9q7DYDP8twAAAAC/anime-hug.gif","https://media.tenor.com/5LUBcuWS18EAAAAC/anime-hug.gif"]
SLAP = ["https://media.tenor.com/2ihL0tAvWsYAAAAC/anime-slap.gif"]
PAT  = ["https://media.tenor.com/lXEXiAUvlkgAAAAC/headpat-anime.gif"]

class Fun(commands.Cog):
    def __init__(self, bot): self.bot = bot

    @commands.command(name="ping", help="Check bot latency")
    async def ping(self, ctx):
        ms = round(self.bot.latency*1000)
        status = "🟢 Excellent" if ms<100 else ("🟡 Good" if ms<200 else "🔴 High")
        bar = "█"*(ms//50) + "░"*max(0,6-ms//50)
        await ctx.send(embed=_e("🏓  Pong!", [
            f"**`»`** **Latency** — `{ms}ms`",
            f"**`»`** **Status** — {status}",
            f"**`»`** **Visual** — `[{bar}]`",
        ], color=0x57F287 if ms<100 else (0xFEE75C if ms<200 else 0xED4245)))

    @app_commands.command(name="ping", description="Check bot latency")
    async def slash_ping(self, i: discord.Interaction):
        ms = round(self.bot.latency*1000)
        await i.response.send_message(embed=_e("🏓  Pong!", [f"**`»`** **Latency** — `{ms}ms`"],
            color=0x57F287 if ms<100 else 0xED4245))

    @commands.command(name="8ball", aliases=["eightball"], help="Ask the magic 8-ball")
    async def eightball(self, ctx, *, question: str):
        await ctx.send(embed=_e("🎱  Magic 8-Ball", [
            f"**`»`** **Question** — {question}",
            f"**`»`** **Answer** — {random.choice(BALL)}",
        ], color=0x9B59B6))

    @app_commands.command(name="8ball", description="Ask the magic 8-ball")
    async def slash_8ball(self, i: discord.Interaction, question: str):
        await i.response.send_message(embed=_e("🎱  Magic 8-Ball", [
            f"**`»`** **Question** — {question}",
            f"**`»`** **Answer** — {random.choice(BALL)}",
        ], color=0x9B59B6))

    @commands.command(name="roll", help="Roll dice — e.g. 2d6")
    async def roll(self, ctx, dice: str = "1d6"):
        try:
            count, sides = (dice.lower().split("d") if "d" in dice.lower() else ("1", dice))
            count = int(count) if count else 1; sides = int(sides)
            if not (1<=count<=20 and 2<=sides<=1000): raise ValueError
        except: return await ctx.send(embed=err("Invalid Dice", "Try `1d6`, `2d20`, `100`.", MOD))
        rolls = [random.randint(1,sides) for _ in range(count)]
        await ctx.send(embed=_e(f"🎲  Rolled {dice}", [
            f"**`»`** **Rolls** — {', '.join(map(str,rolls))}",
            f"**`»`** **Total** — `{sum(rolls)}`",
        ]))

    @commands.command(name="coinflip", aliases=["flip","coin"], help="Flip a coin")
    async def coinflip(self, ctx):
        result = random.choice(["Heads 🪙","Tails 🦅"])
        await ctx.send(embed=_e("🪙  Coin Flip", [f"**`»`** **Result** — **{result}**"]))

    @app_commands.command(name="coinflip", description="Flip a coin")
    async def slash_coinflip(self, i: discord.Interaction):
        result = random.choice(["Heads 🪙","Tails 🦅"])
        await i.response.send_message(embed=_e("🪙  Coin Flip", [f"**`»`** **Result** — **{result}**"]))

    @commands.command(name="rps", help="Rock Paper Scissors")
    async def rps(self, ctx, choice: str):
        valid = {"rock":"🪨","paper":"📄","scissors":"✂️"}
        c = choice.lower()
        if c not in valid: return await ctx.send(embed=err("Invalid Choice", "Pick `rock`, `paper`, or `scissors`.", MOD))
        bp = random.choice(list(valid)); wins = {"rock":"scissors","paper":"rock","scissors":"paper"}
        result = ("🤝 Tie!") if c==bp else ("🎉 You Win!" if wins[c]==bp else "😈 I Win!")
        color = 0xFEE75C if c==bp else (0x57F287 if wins[c]==bp else 0xED4245)
        await ctx.send(embed=_e("✊  Rock Paper Scissors", [
            f"**`»`** **Your Pick** — {valid[c]} {c.title()}",
            f"**`»`** **My Pick** — {valid[bp]} {bp.title()}",
            f"**`»`** **Result** — {result}",
        ], color=color))

    @app_commands.command(name="rps", description="Play Rock Paper Scissors")
    @app_commands.choices(choice=[app_commands.Choice(name="Rock 🪨",value="rock"),app_commands.Choice(name="Paper 📄",value="paper"),app_commands.Choice(name="Scissors ✂️",value="scissors")])
    async def slash_rps(self, i: discord.Interaction, choice: app_commands.Choice[str]):
        valid = {"rock":"🪨","paper":"📄","scissors":"✂️"}; c = choice.value
        bp = random.choice(list(valid)); wins = {"rock":"scissors","paper":"rock","scissors":"paper"}
        result = "🤝 Tie!" if c==bp else ("🎉 You Win!" if wins[c]==bp else "😈 I Win!")
        color = 0xFEE75C if c==bp else (0x57F287 if wins[c]==bp else 0xED4245)
        await i.response.send_message(embed=_e("✊  Rock Paper Scissors", [
            f"**`»`** **Your Pick** — {valid[c]} {c.title()}",
            f"**`»`** **My Pick** — {valid[bp]} {bp.title()}",
            f"**`»`** **Result** — {result}",
        ], color=color))

    @commands.command(name="trivia", help="Random trivia question")
    async def trivia(self, ctx):
        q = random.choice(TRIVIA)
        await ctx.send(embed=_e("🧠  Trivia Time!", [
            f"**`»`** **Question** — {q['q']}",
            f"**`»`** **Hint** — {q['h']}",
            f"-# You have **15 seconds** — type your answer!",
        ], color=0x3B82F6))
        def check(m): return m.author==ctx.author and m.channel==ctx.channel
        try:
            msg = await self.bot.wait_for("message", timeout=15.0, check=check)
            if msg.content.lower().strip()==q["a"].lower():
                await ctx.send(embed=_e("✅  Correct!", [f"**`»`** **Answer** — **{q['a']}**", "-# Well done! 🎉"], color=0x57F287))
            else:
                await ctx.send(embed=_e("❌  Wrong!", [f"**`»`** **Correct Answer** — **{q['a']}**", f"**`»`** **You Said** — {msg.content}"], color=0xED4245))
        except asyncio.TimeoutError:
            await ctx.send(embed=_e("⏰  Time's Up!", [f"**`»`** **Answer** — **{q['a']}**", "-# Better luck next time!"], color=0xED4245))

    @commands.command(name="joke", help="Get a random joke")
    async def joke(self, ctx):
        setup, punch = random.choice(JOKES)
        await ctx.send(embed=_e("😄  Random Joke", [
            f"**`»`** **Setup** — {setup}",
            f"**`»`** **Punchline** — ||{punch}||",
            f"-# Click the spoiler to reveal!",
        ], color=0xF1C40F))

    @app_commands.command(name="joke", description="Get a random joke")
    async def slash_joke(self, i: discord.Interaction):
        setup, punch = random.choice(JOKES)
        await i.response.send_message(embed=_e("😄  Random Joke", [
            f"**`»`** **Setup** — {setup}", f"**`»`** **Punchline** — ||{punch}||"], color=0xF1C40F))

    @commands.command(name="meme", help="Fetch a random meme")
    async def meme(self, ctx):
        async with aiohttp.ClientSession() as s:
            async with s.get("https://meme-api.com/gimme") as r:
                if r.status!=200: return await ctx.send(embed=err("API Error","Could not fetch a meme.", MOD))
                data = await r.json()
        e = discord.Embed(title=f"😂  {data['title']}", color=C_FUN)
        e.set_image(url=data["url"])
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}  •  👍 {data.get('ups',0)} | r/{data.get('subreddit','?')}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    @app_commands.command(name="meme", description="Fetch a random meme")
    async def slash_meme(self, i: discord.Interaction):
        async with aiohttp.ClientSession() as s:
            async with s.get("https://meme-api.com/gimme") as r:
                if r.status!=200: return await i.response.send_message(embed=err("API Error","Try again.", MOD))
                data = await r.json()
        e = discord.Embed(title=f"😂  {data['title']}", color=C_FUN)
        e.set_image(url=data["url"])
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await i.response.send_message(embed=e)

    @commands.command(name="choose", help="Choose between options: .choose a | b | c")
    async def choose(self, ctx, *, options: str):
        choices = [o.strip() for o in options.split("|") if o.strip()]
        if len(choices)<2: return await ctx.send(embed=err("Too Few Options","Separate options with `|`.", MOD))
        await ctx.send(embed=_e("🤔  I Choose...", [
            f"**`»`** **Winner** — **{random.choice(choices)}**",
            f"-# Options: {', '.join(choices)}",
        ]))

    @commands.command(name="wyr", help="Would you rather...?")
    async def wyr(self, ctx):
        a, b = random.choice(WYR)
        msg = await ctx.send(embed=_e("🤔  Would You Rather...", [
            f"**`»`** 🅰️ **Option A** — {a}",
            f"**`»`** 🅱️ **Option B** — {b}",
            f"-# React to vote!",
        ], color=0xE91E63))
        await msg.add_reaction("🅰️"); await msg.add_reaction("🅱️")

    @commands.command(name="roast", help="Roast a member playfully")
    async def roast(self, ctx, member: discord.Member = None):
        m = member or ctx.author
        await ctx.send(embed=_e(f"🔥  Roasting {m.display_name}", [
            f"**`»`** {m.mention}, {random.choice(ROASTS)}",
            f"-# Just for fun, no hard feelings!",
        ], color=0xFF5733, thumb=m.display_avatar.url))

    @commands.command(name="hug", help="Hug a member")
    async def hug(self, ctx, member: discord.Member):
        e = discord.Embed(description=(
            f"> **`»`** **{ctx.author.display_name}** hugged **{member.display_name}**! 🤗\n"
            f"-# Spread the love!"), color=0xFF69B4)
        e.set_image(url=random.choice(HUG))
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    @commands.command(name="slap", help="Slap a member")
    async def slap(self, ctx, member: discord.Member):
        e = discord.Embed(description=(
            f"> **`»`** **{ctx.author.display_name}** slapped **{member.display_name}**! 👋\n"
            f"-# Ouch!"), color=0xED4245)
        e.set_image(url=random.choice(SLAP))
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

    @commands.command(name="pat", help="Pat a member")
    async def pat(self, ctx, member: discord.Member):
        e = discord.Embed(description=(
            f"> **`»`** **{ctx.author.display_name}** patted **{member.display_name}**! 😊\n"
            f"-# So wholesome!"), color=0x9B59B6)
        e.set_image(url=random.choice(PAT))
        e.set_footer(text=f"{BOT_NAME}  •  {MOD}", icon_url=_FOOT_ICON)
        await ctx.send(embed=e)

async def setup(bot):
    await bot.add_cog(Fun(bot))
