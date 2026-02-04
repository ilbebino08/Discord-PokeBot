import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import json
import os
from dotenv import load_dotenv
from gtts import gTTS
import tempfile

# Carica le variabili d'ambiente dal file .env
load_dotenv()

# Intents necessari
intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.voice_states = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# File per salvare le preferenze e stato poke
PREFERENCES_FILE = "preferences.json"
POKE_STATUS_FILE = "poke_status.json"
POKE_BLOCKS_FILE = "poke_blocks.json"
TORTURE_PERMS_FILE = "torture_permissions.json"
USER_LANGUAGES_FILE = "user_languages.json"
GUILD_SETTINGS_FILE = "guild_settings.json"
NICKNAMES_FILE = "nicknames.json"
LANGUAGES_DIR = "languages"

# Dizionario per tracciare i poke attivi (per supportare poke paralleli e torture)
active_pokes = {}  # {user_id: [tasks]} - lista per permettere poke multipli
active_tortures = {}  # {user_id: task}

# Carica o inizializza i dati
def load_json(filename):
    if os.path.exists(filename):
        with open(filename, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_json(filename, data):
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

# Carica tutte le lingue disponibili
def load_languages():
    langs = {}
    if not os.path.exists(LANGUAGES_DIR):
        os.makedirs(LANGUAGES_DIR)
        return langs
    
    for filename in os.listdir(LANGUAGES_DIR):
        if filename.endswith('.json'):
            lang_code = filename[:-5]  # Rimuove .json
            with open(os.path.join(LANGUAGES_DIR, filename), 'r', encoding='utf-8') as f:
                langs[lang_code] = json.load(f)
    return langs

poke_status_data = load_json(POKE_STATUS_FILE)  # {user_id: {"disabled": bool, "until": timestamp}}
preferences_data = load_json(PREFERENCES_FILE)
poke_blocks_data = load_json(POKE_BLOCKS_FILE)  # {user_id: {blocked_user_id: {"until": timestamp or None}}}
torture_permissions = load_json(TORTURE_PERMS_FILE)  # {user_id: True}
languages = load_languages()  # Tutte le traduzioni
user_languages = load_json(USER_LANGUAGES_FILE)  # {user_id: "it" | "en"}
guild_settings = load_json(GUILD_SETTINGS_FILE)  # {guild_id: {"language": "it"}}
user_nicknames = load_json(NICKNAMES_FILE)  # {user_id: "nickname"}

# Funzione per ottenere la lingua del server
def get_guild_language(guild_id):
    """Ottiene la lingua configurata per il server (default: italiano)"""
    return guild_settings.get(str(guild_id), {}).get("language", "it")

# Funzione per ottenere il testo tradotto
def t(user_id, key, **kwargs):
    """Ottiene la traduzione per l'utente specificato"""
    lang = user_languages.get(str(user_id), "it")  # Default: italiano
    text = languages.get(lang, {}).get(key, languages.get("it", {}).get(key, key))
    return text.format(**kwargs) if kwargs else text

# Funzione per ottenere il nome dell'utente (soprannome o display_name)
def get_user_name(user):
    """Ottiene il soprannome personalizzato o il display_name dell'utente"""
    user_id = str(user.id)
    return user_nicknames.get(user_id, user.display_name)

# Task per controllare periodicamente il nickname del bot
async def nickname_checker():
    """Controlla ogni 5 minuti che il bot abbia il nickname corretto"""
    await bot.wait_until_ready()
    while not bot.is_closed():
        try:
            for guild in bot.guilds:
                # Controlla se ci sono poke o torture attivi
                has_active_operations = bool(active_pokes or active_tortures)
                
                # Se non ci sono operazioni attive, ripristina il nome
                if not has_active_operations:
                    try:
                        if guild.me.nick != "Poke Bot":
                            await guild.me.edit(nick="Poke Bot")
                            print(f"🔄 Nickname ripristinato su {guild.name}")
                    except discord.Forbidden:
                        pass  # Ignora se non ha permessi
                    except Exception as e:
                        print(f"⚠️ Errore ripristino nickname su {guild.name}: {e}")
        except Exception as e:
            print(f"❌ Errore nel nickname checker: {e}")
        
        # Aspetta 5 minuti prima del prossimo controllo
        await asyncio.sleep(300)

# Funzione helper per ottenere localizzazioni dei comandi
def get_localized_text(key):
    """Restituisce un dizionario con tutte le traduzioni disponibili per un testo"""
    # Mapping codici lingua → discord.Locale (solo quelli che esistono)
    locale_map = {
        "it": discord.Locale.italian,
        "en": discord.Locale.american_english,
        "es": discord.Locale.spain_spanish,
        "fr": discord.Locale.french,
        "de": discord.Locale.german,
        "pt": discord.Locale.brazil_portuguese,
        "ru": discord.Locale.russian,
        "ja": discord.Locale.japanese,
        "zh": discord.Locale.chinese,
        "ko": discord.Locale.korean,
        "tr": discord.Locale.turkish,
        "pl": discord.Locale.polish,
        "nl": discord.Locale.dutch,
        "sv": discord.Locale.swedish,
        "cs": discord.Locale.czech,
        "fi": discord.Locale.finnish,
        "da": discord.Locale.danish,
        "no": discord.Locale.norwegian,
        "uk": discord.Locale.ukrainian,
        "ro": discord.Locale.romanian,
        "bg": discord.Locale.bulgarian,
        "hr": discord.Locale.croatian,
        "th": discord.Locale.thai,
        "vi": discord.Locale.vietnamese,
        "hi": discord.Locale.hindi
    }
    
    result = {}
    for lang_code, lang_data in languages.items():
        if key in lang_data and lang_code in locale_map:
            result[locale_map[lang_code]] = lang_data[key]
    return result

@bot.event
async def on_ready():
    print(f'\n✅ {bot.user} è online!')
    print(f'📊 Bot connesso a {len(bot.guilds)} server')
    
    # Mostra i server a cui è connesso
    for guild in bot.guilds:
        print(f'   - {guild.name} (ID: {guild.id})')
    
    # Avvia il task di controllo nickname
    bot.loop.create_task(nickname_checker())
    
    # Applica localizzazioni automatiche a tutti i comandi
    print('\n🌐 Applicazione localizzazioni comandi...')
    for command in bot.tree.get_commands():
        # Localizza descrizione comando
        desc_key = f"cmd_{command.name}_desc"
        command.description_localizations = get_localized_text(desc_key)
        
        # Localizza parametri
        for param in command.parameters:
            param_key = f"cmd_{command.name}_{param.name}"
            param.description_localizations = get_localized_text(param_key)
    
    print(f'✅ Localizzazioni applicate per {len(languages)} lingue')
    
    print('\n🔄 Sincronizzazione comandi slash...')
    try:
        # Sincronizza globalmente
        synced_global = await bot.tree.sync()
        print(f'✅ Sincronizzati {len(synced_global)} comandi slash globalmente')
        
        # Elenca i comandi sincronizzati
        print('\n📝 Comandi disponibili:')
        for cmd in synced_global:
            print(f'   /{cmd.name} - {cmd.description}')
        
        print('\n💡 I comandi saranno disponibili entro 1 ora (sincronizzazione globale)')
        print('   Se hai fretta, usa /sync_commands per sincronizzazione immediata nel server')
        print('\n🎉 Bot pronto per l\'uso!\n')
        
    except Exception as e:
        print(f'❌ Errore nella sincronizzazione: {e}')
        print('⚠️  Verifica che il bot abbia il permesso "applications.commands"')

# Sistema PokeRoom - Gestione canali vocali dinamici
@bot.event
async def on_voice_state_update(member, before, after):
    # Controlla se l'utente è entrato in un canale vocale
    if after.channel and after.channel.name == "➕ Nuovo poke room":
        guild = member.guild
        category = after.channel.category
        
        try:
            # Crea un nuovo canale vocale privato
            overwrites = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False, connect=False),
                member: discord.PermissionOverwrite(view_channel=True, connect=True, speak=True, stream=True),
                guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, move_members=True)
            }
            
            # Conta quanti PokeRoom esistono già per numerarli
            existing_rooms = [ch for ch in guild.voice_channels if ch.name.startswith(f"{member.display_name}'s PokeRoom")]
            room_number = len(existing_rooms) + 1 if existing_rooms else ""
            room_name = f"{member.display_name}'s PokeRoom{' ' + str(room_number) if room_number else ''}"
            
            # Crea il canale nella stessa categoria
            new_channel = await guild.create_voice_channel(
                name=room_name,
                category=category,
                overwrites=overwrites,
                reason=f"PokeRoom creata per {member.display_name}"
            )
            
            # Sposta l'utente nel nuovo canale
            await member.move_to(new_channel)
            
            print(f"✅ PokeRoom creata: {new_channel.name} per {member.display_name}")
            
        except discord.Forbidden:
            print(f"❌ Permessi insufficienti per creare canali vocali per {member.display_name}")
        except Exception as e:
            print(f"❌ Errore nella creazione PokeRoom: {e}")
    
    # Elimina il canale se diventa vuoto e il nome contiene "PokeRoom"
    if before.channel and "pokeroom" in before.channel.name.lower() and before.channel.name != "➕ Nuovo poke room":
        if len(before.channel.members) == 0:
            try:
                await before.channel.delete(reason="PokeRoom vuota - eliminazione automatica")
                print(f"🗑️  PokeRoom eliminata: {before.channel.name}")
            except discord.Forbidden:
                print(f"❌ Permessi insufficienti per eliminare {before.channel.name}")
            except Exception as e:
                print(f"❌ Errore nell'eliminazione PokeRoom: {e}")

# Comando per disabilitare i poke
@bot.tree.command(name="disable_poke", description="Disable pokes")
@app_commands.describe(duration="Duration in minutes")
async def disable_poke(interaction: discord.Interaction, duration: int = 30):
    user_id = str(interaction.user.id)
    
    if duration < 1:
        await interaction.response.send_message(t(user_id, "disable_poke_min_duration"), ephemeral=True)
        return
    
    if duration > 1440:  # Max 24 ore
        await interaction.response.send_message(t(user_id, "disable_poke_max_duration"), ephemeral=True)
        return
    
    import time
    until_timestamp = time.time() + (duration * 60)
    
    poke_status_data[user_id] = {
        "disabled": True,
        "until": until_timestamp
    }
    save_json(POKE_STATUS_FILE, poke_status_data)
    
    await interaction.response.send_message(
        t(user_id, "disable_poke_success", duration=duration),
        ephemeral=True
    )

# Comando per riabilitare i poke
@bot.tree.command(name="enable_poke", description="Enable pokes")
async def enable_poke(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    
    if user_id in poke_status_data:
        del poke_status_data[user_id]
        save_json(POKE_STATUS_FILE, poke_status_data)
        await interaction.response.send_message(t(user_id, "enable_poke_success"), ephemeral=True)
    else:
        await interaction.response.send_message(t(user_id, "enable_poke_already"), ephemeral=True)

# Comando per impostare la lingua
@bot.tree.command(name="set_language", description="Imposta la tua lingua / Set your language")
@app_commands.describe(language="Scegli la lingua / Choose language")
@app_commands.choices(language=[
    app_commands.Choice(name="Italiano 🇮🇹", value="it"),
    app_commands.Choice(name="English 🇬🇧", value="en")
])
async def set_language(interaction: discord.Interaction, language: app_commands.Choice[str]):
    user_id = str(interaction.user.id)
    user_languages[user_id] = language.value
    save_json(USER_LANGUAGES_FILE, user_languages)
    
    await interaction.response.send_message(t(user_id, "language_set"), ephemeral=True)

# Comando per impostare il soprannome personalizzato
@bot.tree.command(name="set_nickname", description="Set nickname")
@app_commands.describe(nickname="Nickname to use")
async def set_nickname(interaction: discord.Interaction, nickname: str = None):
    user_id = str(interaction.user.id)
    
    if nickname is None or nickname.strip() == "":
        # Rimuovi il soprannome
        if user_id in user_nicknames:
            del user_nicknames[user_id]
            save_json(NICKNAMES_FILE, user_nicknames)
            await interaction.response.send_message(t(user_id, "nickname_removed"), ephemeral=True)
        else:
            await interaction.response.send_message(t(user_id, "nickname_not_set"), ephemeral=True)
        return
    
    # Valida il soprannome
    if len(nickname) > 32:
        await interaction.response.send_message(t(user_id, "nickname_too_long"), ephemeral=True)
        return
    
    if len(nickname) < 2:
        await interaction.response.send_message(t(user_id, "nickname_too_short"), ephemeral=True)
        return
    
    # Salva il soprannome
    user_nicknames[user_id] = nickname.strip()
    save_json(NICKNAMES_FILE, user_nicknames)
    
    await interaction.response.send_message(
        t(user_id, "nickname_set", nickname=nickname.strip()),
        ephemeral=True
    )

# Comando per impostare la lingua dell'intero server (solo admin)
@bot.tree.command(name="set_server_language", description="Set server language")
@app_commands.describe(language="Language")
@app_commands.choices(language=[
    app_commands.Choice(name="Italiano 🇮🇹", value="it"),
    app_commands.Choice(name="English 🇬🇧", value="en")
])
async def set_server_language(interaction: discord.Interaction, language: app_commands.Choice[str]):
    # Verifica permessi admin
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Only administrators can change server language!", ephemeral=True)
        return
    
    guild_id = str(interaction.guild.id)
    
    if guild_id not in guild_settings:
        guild_settings[guild_id] = {}
    
    guild_settings[guild_id]["language"] = language.value
    save_json(GUILD_SETTINGS_FILE, guild_settings)
    
    lang_names = {"it": "Italiano 🇮🇹", "en": "English 🇬🇧"}
    await interaction.response.send_message(
        f"✅ Server language set to **{lang_names.get(language.value, language.value)}**!\n"
        f"This affects bot name and non-localizable content.",
        ephemeral=True
    )

# Comando per bloccare un utente specifico
@bot.tree.command(name="block_poke", description="Block pokes")
@app_commands.describe(
    user="User to block",
    duration="Duration"
)
async def block_poke(interaction: discord.Interaction, user: discord.User, duration: int = None):
    user_id = str(interaction.user.id)
    blocked_id = str(user.id)
    
    if user_id == blocked_id:
        await interaction.response.send_message(t(user_id, "block_poke_self"), ephemeral=True)
        return
    
    if user_id not in poke_blocks_data:
        poke_blocks_data[user_id] = {}
    
    import time
    until_timestamp = None
    
    if duration is not None:
        if duration < 1:
            await interaction.response.send_message(t(user_id, "block_poke_min_duration"), ephemeral=True)
            return
        if duration > 43200:  # Max 30 giorni
            await interaction.response.send_message(t(user_id, "block_poke_max_duration"), ephemeral=True)
            return
        until_timestamp = time.time() + (duration * 60)
    
    poke_blocks_data[user_id][blocked_id] = {"until": until_timestamp}
    save_json(POKE_BLOCKS_FILE, poke_blocks_data)
    
    if duration:
        await interaction.response.send_message(
            t(user_id, "block_poke_success_temp", user=user.display_name, duration=duration),
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            t(user_id, "block_poke_success_perm", user=user.display_name),
            ephemeral=True
        )

# Comando per sbloccare un utente specifico
@bot.tree.command(name="unblock_poke", description="Unblock pokes")
@app_commands.describe(user="User to unblock")
async def unblock_poke(interaction: discord.Interaction, user: discord.User):
    user_id = str(interaction.user.id)
    blocked_id = str(user.id)
    
    if user_id not in poke_blocks_data or blocked_id not in poke_blocks_data[user_id]:
        await interaction.response.send_message(
            t(user_id, "unblock_poke_not_blocked", user=user.display_name),
            ephemeral=True
        )
        return
    
    del poke_blocks_data[user_id][blocked_id]
    if not poke_blocks_data[user_id]:  # Rimuovi la chiave se vuota
        del poke_blocks_data[user_id]
    save_json(POKE_BLOCKS_FILE, poke_blocks_data)
    
    await interaction.response.send_message(
        t(user_id, "unblock_poke_success", user=user.display_name),
        ephemeral=True
    )

# Comando per vedere la lista blocchi
@bot.tree.command(name="blocked_list", description="Blocked list")
async def blocked_list(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    
    if user_id not in poke_blocks_data or not poke_blocks_data[user_id]:
        await interaction.response.send_message(t(user_id, "blocked_list_empty"), ephemeral=True)
        return
    
    import time
    blocked = []
    expired_blocks = []
    
    for blocked_id, block_info in poke_blocks_data[user_id].items():
        until = block_info["until"]
        
        # Controlla se il blocco è scaduto
        if until is not None and until < time.time():
            expired_blocks.append(blocked_id)
            continue
        
        try:
            user = await bot.fetch_user(int(blocked_id))
            if until is None:
                blocked.append(f"• {user.display_name} - **{t(user_id, 'blocked_list_permanent')}**")
            else:
                remaining = int((until - time.time()) / 60)
                blocked.append(f"• {user.display_name} - **{remaining} {t(user_id, 'cmd_disable_poke_duration').split('(')[0].strip().lower()}**")
        except:
            blocked.append(f"• Utente ID: {blocked_id} (non trovato)")
    
    # Rimuovi i blocchi scaduti
    for blocked_id in expired_blocks:
        del poke_blocks_data[user_id][blocked_id]
    if not poke_blocks_data[user_id]:
        del poke_blocks_data[user_id]
    if expired_blocks:
        save_json(POKE_BLOCKS_FILE, poke_blocks_data)
    
    if not blocked:
        await interaction.response.send_message(t(user_id, "blocked_list_no_active"), ephemeral=True)
        return
    
    embed = discord.Embed(
        title=t(user_id, "blocked_list_title"),
        description="\n".join(blocked),
        color=discord.Color.red()
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

# Comando per vedere lo stato dei poke
@bot.tree.command(name="poke_status", description="Poke status")
async def poke_status_cmd(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    
    if user_id not in poke_status_data:
        await interaction.response.send_message(t(user_id, "poke_status_enabled"), ephemeral=True)
        return
    
    import time
    status = poke_status_data[user_id]
    
    if status["disabled"]:
        remaining = int((status["until"] - time.time()) / 60)
        if remaining <= 0:
            # Rimuovi lo stato scaduto
            del poke_status_data[user_id]
            save_json(POKE_STATUS_FILE, poke_status_data)
            await interaction.response.send_message(t(user_id, "poke_status_enabled"), ephemeral=True)
        else:
            await interaction.response.send_message(
                t(user_id, "poke_status_disabled", minutes=remaining),
                ephemeral=True
            )
    else:
        await interaction.response.send_message(t(user_id, "poke_status_enabled"), ephemeral=True)

# Comando per impostare la preferenza di poke
@bot.tree.command(name="poke_preference", description="Poke preference")
@app_commands.describe(mode="Mode")
@app_commands.choices(mode=[
    app_commands.Choice(name="Singolo (entra una volta)", value="single"),
    app_commands.Choice(name="Spam (entra ed esce più volte)", value="spam"),
    app_commands.Choice(name="TTS (messaggio vocale)", value="tts")
])
async def poke_preference(interaction: discord.Interaction, mode: app_commands.Choice[str]):
    user_id = str(interaction.user.id)
    preferences_data[user_id] = mode.value
    save_json(PREFERENCES_FILE, preferences_data)
    
    mode_keys = {"single": "poke_mode_single", "spam": "poke_mode_spam", "tts": "poke_mode_tts"}
    mode_key = mode_keys.get(mode.value, "poke_mode_spam")
    await interaction.response.send_message(t(user_id, "poke_preference_set", mode=t(user_id, mode_key)), ephemeral=True)

# Comando principale per pokare
@bot.tree.command(name="poke", description="Poke user")
@app_commands.describe(user="User")
async def poke(interaction: discord.Interaction, user: discord.User):
    poker_id = str(interaction.user.id)
    target_id = str(user.id)
    
    # Controlla se l'utente che pokka è admin (gli admin possono sempre pokare)
    is_admin = interaction.user.guild_permissions.administrator
    
    if not is_admin:
        # Controlla se l'utente target ha disabilitato i poke
        if target_id in poke_status_data:
            import time
            status = poke_status_data[target_id]
            if status["disabled"]:
                remaining = int((status["until"] - time.time()) / 60)
                if remaining > 0:
                    await interaction.response.send_message(
                        f"🔕 {user.display_name} ha disabilitato i poke!\n"
                        f"Riprova tra **{remaining} minuti**.",
                        ephemeral=True
                    )
                    return
                else:
                    # Rimuovi lo stato scaduto
                    del poke_status_data[target_id]
                    save_json(POKE_STATUS_FILE, poke_status_data)
        
        # Controlla se il target ha bloccato questo specifico utente
        if target_id in poke_blocks_data and poker_id in poke_blocks_data[target_id]:
            import time
            block_info = poke_blocks_data[target_id][poker_id]
            until = block_info["until"]
            
            # Se il blocco è temporaneo, controlla se è scaduto
            if until is not None:
                remaining = int((until - time.time()) / 60)
                if remaining > 0:
                    await interaction.response.send_message(
                        f"🚫 {user.display_name} ti ha bloccato!\n"
                        f"Riprova tra **{remaining} minuti**.",
                        ephemeral=True
                    )
                    return
                else:
                    # Rimuovi il blocco scaduto
                    del poke_blocks_data[target_id][poker_id]
                    if not poke_blocks_data[target_id]:
                        del poke_blocks_data[target_id]
                    save_json(POKE_BLOCKS_FILE, poke_blocks_data)
            else:
                # Blocco permanente
                await interaction.response.send_message(
                    f"🚫 {user.display_name} ti ha bloccato permanentemente!",
                    ephemeral=True
                )
                return
    
    # Trova il membro nel server
    member = interaction.guild.get_member(user.id)
    if not member:
        await interaction.response.send_message(t(poker_id, "poke_user_not_in_server", user=user.display_name), ephemeral=True)
        return
    
    # Controlla se l'utente ha lo status "Non disturbare" (solo se non è admin)
    if not is_admin and member.status == discord.Status.dnd:
        await interaction.response.send_message(
            t(poker_id, "poke_user_dnd", user=user.display_name),
            ephemeral=True
        )
        return
    
    # Controlla se è in una voice channel
    if not member.voice or not member.voice.channel:
        await interaction.response.send_message(t(poker_id, "poke_user_not_in_voice", user=user.display_name), ephemeral=True)
        return
    
    target_channel = member.voice.channel
    
    # Controlla se l'utente è mutato o sordato e se ci sono altre persone nel canale
    is_muted_or_deafened = member.voice.self_mute or member.voice.self_deaf or member.voice.mute or member.voice.deaf
    others_in_channel = len([m for m in target_channel.members if m.id != member.id]) > 0
    
    # Se l'utente è mutato/sordato e ci sono altri nel canale, creiamo un canale privato temporaneo
    temp_channel = None
    should_move_back = False
    
    if is_muted_or_deafened and others_in_channel:
        try:
            # Crea un canale temporaneo privato
            overwrites = {
                interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False, connect=False),
                member: discord.PermissionOverwrite(view_channel=True, connect=True),
                interaction.guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, move_members=True)
            }
            temp_channel = await interaction.guild.create_voice_channel(
                name=f"🔇 Poke privato - {member.display_name}",
                category=target_channel.category,
                overwrites=overwrites,
                reason="Poke in canale privato per non disturbare gli altri"
            )
            # Sposta l'utente nel canale temporaneo
            await member.move_to(temp_channel)
            target_channel = temp_channel
            should_move_back = True
        except Exception as e:
            print(f"⚠️  Non è stato possibile creare canale privato: {e}")
    
    # Ottieni la preferenza dell'utente target (default: tts)
    preference = preferences_data.get(target_id, "tts")
    
    # Ottieni i nomi da usare
    poker_name = get_user_name(interaction.user)  # Nickname per chi pokka
    target_name = get_user_name(user)  # Nickname per il TTS
    
    await interaction.response.send_message(t(poker_id, "poke_poking", user=user.display_name), ephemeral=True)
    
    # Cambia il nome del bot temporaneamente
    original_name = interaction.guild.me.nick
    guild_lang = get_guild_language(interaction.guild.id)
    poked_by_text = languages.get(guild_lang, {}).get("poked_by", "poked by")
    new_name = f"{poked_by_text} {poker_name}"
    
    try:
        await interaction.guild.me.edit(nick=new_name)
        print(f"🔄 Nome bot cambiato in '{new_name}'")
    except Exception as e:
        print(f"⚠️ Errore nel cambiare nome bot: {e}")
    
    # Salva il canale originale per riportare l'utente
    original_channel = member.voice.channel if should_move_back else None
    
    # Crea un task per il poke in modo che possa essere eseguito in parallelo
    async def execute_poke():
        print(f"🎯 Inizio esecuzione poke su {target_name} da {poker_name}")
        try:
            # Invia messaggio privato all'utente pokkato
            try:
                await user.send(t(target_id, "poke_dm_message", poker=poker_name))
            except discord.Forbidden:
                # L'utente ha i DM disabilitati
                pass
            except Exception:
                pass
            
            # Trova il canale testuale associato alla voice channel (se esiste)
            text_channel = None
            # Cerca un canale testuale con lo stesso nome o nella stessa categoria
            if target_channel.category:
                for channel in target_channel.category.text_channels:
                    if channel.name.lower() == target_channel.name.lower() or \
                       channel.name.lower().replace('-', '') == target_channel.name.lower().replace('-', ''):
                        text_channel = channel
                        break
            
            # Se non trovato, usa il primo canale testuale della categoria
            if not text_channel and target_channel.category:
                text_channels = target_channel.category.text_channels
                if text_channels:
                    text_channel = text_channels[0]
            
            # Invia messaggio nella chat testuale
            if text_channel:
                try:
                    await text_channel.send(t(target_id, "poke_chat_message", user=target_name, poker=poker_name))
                except discord.Forbidden:
                    # Il bot non ha permessi per scrivere
                    pass
                except Exception:
                    pass
            
            if preference == "single":
                # Modalità singola: entra una volta
                # Verifica che l'utente sia ancora connesso
                current_member = interaction.guild.get_member(user.id)
                if current_member and current_member.voice and current_member.voice.channel:
                    voice_client = await target_channel.connect()
                    await asyncio.sleep(0.5)
                    await voice_client.disconnect()
                else:
                    print(f"⚠️ {user.display_name} si è disconnesso durante il poke")
            
            elif preference == "tts":
                # Modalità TTS: entra e dice vocalmente chi ha pokkato
                current_member = interaction.guild.get_member(user.id)
                if current_member and current_member.voice and current_member.voice.channel:
                    try:
                        # Ottieni la lingua dell'utente target per il TTS
                        target_lang = user_languages.get(target_id, "it")
                        lang_code = "it" if target_lang == "it" else "en"
                        
                        # Genera il messaggio TTS
                        tts_text = t(target_id, "tts_message", poker=poker_name)
                        
                        # Crea file audio temporaneo
                        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp_file:
                            tts_path = tmp_file.name
                        
                        # Genera TTS con velocità aumentata usando tld
                        # tld='com.au' fornisce una voce più veloce e naturale
                        tts = gTTS(text=tts_text, lang=lang_code, slow=False, tld='com.au')
                        tts.save(tts_path)
                        
                        # Connetti e riproduci
                        voice_client = await target_channel.connect()
                        audio_source = discord.FFmpegPCMAudio(tts_path)
                        voice_client.play(audio_source)
                        
                        # Aspetta che finisca la riproduzione
                        while voice_client.is_playing():
                            await asyncio.sleep(0.1)
                        
                        await voice_client.disconnect()
                        
                        # Elimina il file temporaneo
                        try:
                            os.remove(tts_path)
                        except:
                            pass
                    except Exception as e:
                        print(f"❌ Errore durante TTS: {e}")
                        # Fallback: modalità singola
                        try:
                            voice_client = await target_channel.connect()
                            await asyncio.sleep(0.5)
                            await voice_client.disconnect()
                        except:
                            pass
                else:
                    print(f"⚠️ {user.display_name} si è disconnesso durante il poke")
            
            else:  # spam
                # Modalità spam: entra ed esce 5 volte
                for i in range(5):
                    # Verifica che l'utente sia ancora connesso prima di ogni ciclo
                    current_member = interaction.guild.get_member(user.id)
                    if not current_member or not current_member.voice or not current_member.voice.channel:
                        print(f"⚠️ {user.display_name} si è disconnesso durante il poke (ciclo {i+1})")
                        break
                    
                    voice_client = await target_channel.connect()
                    await asyncio.sleep(0.3)
                    await voice_client.disconnect()
                    await asyncio.sleep(0.2)
        
        except discord.errors.ClientException as e:
            print(f"⚠️ Bot occupato durante poke: {e}")
        except Exception as e:
            print(f"❌ Errore durante poke: {e}")
        finally:
            # Aspetta un momento per assicurarsi che il poke sia completato
            await asyncio.sleep(0.5)
            
            print(f"🧹 Finally block eseguito per poke su {target_name}")
            
            # Ottieni il task corrente per poterlo identificare e rimuovere
            current_task = asyncio.current_task()
            
            # Rimuovi il task corrente dalla lista dei poke attivi
            if target_id in active_pokes:
                # Rimuovi QUESTO task specifico dalla lista
                active_pokes[target_id] = [t for t in active_pokes[target_id] if t != current_task]
                if not active_pokes[target_id]:
                    del active_pokes[target_id]
            
            # Ripristina il nome solo se non ci sono altri poke attivi su questo utente E non ci sono torture attive
            has_active_pokes = target_id in active_pokes and active_pokes[target_id]
            has_active_torture = target_id in active_tortures
            
            print(f"📊 Stato: active_pokes={has_active_pokes}, active_torture={has_active_torture}")
            
            if not has_active_pokes and not has_active_torture:
                try:
                    await interaction.guild.me.edit(nick="Poke Bot")
                    print(f"🔄 Nome bot ripristinato a 'Poke Bot'")
                except Exception as e:
                    print(f"⚠️ Errore nel ripristinare nome bot: {e}")
                
                # Aggiorna il messaggio per confermare il completamento
                try:
                    await interaction.edit_original_response(content=t(poker_id, "poke_completed", user=user.display_name))
                except Exception as e:
                    print(f"⚠️ Errore nell'aggiornare messaggio: {e}")
                
            else:
                print(f"⏭️ Nome bot NON ripristinato (ci sono operazioni attive)")
                
                # Riporta l'utente nel canale originale se era stato spostato
                if should_move_back and original_channel:
                    try:
                        await member.move_to(original_channel)
                    except:
                        pass
                
                # Elimina il canale temporaneo
                if temp_channel:
                    try:
                        await asyncio.sleep(1)  # Aspetta un attimo prima di eliminare
                        await temp_channel.delete(reason="Poke completato")
                    except:
                        pass
    
    # Aggiungi il task alla lista dei poke attivi
    task = asyncio.create_task(execute_poke())
    if target_id not in active_pokes:
        active_pokes[target_id] = []
    active_pokes[target_id].append(task)

# Comando per configurare il sistema PokeRoom
@bot.tree.command(name="setup_pokeroom", description="Setup PokeRoom")
async def setup_pokeroom(interaction: discord.Interaction):
    # Verifica che l'utente sia admin
    if not interaction.user.guild_permissions.administrator:
        user_id = str(interaction.user.id)
        await interaction.response.send_message(t(user_id, "setup_pokeroom_admin_only"), ephemeral=True)
        return
    
    user_id = str(interaction.user.id)
    guild = interaction.guild
    await interaction.response.send_message(t(user_id, "setup_pokeroom_creating"), ephemeral=True)
    
    try:
        # Controlla se esiste già una categoria "PokeMe" o il canale
        existing_channel = discord.utils.get(guild.voice_channels, name="➕ Nuovo poke room")
        if existing_channel:
            category_name = existing_channel.category.name if existing_channel.category else 'nessuna categoria'
            await interaction.followup.send(
                t(user_id, "setup_pokeroom_exists", category=category_name),
                ephemeral=True
            )
            return
        
        # Cerca o crea la categoria "PokeMe"
        category = discord.utils.get(guild.categories, name="PokeMe")
        if not category:
            category = await guild.create_category(
                name="PokeMe",
                reason="Setup sistema PokeRoom"
            )
        
        # Crea il canale vocale "➕ Nuovo poke room"
        new_channel = await guild.create_voice_channel(
            name="➕ Nuovo poke room",
            category=category,
            reason="Setup sistema PokeRoom"
        )
        
        await interaction.followup.send(
            t(user_id, "setup_pokeroom_success", category=category.name, channel=new_channel.name),
            ephemeral=True
        )
        
    except discord.Forbidden:
        await interaction.followup.send(
            t(user_id, "setup_pokeroom_no_perms"),
            ephemeral=True
        )
    except Exception as e:
        await interaction.followup.send(t(user_id, "setup_pokeroom_error", error=str(e)), ephemeral=True)

# Comando di aiuto (versione dinamica per admin e utenti normali)
@bot.tree.command(name="poke_help", description="Help")
async def poke_help(interaction: discord.Interaction):
    is_admin = interaction.user.guild_permissions.administrator
    user_id = str(interaction.user.id)
    has_torture_perm = is_admin or user_id in torture_permissions
    
    title = t(user_id, "help_title_admin") if is_admin else t(user_id, "help_title")
    
    embed = discord.Embed(
        title=title,
        description=t(user_id, "help_description"),
        color=discord.Color.gold() if is_admin else discord.Color.green()
    )
    
    # Comandi base per tutti
    commands_text = (
        "`/poke @utente` - Pokka un utente\n"
        "`/poke_preference` - Imposta come vuoi essere pokkato\n"
        "`/set_nickname [nome]` - Imposta il tuo soprannome per i poke\n"
        "`/disable_poke [minuti]` - Disabilita i poke temporaneamente\n"
        "`/enable_poke` - Riabilita i poke subito\n"
        "`/block_poke @utente [minuti]` - Blocca un utente\n"
        "`/unblock_poke @utente` - Sblocca un utente\n"
        "`/blocked_list` - Mostra gli utenti bloccati\n"
        "`/poke_status` - Mostra lo stato dei tuoi poke\n"
    )
    
    # Aggiungi comandi torture se l'utente ha i permessi
    if has_torture_perm:
        commands_text += (
            "`/poketorture @utente` - Spam infinito di poke\n"
            "`/stop_torture @utente` - Ferma la torture\n"
        )
    
    # Comandi admin
    if is_admin:
        commands_text += (
            "`/setup_pokeroom` - [ADMIN] Configura PokeRoom\n"
            "`/grant_torture @utente` - [ADMIN] Permetti torture\n"
            "`/revoke_torture @utente` - [ADMIN] Rimuovi permesso\n"
        )
    
    commands_text += "`/poke_help` - Mostra questa guida"
    
    embed.add_field(name=t(user_id, "help_commands"), value=commands_text, inline=False)
    
    modes_value = f"{t(user_id, 'help_mode_single')}\n{t(user_id, 'help_mode_spam')}\n{t(user_id, 'help_mode_tts')}"
    if has_torture_perm:
        modes_value += f"\n{t(user_id, 'help_mode_torture')}"
    
    embed.add_field(
        name=t(user_id, "help_modes"),
        value=modes_value,
        inline=False
    )
    
    notes = t(user_id, "help_notes_content")
    if is_admin:
        notes += t(user_id, "help_admin_privileges")
    
    embed.add_field(name=t(user_id, "help_notes"), value=notes, inline=False)
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

# Comando per dare permessi torture
@bot.tree.command(name="grant_torture", description="Grant torture")
@app_commands.describe(user="User")
async def grant_torture(interaction: discord.Interaction, user: discord.User):
    admin_id = str(interaction.user.id)
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message(t(admin_id, "setup_pokeroom_admin_only"), ephemeral=True)
        return
    
    user_id = str(user.id)
    torture_permissions[user_id] = True
    save_json(TORTURE_PERMS_FILE, torture_permissions)
    
    await interaction.response.send_message(
        t(admin_id, "grant_torture_success", user=user.display_name),
        ephemeral=True
    )

# Comando per rimuovere permessi torture
@bot.tree.command(name="revoke_torture", description="Revoke torture")
@app_commands.describe(user="User")
async def revoke_torture(interaction: discord.Interaction, user: discord.User):
    admin_id = str(interaction.user.id)
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message(t(admin_id, "setup_pokeroom_admin_only"), ephemeral=True)
        return
    
    user_id = str(user.id)
    if user_id in torture_permissions:
        del torture_permissions[user_id]
        save_json(TORTURE_PERMS_FILE, torture_permissions)
        await interaction.response.send_message(
            t(admin_id, "revoke_torture_success", user=user.display_name),
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            t(admin_id, "revoke_torture_no_perm", user=user.display_name),
            ephemeral=True
        )

# Funzione helper per eseguire un poke singolo
async def perform_poke_cycle(channel, member, poker_name):
    """Esegue un ciclo di poke (entra ed esce 5 volte)"""
    try:
        for i in range(5):
            if member.voice and member.voice.channel:
                voice_client = await channel.connect()
                await asyncio.sleep(0.3)
                await voice_client.disconnect()
                await asyncio.sleep(0.2)
            else:
                break  # Utente ha lasciato il canale
    except Exception as e:
        print(f"❌ Errore durante il poke: {e}")

# Comando poketorture - spam infinito
@bot.tree.command(name="poketorture", description="Torture")
@app_commands.describe(user="User")
async def poketorture(interaction: discord.Interaction, user: discord.User):
    poker_id = str(interaction.user.id)
    target_id = str(user.id)
    
    # Verifica permessi
    is_admin = interaction.user.guild_permissions.administrator
    has_permission = is_admin or poker_id in torture_permissions
    
    if not has_permission:
        await interaction.response.send_message(
            t(poker_id, "torture_no_permission"),
            ephemeral=True
        )
        return
    
    # Verifica se c'è già una torture attiva su questo utente
    if target_id in active_tortures:
        await interaction.response.send_message(
            t(poker_id, "torture_already_active", user=user.display_name),
            ephemeral=True
        )
        return
    
    # Trova il membro nel server
    member = interaction.guild.get_member(user.id)
    if not member:
        await interaction.response.send_message(t(poker_id, "poke_user_not_in_server", user=user.display_name), ephemeral=True)
        return
    
    # Controlla se è in una voice channel
    if not member.voice or not member.voice.channel:
        await interaction.response.send_message(t(poker_id, "poke_user_not_in_voice", user=user.display_name), ephemeral=True)
        return
    
    target_channel = member.voice.channel
    original_channel = target_channel
    
    # Ottieni i nomi da usare
    poker_name = get_user_name(interaction.user)
    target_name = get_user_name(user)
    
    # Controlla se ci sono altre persone nel canale
    others_in_channel = len([m for m in target_channel.members if m.id != member.id]) > 0
    
    # Se ci sono altre persone, crea un canale temporaneo per la torture
    temp_channel = None
    if others_in_channel:
        try:
            # Crea un canale temporaneo privato per la torture
            overwrites = {
                interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False, connect=False),
                member: discord.PermissionOverwrite(view_channel=True, connect=True),
                interaction.guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, move_members=True)
            }
            temp_channel = await interaction.guild.create_voice_channel(
                name=f"💀 Torture Room - {member.display_name}",
                category=target_channel.category,
                overwrites=overwrites,
                reason="Torture in canale privato per non disturbare gli altri"
            )
            # Sposta l'utente nel canale temporaneo
            await member.move_to(temp_channel)
            target_channel = temp_channel
            print(f"🔀 {user.display_name} spostato in canale privato per torture")
        except Exception as e:
            print(f"⚠️  Non è stato possibile creare canale privato per torture: {e}")
    
    await interaction.response.send_message(
        t(poker_id, "torture_activated", user=target_name),
        ephemeral=True
    )
    
    # Invia notifica al target
    try:
        await user.send(
            t(target_id, "torture_dm_warning", poker=poker_name)
        )
    except:
        pass
    
    # Funzione di torture infinita
    async def torture_loop():
        original_name = interaction.guild.me.nick
        guild_lang = get_guild_language(interaction.guild.id)
        torturing_text = languages.get(guild_lang, {}).get("torturing", "torturing")
        try:
            await interaction.guild.me.edit(nick=f"💀 {torturing_text} {target_name}")
        except:
            pass
        
        iteration = 0
        try:
            while target_id in active_tortures:
                try:
                    # Controlla se l'utente è ancora nel canale vocale
                    current_member = interaction.guild.get_member(user.id)
                    if not current_member or not current_member.voice or not current_member.voice.channel:
                        print(f"🛑 {user.display_name} si è disconnesso - torture terminata automaticamente")
                        # Notifica il target
                        try:
                            await user.send(t(target_id, "torture_disconnected_dm"))
                        except:
                            pass
                        break
                
                    current_channel = current_member.voice.channel
                except Exception as e:
                    print(f"❌ Errore nel controllo del canale: {e}")
                    break
                
                try:
                    # Esegui un ciclo di poke
                    for i in range(5):
                        if target_id not in active_tortures:
                            break
                        
                        # Verifica che l'utente sia ancora connesso
                        check_member = interaction.guild.get_member(user.id)
                        if not check_member or not check_member.voice or not check_member.voice.channel:
                            print(f"⚠️ {user.display_name} si è disconnesso durante la torture")
                            # Esci dal ciclo e termina la torture
                            if target_id in active_tortures:
                                del active_tortures[target_id]
                            break
                        
                        voice_client = await current_channel.connect()
                        await asyncio.sleep(0.3)
                        await voice_client.disconnect()
                        await asyncio.sleep(0.2)
                    
                    iteration += 1
                    await asyncio.sleep(1)  # Pausa tra i cicli
                
                except discord.errors.ClientException:
                    await asyncio.sleep(2)  # Il bot è occupato, aspetta
                except Exception as e:
                    print(f"❌ Errore nella torture loop: {e}")
                    await asyncio.sleep(2)
        
        except Exception as e:
            print(f"❌ Errore critico nella torture: {e}")
        finally:
            # Cleanup garantito
            if target_id in active_tortures:
                del active_tortures[target_id]
            
            # Ripristina il nome del bot
            try:
                await interaction.guild.me.edit(nick="Poke Bot")
                print(f"🔄 Nome bot ripristinato a 'Poke Bot' dopo torture")
            except Exception as e:
                print(f"⚠️ Errore nel ripristinare nome bot: {e}")
            
            # Riporta l'utente nel canale originale se c'era un canale temporaneo
            if temp_channel:
                try:
                    current_member = interaction.guild.get_member(user.id)
                    if current_member and current_member.voice and current_member.voice.channel == temp_channel:
                        await current_member.move_to(original_channel)
                        print(f"🔙 {user.display_name} riportato nel canale originale")
                except Exception as e:
                    print(f"⚠️ Errore nello spostare l'utente: {e}")
                
                # Elimina il canale temporaneo
                try:
                    await asyncio.sleep(1)
                    await temp_channel.delete(reason="Torture completata")
                    print(f"🗑️  Torture Room eliminata")
                except Exception as e:
                    print(f"⚠️ Errore nell'eliminare canale: {e}")
            
            print(f"🛑 Torture terminata su {user.display_name} dopo {iteration} cicli")
    
    # Avvia la torture in background
    task = asyncio.create_task(torture_loop())
    active_tortures[target_id] = task

# Comando per fermare la torture
@bot.tree.command(name="stop_torture", description="Stop torture")
@app_commands.describe(user="User")
async def stop_torture(interaction: discord.Interaction, user: discord.User):
    target_id = str(user.id)
    poker_id = str(interaction.user.id)
    
    # Verifica permessi (admin o chi ha permesso torture)
    is_admin = interaction.user.guild_permissions.administrator
    has_permission = is_admin or poker_id in torture_permissions
    
    if not has_permission:
        await interaction.response.send_message(
            t(poker_id, "torture_no_permission"),
            ephemeral=True
        )
        return
    
    if target_id not in active_tortures:
        await interaction.response.send_message(
            t(poker_id, "torture_not_active", user=user.display_name),
            ephemeral=True
        )
        return
    
    # Ferma la torture
    task = active_tortures[target_id]
    del active_tortures[target_id]
    task.cancel()
    
    poker_name = get_user_name(interaction.user)
    target_name = get_user_name(user)
    
    await interaction.response.send_message(
        t(poker_id, "torture_stopped", user=target_name),
        ephemeral=True
    )
    
    # Notifica il target
    try:
        await user.send(t(target_id, "torture_stopped_dm", stopper=poker_name))
    except:
        pass

# Avvia il bot
if __name__ == "__main__":
    # Prova a caricare il token in diversi modi
    TOKEN = os.getenv("DISCORD_BOT_TOKEN")
    
    if not TOKEN:
        print("❌ Token non trovato nelle variabili d'ambiente!")
        print("\n📝 Opzioni per risolvere:")
        print("1. Crea un file .env nella stessa cartella del bot con:")
        print("   DISCORD_BOT_TOKEN=il_tuo_token_qui")
        print("\n2. Oppure inserisci il token direttamente quando richiesto:")
        TOKEN = input("\n🔑 Inserisci il token del bot: ").strip()
        
        if not TOKEN:
            print("❌ Nessun token fornito. Uscita.")
            exit(1)
    
    print(f"\n✅ Token caricato (inizia con: {TOKEN[:20]}...)")
    print("🚀 Avvio del bot...\n")
    
    try:
        bot.run(TOKEN)
    except discord.LoginFailure:
        print("\n❌ ERRORE: Token non valido!")
        print("Assicurati di aver copiato correttamente il token da:")
        print("https://discord.com/developers/applications")
    except Exception as e:
        print(f"\n❌ Errore durante l'avvio: {e}")