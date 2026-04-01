import discord
from discord import app_commands
from discord.ext import commands
import asyncio, yt_dlp
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from main import success, error, info, warn, make_embed, action_embed, FOOTER_TEXT, COLOR_MUSIC, ACCENT

YDL_OPTS = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "default_search": "ytsearch",
    "source_address": "0.0.0.0",
}

FFMPEG_OPTS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}



def _ze(title, lines, color=0x2B2D31, thumb=None):
    from main import _FOOT_ICON, BOT_NAME, FOOTER_TEXT
    e = discord.Embed(title=title, description="\n".join(f"> {l}" for l in lines), color=color)
    if thumb: e.set_thumbnail(url=thumb)
    e.set_footer(text=FOOTER_TEXT, icon_url=_FOOT_ICON)
    return e

class Song:
    def __init__(self, data, requester):
        self.title     = data.get("title", "Unknown")
        self.url       = data.get("webpage_url", "")
        self.stream    = data.get("url", "")
        self.thumbnail = data.get("thumbnail", "")
        self.duration  = data.get("duration", 0)
        self.uploader  = data.get("uploader", "Unknown")
        self.requester = requester

    def duration_str(self):
        m, s = divmod(self.duration, 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class GuildPlayer:
    def __init__(self):
        self.queue     = []
        self.current   = None
        self.volume    = 0.5
        self.loop      = False
        self.voice     = None


def get_player(guild_id, players):
    if guild_id not in players:
        players[guild_id] = GuildPlayer()
    return players[guild_id]


class Music(commands.Cog):
    """🎵 Music"""

    def __init__(self, bot):
        self.bot     = bot
        self.players = {}

    def _player(self, guild_id) -> GuildPlayer:
        return get_player(guild_id, self.players)

    async def _fetch_song(self, query: str, requester) -> Song | None:
        loop = asyncio.get_event_loop()
        if not query.startswith("http"):
            query = f"ytsearch:{query}"
        try:
            with yt_dlp.YoutubeDL(YDL_OPTS) as ydl:
                data = await loop.run_in_executor(None, lambda: ydl.extract_info(query, download=False))
                if "entries" in data:
                    data = data["entries"][0]
                return Song(data, requester)
        except Exception as e:
            return None

    def _play_next(self, guild_id):
        player = self._player(guild_id)
        if player.loop and player.current:
            player.queue.insert(0, player.current)
        if not player.queue or not player.voice:
            player.current = None
            return
        song = player.queue.pop(0)
        player.current = song
        source = discord.PCMVolumeTransformer(
            discord.FFmpegPCMAudio(song.stream, **FFMPEG_OPTS), volume=player.volume)
        player.voice.play(source, after=lambda e: self._play_next(guild_id))

    def _np_embed(self, song: Song) -> discord.Embed:
        e = discord.Embed(title="🎵  Now Playing", description=f"**[{song.title}]({song.url})**",
                          color=0x1DB954)
        if song.thumbnail:
            e.set_thumbnail(url=song.thumbnail)
        e.add_field(name="⏱️ Duration", value=song.duration_str(), inline=True)
        e.add_field(name="👤 Uploader", value=song.uploader, inline=True)
        e.add_field(name="🎧 Requested by", value=song.requester.mention, inline=True)
        e.set_footer(text=FOOTER_TEXT)
        return e

    # ── JOIN ─────────────────────────────────────────────────────────────────
    @commands.command(name="join", help="Join your voice channel")
    async def join(self, ctx):
        if not ctx.author.voice:
            return await ctx.send(embed=_ze("❌  Not in Voice", [f"**`»`** Join a voice channel first."], color=0xED4245))
        player = self._player(ctx.guild.id)
        if player.voice:
            await player.voice.move_to(ctx.author.voice.channel)
        else:
            player.voice = await ctx.author.voice.channel.connect()
        await ctx.send(embed=_ze("✅  Joined", [f"**`»`** Connected to **{ctx.author.voice.channel.name}**."], color=0x57F287))

    # ── PLAY ─────────────────────────────────────────────────────────────────
    @commands.command(name="play", aliases=["p"], help="Play a song or add to queue")
    async def play(self, ctx, *, query: str):
        if not ctx.author.voice:
            return await ctx.send(embed=_ze("❌  Not in Voice", [f"**`»`** Join a voice channel first."], color=0xED4245))

        player = self._player(ctx.guild.id)
        if not player.voice or not player.voice.is_connected():
            player.voice = await ctx.author.voice.channel.connect()

        msg = await ctx.send(embed=make_embed("🔍  Searching...", f"Looking up `{query}`..."))
        song = await self._fetch_song(query, ctx.author)
        if not song:
            return await msg.edit(embed=_ze("❌  Not Found", [f"**`»`** Could not find that song. Try a different search or URL."], color=0xED4245))

        player.queue.append(song)
        if not player.voice.is_playing():
            self._play_next(ctx.guild.id)
            await msg.edit(embed=self._np_embed(song))
        else:
            pos = len(player.queue)
            e = make_embed("📥  Added to Queue",
                f"**[{song.title}]({song.url})**\nPosition: `#{pos}` | Duration: `{song.duration_str()}`")
            if song.thumbnail:
                e.set_thumbnail(url=song.thumbnail)
            await msg.edit(embed=e)

    @app_commands.command(name="play", description="Play a song by name or URL")
    async def slash_play(self, i: discord.Interaction, query: str):
        if not i.user.voice:
            return await i.response.send_message(embed=_ze("❌  Not in Voice", [f"**`»`** Join a VC first."], color=0xED4245), ephemeral=True)
        await i.response.defer()
        player = self._player(i.guild.id)
        if not player.voice or not player.voice.is_connected():
            player.voice = await i.user.voice.channel.connect()
        song = await self._fetch_song(query, i.user)
        if not song:
            return await i.followup.send(embed=_ze("❌  Not Found", [f"**`»`** Could not find that song."], color=0xED4245))
        player.queue.append(song)
        if not player.voice.is_playing():
            self._play_next(i.guild.id)
            await i.followup.send(embed=self._np_embed(song))
        else:
            await i.followup.send(embed=make_embed("📥  Added to Queue", f"**{song.title}**"))

    # ── PAUSE ─────────────────────────────────────────────────────────────────
    @commands.command(name="pause", help="Pause playback")
    async def pause(self, ctx):
        player = self._player(ctx.guild.id)
        if player.voice and player.voice.is_playing():
            player.voice.pause()
            await ctx.send(embed=_ze("✅  Paused", [f"**`»`** Playback paused. Use `.resume` to continue."], color=0x57F287))
        else:
            await ctx.send(embed=_ze("❌  Nothing Playing", [f"**`»`** There's nothing to pause."], color=0xED4245))

    # ── RESUME ────────────────────────────────────────────────────────────────
    @commands.command(name="resume", help="Resume playback")
    async def resume(self, ctx):
        player = self._player(ctx.guild.id)
        if player.voice and player.voice.is_paused():
            player.voice.resume()
            await ctx.send(embed=_ze("✅  Resumed", [f"**`»`** Playback resumed!"], color=0x57F287))
        else:
            await ctx.send(embed=_ze("❌  Not Paused", [f"**`»`** Playback isn't paused."], color=0xED4245))

    # ── SKIP ──────────────────────────────────────────────────────────────────
    @commands.command(name="skip", aliases=["s"], help="Skip the current song")
    async def skip(self, ctx):
        player = self._player(ctx.guild.id)
        if player.voice and (player.voice.is_playing() or player.voice.is_paused()):
            player.voice.stop()
            await ctx.send(embed=_ze("✅  Skipped", [f"**`»`** Skipped to the next song."], color=0x57F287))
        else:
            await ctx.send(embed=_ze("❌  Nothing Playing", [f"**`»`** There's nothing to skip."], color=0xED4245))

    # ── STOP ──────────────────────────────────────────────────────────────────
    @commands.command(name="stop", help="Stop music and clear queue")
    async def stop(self, ctx):
        player = self._player(ctx.guild.id)
        player.queue.clear()
        player.current = None
        if player.voice:
            player.voice.stop()
        await ctx.send(embed=_ze("✅  Stopped", [f"**`»`** Playback stopped and queue cleared."], color=0x57F287))

    # ── LEAVE ─────────────────────────────────────────────────────────────────
    @commands.command(name="leave", aliases=["dc", "disconnect"], help="Disconnect from voice")
    async def leave(self, ctx):
        player = self._player(ctx.guild.id)
        if player.voice:
            player.queue.clear()
            player.current = None
            await player.voice.disconnect()
            player.voice = None
            await ctx.send(embed=_ze("✅  Disconnected", [f"**`»`** Left the voice channel."], color=0x57F287))
        else:
            await ctx.send(embed=_ze("❌  Not Connected", [f"**`»`** I'm not in a voice channel."], color=0xED4245))

    # ── QUEUE ─────────────────────────────────────────────────────────────────
    @commands.command(name="queue", aliases=["q"], help="View the queue")
    async def queue(self, ctx):
        player = self._player(ctx.guild.id)
        if not player.current and not player.queue:
            return await ctx.send(embed=_ze("ℹ️  Queue Empty", [f"**`»`** Nothing is playing or queued."], color=0x5865F2))
        e = discord.Embed(title="🎵  Music Queue", color=0x1DB954)
        if player.current:
            e.add_field(name="▶️  Now Playing",
                value=f"[{player.current.title}]({player.current.url}) `{player.current.duration_str()}`",
                inline=False)
        if player.queue:
            lines = [
                f"`{i+1}.` [{s.title}]({s.url}) `{s.duration_str()}` — {s.requester.mention}"
                for i, s in enumerate(player.queue[:10])
            ]
            if len(player.queue) > 10:
                lines.append(f"... and **{len(player.queue)-10}** more")
            e.add_field(name=f"📋  Up Next ({len(player.queue)} tracks)",
                value="\n".join(lines), inline=False)
        e.set_footer(text=f"Loop: {'On 🔁' if player.loop else 'Off'} | {FOOTER_TEXT}")
        await ctx.send(embed=e)

    # ── NOWPLAYING ────────────────────────────────────────────────────────────
    @commands.command(name="nowplaying", aliases=["np"], help="Show current song")
    async def nowplaying(self, ctx):
        player = self._player(ctx.guild.id)
        if not player.current:
            return await ctx.send(embed=_ze("ℹ️  Nothing Playing", [f"**`»`** Use `.play` to start music."], color=0x5865F2))
        await ctx.send(embed=self._np_embed(player.current))

    # ── VOLUME ────────────────────────────────────────────────────────────────
    @commands.command(name="volume", aliases=["vol"], help="Set volume 1-100")
    async def volume(self, ctx, vol: int):
        if not 1 <= vol <= 100:
            return await ctx.send(embed=_ze("❌  Invalid", [f"**`»`** Volume must be between 1–100."], color=0xED4245))
        player = self._player(ctx.guild.id)
        player.volume = vol / 100
        if player.voice and player.voice.source:
            player.voice.source.volume = player.volume
        await ctx.send(embed=_ze("✅  Volume Set", [f"**`»`** Volume set to **{vol}%** 🔊"], color=0x57F287))

    # ── LOOP ──────────────────────────────────────────────────────────────────
    @commands.command(name="loop", help="Toggle loop for current song")
    async def loop(self, ctx):
        player = self._player(ctx.guild.id)
        player.loop = not player.loop
        state = "enabled 🔁" if player.loop else "disabled"
        await ctx.send(embed=_ze("✅  Loop Updated", [f"**`»`** Loop is now **{state}**."], color=0x57F287))

    # ── SHUFFLE ───────────────────────────────────────────────────────────────
    @commands.command(name="shuffle", help="Shuffle the queue")
    async def shuffle(self, ctx):
        import random
        player = self._player(ctx.guild.id)
        if len(player.queue) < 2:
            return await ctx.send(embed=_ze("❌  Too Short", [f"**`»`** Need at least 2 songs to shuffle."], color=0xED4245))
        random.shuffle(player.queue)
        await ctx.send(embed=_ze("✅  Queue Shuffled", [f"**`»`** 🔀 Shuffled **{len(player.queue)}** songs."], color=0x57F287))

    # ── REMOVE ────────────────────────────────────────────────────────────────
    @commands.command(name="remove", help="Remove a song from queue by position")
    async def remove(self, ctx, position: int):
        player = self._player(ctx.guild.id)
        if not 1 <= position <= len(player.queue):
            return await ctx.send(embed=_ze("❌  Invalid Position", [f"**`»`** Queue has **{len(player.queue)}** songs."], color=0xED4245))
        removed = player.queue.pop(position - 1)
        await ctx.send(embed=_ze("✅  Removed", [f"**`»`** Removed **{removed.title}** from the queue."], color=0x57F287))


async def setup(bot):
    await bot.add_cog(Music(bot))
