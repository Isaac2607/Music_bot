import json
import asyncio
import random
import aiohttp
import discord
from discord.ext import commands
from dot.env import load_dotenv
import os

# ============================================
# Cargar variables de entorno
# ============================================
load_dotenv()  # Carga DISCORD_TOKEN desde .env
TOKEN = os.getenv("DISCORD_TOKEN")

# ============================================
# Configuración del bot
# ============================================
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)
API_URL = "https://itunes.apple.com/search"

# ============================================
# Cola de voz y función de TTS
# ============================================
voice_queue = asyncio.Queue()

def speak_text(text: str):
    """Texto a voz usando pyttsx3 con nueva instancia cada vez."""
    import pyttsx3
    engine = pyttsx3.init()
    engine.setProperty("rate", 120)
    voices = engine.getProperty("voices")
    if voices:
        engine.setProperty("voice", voices[0].id)
    engine.say(text)
    engine.runAndWait()
    engine.stop()

async def voice_worker():
    """Consume frases de la cola y las reproduce en orden."""
    loop = asyncio.get_running_loop()
    while True:
        text = await voice_queue.get()
        await loop.run_in_executor(None, speak_text, text)
        voice_queue.task_done()
        await asyncio.sleep(0)

# ============================================
# Funciones auxiliares
# ============================================
async def fetch_json(params: dict):
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(API_URL, params=params, timeout=10) as resp:
                resp.raise_for_status()
                return await resp.json()
    except Exception as e:
        print("Error API:", e)
        return None

def parse_args(args: str):
    args = args.strip()
    if not args:
        return "RANDOM", 1
    parts = args.split()
    if len(parts) == 1 and parts[0].isdigit():
        return "RANDOM", int(parts[0])
    if parts[-1].isdigit():
        return " ".join(parts[:-1]) or "RANDOM", int(parts[-1])
    return args, 1

def song_embed(song):
    embed = discord.Embed(
        title=f"🎵 {song['trackName']}",
        description=f"👤 {song['artistName']}\n[Escuchar en iTunes]({song.get('trackViewUrl', '#')})",
        color=discord.Color.blurple()
    )
    if song.get("artworkUrl100"):
        embed.set_thumbnail(url=song["artworkUrl100"])
    return embed

# ============================================
# Comandos
# ============================================
@bot.command()
async def music(ctx, *, args=""):
    genre, count = parse_args(args)
    data = await fetch_json({"term": "music", "media": "music", "limit": 200})
    if not data or "results" not in data:
        return await ctx.send("❌ Error al conectar con iTunes.")

    songs = data["results"]

    if genre.upper() == "RANDOM":
        genres = sorted({s.get("primaryGenreName") for s in songs if s.get("primaryGenreName")})
        genre = random.choice(genres)
        await ctx.send(f"🎲 Género aleatorio: **{genre}**")

    results = [s for s in songs if s.get("trackName") and s.get("artistName") and s.get("primaryGenreName","").lower() == genre.lower()]
    if not results:
        return await ctx.send(f"❌ No encontré canciones de **{genre}**.")

    selected = random.sample(results, min(count, len(results)))
    await ctx.send(f"🎧 Encontrando {len(selected)} canción(es) de **{genre}**...")

    for song in selected:
        await ctx.send(embed=song_embed(song))
        await voice_queue.put(f"Reproduciendo {song['trackName']} de {song['artistName']}.")

@bot.command()
async def genres(ctx):
    data = await fetch_json({"term": "music", "media": "music", "limit": 150})
    if not data or "results" not in data:
        return await ctx.send("❌ Error al conectar con iTunes.")
    genres = sorted({s.get("primaryGenreName") for s in data["results"] if s.get("primaryGenreName")})
    embed = discord.Embed(title="🎶 Géneros encontrados", description=", ".join(genres), color=discord.Color.green())
    await ctx.send(embed=embed)

@bot.command()
async def command(ctx):
    cmds = ", ".join(cmd.name for cmd in bot.commands)
    await ctx.send(f"📜 Comandos disponibles: {cmds}")

# ============================================
# Evento on_ready
# ============================================
@bot.event
async def on_ready():
    print(f"✅ Bot conectado como {bot.user}")
    if not hasattr(bot, 'voice_worker_started'):
        asyncio.create_task(voice_worker())
        bot.voice_worker_started = True
    await bot.change_presence(activity=discord.Game(name="🎵 !music"))

# ============================================
# Ejecución del bot
# ============================================
if __name__ == "__main__":
    if not TOKEN:
        print("❌ No se encontró el token en el archivo .env")
    else:
        bot.run(TOKEN)
