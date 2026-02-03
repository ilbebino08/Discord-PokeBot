import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import json
import os
from dotenv import load_dotenv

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
LANGUAGES_DIR = "languages"

# Dizionario per tracciare i poke attivi (per supportare poke paralleli e torture)
active_pokes = {}  # {user_id: task}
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
@bot.tree.command(name="disable_poke", description="Disabilita i poke per un periodo di tempo")
@app_commands.describe(duration="Durata in minuti (default: 30)")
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
@bot.tree.command(name="enable_poke", description="Riabilita i poke immediatamente")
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

# Comando per impostare la lingua dell'intero server (solo admin)
@bot.tree.command(name="set_server_language", description="Set server language for bot name and non-localizable content (admin only)")
@app_commands.describe(language="Choose server language")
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
@bot.tree.command(name="block_poke", description="Blocca i poke da un utente specifico")
@app_commands.describe(
    user="L'utente da bloccare",
    duration="Durata in minuti (lascia vuoto per blocco permanente)"
)
async def block_poke(interaction: discord.Interaction, user: discord.User, duration: int = None):
    user_id = str(interaction.user.id)
    blocked_id = str(user.id)
    
    if user_id == blocked_id:
        await interaction.response.send_message("❌ Non puoi bloccare te stesso!", ephemeral=True)
        return
    
    if user_id not in poke_blocks_data:
        poke_blocks_data[user_id] = {}
    
    import time
    until_timestamp = None
    
    if duration is not None:
        if duration < 1:
            await interaction.response.send_message("❌ La durata deve essere almeno 1 minuto!", ephemeral=True)
            return
        if duration > 43200:  # Max 30 giorni
            await interaction.response.send_message("❌ La durata massima è 43200 minuti (30 giorni)!", ephemeral=True)
            return
        until_timestamp = time.time() + (duration * 60)
    
    poke_blocks_data[user_id][blocked_id] = {"until": until_timestamp}
    save_json(POKE_BLOCKS_FILE, poke_blocks_data)
    
    if duration:
        await interaction.response.send_message(
            f"🚫 Hai bloccato i poke da {user.display_name} per **{duration} minuti**!",
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            f"🚫 Hai bloccato i poke da {user.display_name} **permanentemente**!\n"
            f"Usa `/unblock_poke` per sbloccarlo.",
            ephemeral=True
        )

# Comando per sbloccare un utente specifico
@bot.tree.command(name="unblock_poke", description="Sblocca i poke da un utente specifico")
@app_commands.describe(user="L'utente da sbloccare")
async def unblock_poke(interaction: discord.Interaction, user: discord.User):
    user_id = str(interaction.user.id)
    blocked_id = str(user.id)
    
    if user_id not in poke_blocks_data or blocked_id not in poke_blocks_data[user_id]:
        await interaction.response.send_message(
            f"ℹ️ {user.display_name} non è nella tua lista blocchi!",
            ephemeral=True
        )
        return
    
    del poke_blocks_data[user_id][blocked_id]
    if not poke_blocks_data[user_id]:  # Rimuovi la chiave se vuota
        del poke_blocks_data[user_id]
    save_json(POKE_BLOCKS_FILE, poke_blocks_data)
    
    await interaction.response.send_message(
        f"✅ Hai sbloccato i poke da {user.display_name}!",
        ephemeral=True
    )

# Comando per vedere la lista blocchi
@bot.tree.command(name="blocked_list", description="Mostra gli utenti che hai bloccato")
async def blocked_list(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    
    if user_id not in poke_blocks_data or not poke_blocks_data[user_id]:
        await interaction.response.send_message("📋 Non hai bloccato nessuno!", ephemeral=True)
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
                blocked.append(f"• {user.display_name} - **Permanente**")
            else:
                remaining = int((until - time.time()) / 60)
                blocked.append(f"• {user.display_name} - **{remaining} minuti**")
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
        await interaction.response.send_message("📋 Non hai blocchi attivi!", ephemeral=True)
        return
    
    embed = discord.Embed(
        title="🚫 Utenti bloccati",
        description="\n".join(blocked),
        color=discord.Color.red()
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

# Comando per vedere lo stato dei poke
@bot.tree.command(name="poke_status", description="Mostra lo stato dei tuoi poke")
async def poke_status_cmd(interaction: discord.Interaction):
    user_id = str(interaction.user.id)
    
    if user_id not in poke_status_data:
        await interaction.response.send_message("🔔 I tuoi poke sono **abilitati**!", ephemeral=True)
        return
    
    import time
    status = poke_status_data[user_id]
    
    if status["disabled"]:
        remaining = int((status["until"] - time.time()) / 60)
        if remaining <= 0:
            # Rimuovi lo stato scaduto
            del poke_status_data[user_id]
            save_json(POKE_STATUS_FILE, poke_status_data)
            await interaction.response.send_message("🔔 I tuoi poke sono **abilitati**!", ephemeral=True)
        else:
            await interaction.response.send_message(
                f"🔕 I tuoi poke sono **disabilitati**!\n"
                f"Tempo rimanente: **{remaining} minuti**",
                ephemeral=True
            )
    else:
        await interaction.response.send_message("🔔 I tuoi poke sono **abilitati**!", ephemeral=True)

# Comando per impostare la preferenza di poke
@bot.tree.command(name="poke_preference", description="Imposta come vuoi essere pokkato")
@app_commands.describe(mode="Scegli il tipo di poke che preferisci")
@app_commands.choices(mode=[
    app_commands.Choice(name="Singolo (entra una volta)", value="single"),
    app_commands.Choice(name="Spam (entra ed esce più volte)", value="spam")
])
async def poke_preference(interaction: discord.Interaction, mode: app_commands.Choice[str]):
    user_id = str(interaction.user.id)
    preferences_data[user_id] = mode.value
    save_json(PREFERENCES_FILE, preferences_data)
    
    mode_text = "Singolo (una volta)" if mode.value == "single" else "Spam (entra ed esce)"
    await interaction.response.send_message(f"✅ Preferenza poke impostata su: **{mode_text}**", ephemeral=True)

# Comando principale per pokare
@bot.tree.command(name="poke", description="Poke a user in their voice channel")
@app_commands.describe(user="The user to poke")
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
        await interaction.response.send_message(f"❌ {user.display_name} non è in questo server!", ephemeral=True)
        return
    
    # Controlla se l'utente ha lo status "Non disturbare" (solo se non è admin)
    if not is_admin and member.status == discord.Status.dnd:
        await interaction.response.send_message(
            f"🔴 {user.display_name} è impostato su **Non disturbare**!\n"
            f"Non può essere pokkato in questo momento.",
            ephemeral=True
        )
        return
    
    # Controlla se è in una voice channel
    if not member.voice or not member.voice.channel:
        await interaction.response.send_message(f"❌ {user.display_name} non è in un canale vocale!", ephemeral=True)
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
    
    # Ottieni la preferenza dell'utente target (default: spam)
    preference = preferences_data.get(target_id, "spam")
    
    await interaction.response.send_message(f"🔔 Poking {user.display_name}...", ephemeral=True)
    
    # Cambia il nome del bot temporaneamente
    original_name = interaction.guild.me.nick
    guild_lang = get_guild_language(interaction.guild.id)
    poked_by_text = languages.get(guild_lang, {}).get("poked_by", "poked by")
    new_name = f"{poked_by_text} {interaction.user.display_name}"
    
    try:
        await interaction.guild.me.edit(nick=new_name)
    except:
        pass  # Ignora se non ha i permessi
    
    # Salva il canale originale per riportare l'utente
    original_channel = member.voice.channel if should_move_back else None
    
    try:
        # Invia messaggio privato all'utente pokkato
        try:
            await user.send(f"👉 Sei stato pokkato da **{interaction.user.display_name}**!")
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
                await text_channel.send(f"👉 **{user.display_name}** è stato pokkato da **{interaction.user.display_name}**!")
            except discord.Forbidden:
                # Il bot non ha permessi per scrivere
                pass
            except Exception:
                pass
        
        if preference == "single":
            # Modalità singola: entra una volta
            voice_client = await target_channel.connect()
            await asyncio.sleep(0.5)
            await voice_client.disconnect()
        
        else:  # spam
            # Modalità spam: entra ed esce 5 volte
            for i in range(5):
                voice_client = await target_channel.connect()
                await asyncio.sleep(0.3)
                await voice_client.disconnect()
                await asyncio.sleep(0.2)
    
    except discord.errors.ClientException as e:
        # Ripristina nome anche in caso di errore
        try:
            await interaction.guild.me.edit(nick="PokeBot")
        except:
            pass
        await interaction.followup.send("❌ Il bot è occupato. Riprova tra poco.", ephemeral=True)
    except Exception as e:
        # Ripristina nome anche in caso di errore
        try:
            await interaction.guild.me.edit(nick="PokeBot")
        except:
            pass
        await interaction.followup.send(f"❌ Errore durante il poke: {str(e)}", ephemeral=True)
    finally:
        # Ripristina il nome a PokeBot
        try:
            await interaction.guild.me.edit(nick="PokeBot")
        except:
            pass
        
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

# Comando per configurare il sistema PokeRoom
@bot.tree.command(name="setup_pokeroom", description="[ADMIN] Crea la categoria e il canale per le PokeRoom")
async def setup_pokeroom(interaction: discord.Interaction):
    # Verifica che l'utente sia admin
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo gli admin possono usare questo comando!", ephemeral=True)
        return
    
    guild = interaction.guild
    await interaction.response.send_message("🔄 Creazione sistema PokeRoom in corso...", ephemeral=True)
    
    try:
        # Controlla se esiste già una categoria "PokeMe" o il canale
        existing_channel = discord.utils.get(guild.voice_channels, name="➕ Nuovo poke room")
        if existing_channel:
            await interaction.followup.send(
                f"⚠️  Il canale esiste già in {existing_channel.category.name if existing_channel.category else 'nessuna categoria'}!\n"
                f"Puoi usarlo direttamente.",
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
            f"✅ Sistema PokeRoom configurato con successo!\n\n"
            f"📂 Categoria: **{category.name}**\n"
            f"🎙️ Canale: **{new_channel.name}**\n\n"
            f"Gli utenti possono ora entrare nel canale per creare stanze private!",
            ephemeral=True
        )
        
    except discord.Forbidden:
        await interaction.followup.send(
            "❌ Non ho i permessi necessari!\n"
            "Assicurati che il bot abbia i permessi:\n"
            "• Manage Channels\n"
            "• Move Members",
            ephemeral=True
        )
    except Exception as e:
        await interaction.followup.send(f"❌ Errore durante la configurazione: {str(e)}", ephemeral=True)

# Comando di aiuto (versione dinamica per admin e utenti normali)
@bot.tree.command(name="poke_help", description="Mostra come usare il bot")
async def poke_help(interaction: discord.Interaction):
    is_admin = interaction.user.guild_permissions.administrator
    user_id = str(interaction.user.id)
    has_torture_perm = is_admin or user_id in torture_permissions
    
    embed = discord.Embed(
        title="🔔 Discord Poke Bot - Guida" + (" [ADMIN]" if is_admin else ""),
        description="Bot per pokare i tuoi amici come su TeamSpeak!",
        color=discord.Color.gold() if is_admin else discord.Color.green()
    )
    
    # Comandi base per tutti
    commands_text = (
        "`/poke @utente` - Pokka un utente\n"
        "`/poke_preference` - Imposta come vuoi essere pokkato\n"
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
    
    embed.add_field(name="📝 Comandi", value=commands_text, inline=False)
    
    embed.add_field(
        name="🎯 Modalità Poke",
        value=(
            "**Singolo**: Il bot entra una volta nella tua VC\n"
            "**Spam**: Il bot entra ed esce 5 volte (default)\n"
            + ("**Torture**: Spam infinito fino a `/stop_torture` ⚠️" if has_torture_perm else "")
        ),
        inline=False
    )
    
    notes = (
        "• Chiunque può pokare chiunque\n"
        "• Gli utenti con status **Non disturbare** 🔴 non possono essere pokkati\n"
        "• Se sei mutato/sordato in un canale con altri, vieni spostato in privato\n"
        "• Puoi disabilitare i poke globalmente o bloccare utenti specifici\n"
        "• I blocchi possono essere temporanei o permanenti\n"
        "• Il bot si chiamerà 'poked by nomeutente' quando entra\n"
        "• I poke possono essere eseguiti in parallelo\n\n"
        "**🎙️ PokeRoom dinamiche:**\n"
        "• Usa `/setup_pokeroom` per creare il sistema\n"
        "• Entra in **➕ Nuovo poke room** per creare una stanza privata\n"
        "• La stanza viene eliminata automaticamente quando la lasci"
    )
    
    if is_admin:
        notes += "\n\n**👑 Privilegi Admin:**\n• Byppassi blocchi e DND\n• Puoi usare torture\n• Gestisci permessi torture"
    
    embed.add_field(name="ℹ️ Note", value=notes, inline=False)
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

# Comando per dare permessi torture
@bot.tree.command(name="grant_torture", description="[ADMIN] Concedi il permesso di usare poketorture")
@app_commands.describe(user="L'utente a cui dare il permesso")
async def grant_torture(interaction: discord.Interaction, user: discord.User):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo gli admin possono usare questo comando!", ephemeral=True)
        return
    
    user_id = str(user.id)
    torture_permissions[user_id] = True
    save_json(TORTURE_PERMS_FILE, torture_permissions)
    
    await interaction.response.send_message(
        f"✅ {user.display_name} può ora usare `/poketorture`!",
        ephemeral=True
    )

# Comando per rimuovere permessi torture
@bot.tree.command(name="revoke_torture", description="[ADMIN] Rimuovi il permesso di usare poketorture")
@app_commands.describe(user="L'utente a cui rimuovere il permesso")
async def revoke_torture(interaction: discord.Interaction, user: discord.User):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo gli admin possono usare questo comando!", ephemeral=True)
        return
    
    user_id = str(user.id)
    if user_id in torture_permissions:
        del torture_permissions[user_id]
        save_json(TORTURE_PERMS_FILE, torture_permissions)
        await interaction.response.send_message(
            f"✅ Permesso rimosso per {user.display_name}!",
            ephemeral=True
        )
    else:
        await interaction.response.send_message(
            f"ℹ️ {user.display_name} non ha il permesso torture!",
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
@bot.tree.command(name="poketorture", description="[PERMESSO SPECIALE] Spam infinito di poke")
@app_commands.describe(user="L'utente da torturare")
async def poketorture(interaction: discord.Interaction, user: discord.User):
    poker_id = str(interaction.user.id)
    target_id = str(user.id)
    
    # Verifica permessi
    is_admin = interaction.user.guild_permissions.administrator
    has_permission = is_admin or poker_id in torture_permissions
    
    if not has_permission:
        await interaction.response.send_message(
            "❌ Non hai il permesso di usare questo comando!\n"
            "Chiedi a un admin di concederti il permesso con `/grant_torture`",
            ephemeral=True
        )
        return
    
    # Verifica se c'è già una torture attiva su questo utente
    if target_id in active_tortures:
        await interaction.response.send_message(
            f"⚠️ {user.display_name} è già sotto torture!",
            ephemeral=True
        )
        return
    
    # Trova il membro nel server
    member = interaction.guild.get_member(user.id)
    if not member:
        await interaction.response.send_message(f"❌ {user.display_name} non è in questo server!", ephemeral=True)
        return
    
    # Controlla se è in una voice channel
    if not member.voice or not member.voice.channel:
        await interaction.response.send_message(f"❌ {user.display_name} non è in un canale vocale!", ephemeral=True)
        return
    
    target_channel = member.voice.channel
    
    await interaction.response.send_message(
        f"⚠️ **POKETORTURE ATTIVATA** su {user.display_name}!\n"
        f"Usa `/stop_torture` per fermarla.",
        ephemeral=True
    )
    
    # Invia notifica al target
    try:
        await user.send(
            f"⚠️ **{interaction.user.display_name}** ha attivato la POKETORTURE su di te!\n"
            f"Preparati... 😈"
        )
    except:
        pass
    
    # Funzione di torture infinita
    async def torture_loop():
        original_name = interaction.guild.me.nick
        guild_lang = get_guild_language(interaction.guild.id)
        torturing_text = languages.get(guild_lang, {}).get("torturing", "torturing")
        try:
            await interaction.guild.me.edit(nick=f"💀 {torturing_text} {user.display_name}")
        except:
            pass
        
        iteration = 0
        try:
            while target_id in active_tortures:
                try:
                    # Controlla se l'utente è ancora nel canale vocale
                    current_member = interaction.guild.get_member(user.id)
                    if not current_member or not current_member.voice or not current_member.voice.channel:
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
            
            try:
                await interaction.guild.me.edit(nick="PokeBot")
            except:
                pass
            
            print(f"🛑 Torture terminata su {user.display_name} dopo {iteration} cicli")
    
    # Avvia la torture in background
    task = asyncio.create_task(torture_loop())
    active_tortures[target_id] = task

# Comando per fermare la torture
@bot.tree.command(name="stop_torture", description="Ferma la poketorture su un utente")
@app_commands.describe(user="L'utente su cui fermare la torture")
async def stop_torture(interaction: discord.Interaction, user: discord.User):
    target_id = str(user.id)
    poker_id = str(interaction.user.id)
    
    # Verifica permessi (admin o chi ha permesso torture)
    is_admin = interaction.user.guild_permissions.administrator
    has_permission = is_admin or poker_id in torture_permissions
    
    if not has_permission:
        await interaction.response.send_message(
            "❌ Non hai il permesso di usare questo comando!",
            ephemeral=True
        )
        return
    
    if target_id not in active_tortures:
        await interaction.response.send_message(
            f"ℹ️ {user.display_name} non è sotto torture!",
            ephemeral=True
        )
        return
    
    # Ferma la torture
    task = active_tortures[target_id]
    del active_tortures[target_id]
    task.cancel()
    
    await interaction.response.send_message(
        f"✅ Torture fermata su {user.display_name}!",
        ephemeral=True
    )
    
    # Notifica il target
    try:
        await user.send(f"🛑 La torture è stata fermata da **{interaction.user.display_name}**!")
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