# Kaal™ — Your Ultimate Discord Bot

> A full-featured premium Discord bot with prefix (`.`) and slash (`/`) commands.

---

## ✨ Features

| Category | Commands |
|---|---|
| 🔨 **Moderation** | ban, kick, mute, unmute, warn, warnings, clearwarns, purge, slowmode, lock, unlock, unban, softban |
| 💰 **Economy** | balance, daily, work, deposit, withdraw, give, rob, shop, buy, gamble, slots, leaderboard |
| 🎮 **Fun & Games** | 8ball, roll, coinflip, rps, trivia, joke, meme, choose, wyr, roast, hug, slap, pat |
| 🎵 **Music** | play, pause, resume, skip, stop, queue, nowplaying, volume, loop, shuffle, remove, join, leave |
| ⭐ **Leveling** | rank, xplb, setlevelchannel, resetxp, givexp |
| 👋 **Welcome** | setwelcome, setleave, welcomemsg, leavemsg, testwelcome, testleave |
| 🎉 **Giveaways** | gcreate, gend, greroll, glist |
| 🎫 **Tickets** | ticket, close, adduser, removeuser, ticketsetup, ticketlog |

---

## 🚀 Setup

### 1. Folder Structure
```
kaal_bot/
├── main.py
├── requirements.txt
├── .env.example
├── .env             ← you create this
└── cogs/
    ├── help.py
    ├── moderation.py
    ├── economy.py
    ├── fun.py
    ├── music.py
    ├── leveling.py
    ├── welcome.py
    ├── giveaways.py
    └── tickets.py
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```
> Requires **Python 3.10+** and **FFmpeg** installed on your system for music.

**Install FFmpeg:**
- Windows: https://ffmpeg.org/download.html (add to PATH)
- Ubuntu/Debian: `sudo apt install ffmpeg`
- macOS: `brew install ffmpeg`

### 3. Create the bot on Discord
1. Go to https://discord.com/developers/applications
2. Click **New Application** → name it `Kaal™`
3. Go to **Bot** → Reset Token → copy it
4. Enable all **Privileged Gateway Intents** (Presence, Server Members, Message Content)
5. Go to **OAuth2 → URL Generator**:
   - Scopes: `bot`, `applications.commands`
   - Bot Permissions: `Administrator` (recommended)
6. Open the generated link to invite the bot

### 4. Configure .env
```bash
cp .env.example .env
```
Edit `.env`:
```
DISCORD_TOKEN=your_token_here
PREFIX=.
```

### 5. Run
```bash
python main.py
```

---

## ⚙️ Configuration Commands

| Command | Purpose |
|---|---|
| `.setwelcome #channel` | Set the welcome channel |
| `.setleave #channel` | Set the leave channel |
| `.welcomemsg <text>` | Customize welcome message (`{user}`, `{server}`, `{count}`) |
| `.setlevelchannel #channel` | Where level-up announcements go |
| `.ticketsetup [#channel]` | Send the ticket panel |
| `.ticketlog #channel` | Log ticket activity |

---

## 🎵 Music Notes
- Music requires **FFmpeg** installed and in PATH
- Uses **yt-dlp** — works with YouTube, SoundCloud, and many more
- Voice channel permissions required for the bot role

---

## 💰 Economy System
- `.daily` — 200–500 coins every 24h
- `.work` — 100–900 coins every 1h
- `.rob` — 55% success rate, 30min cooldown
- Bank is safe from robbery — only wallet can be stolen
- `.gamble` and `.slots` for high-risk plays

---

## ⭐ Leveling System
- Members earn 10–25 XP per message (60s cooldown)
- Level-up announcements sent to configured channel
- Rank card shows progress bar and server rank

---

## 🎉 Giveaway Durations
Use: `10s`, `5m`, `2h`, `1d`

```
.gcreate 24h 3 Discord Nitro
```

---

## 🎫 Ticket System Setup
1. Run `.ticketsetup #support` to send the panel
2. Members click the button to open a private ticket
3. Staff (Manage Guild perm) see all tickets
4. Click "Close Ticket" or `.close` inside to delete

---

## 📝 Adding Your Own Commands
Each cog follows this pattern:
```python
@commands.command(name="mycommand")
async def my_cmd(self, ctx):
    await ctx.send(embed=success("Title", "Description"))

@app_commands.command(name="mycommand", description="...")
async def slash_cmd(self, i: discord.Interaction):
    await i.response.send_message(embed=success("Title", "Description"))
```
Drop any `.py` file into `cogs/` and it auto-loads on startup.
