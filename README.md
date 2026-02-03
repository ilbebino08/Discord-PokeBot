# 🔔 Discord Poke Bot

[![License: CC BY-NC-SA 4.0](https://img.shields.io/badge/License-CC%20BY--NC--SA%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by-nc-sa/4.0/)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Discord.py](https://img.shields.io/badge/discord.py-2.3+-blue.svg)](https://github.com/Rapptz/discord.py)

A feature-rich Discord bot that brings TeamSpeak-style "poking" to Discord! Get someone's attention by making the bot join and leave their voice channel.

## ✨ Features

### 🎯 Core Features
- **Poke System**: Poke users in voice channels with two modes:
  - **Single**: Bot joins once
  - **Spam**: Bot joins/leaves 5 times (default)
- **Poke Torture** ⚠️: Infinite poke spam (admin-controlled permission system)
- **Smart Poke**: Automatically moves muted/deafened users to private channels to avoid disturbing others
- **Parallel Execution**: Multiple pokes and tortures can run simultaneously

### 🛡️ Privacy & Control
- **Global Disable**: Disable pokes for a set duration (1-1440 minutes)
- **User Blocking**: Block specific users (temporary or permanent)
- **DND Respect**: Users with "Do Not Disturb" status cannot be poked (admin bypass available)
- **Admin Override**: Admins can always poke anyone

### 🎙️ Dynamic PokeRooms
- Create temporary private voice channels
- Enter "➕ Nuovo poke room" to get your own private channel
- Channels are automatically deleted when empty
- Easy setup with `/setup_pokeroom`

### 🌍 Multi-Language Support
- **Built-in**: 🇮🇹 Italian, 🇬🇧 English
- **Extensible**: Easy to add new languages via community contributions
- **Auto-localization**: Commands show in user's Discord language
- **Per-user**: Each user can set their preferred response language with `/set_language`

## 📦 Installation

### Prerequisites
- Python 3.8 or higher
- A Discord Bot Token ([Get one here](https://discord.com/developers/applications))

### Quick Start

1. **Clone the repository**
```bash
git clone https://github.com/yourusername/PokeBot.git
cd PokeBot
```

2. **Install dependencies**
```bash
pip install -r requirements.txt
```

3. **Configure the bot**
```bash
cp .env.example .env
# Edit .env and add your Discord bot token
```

4. **Run the bot**
```bash
python discord_poke_bot_v2.py
```

## 🚀 Discord Bot Setup

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Create a New Application
3. Go to "Bot" section and create a bot
4. Copy the bot token to your `.env` file
5. Enable these Privileged Gateway Intents:
   - ✅ Presence Intent
   - ✅ Server Members Intent
   - ✅ Message Content Intent
6. Go to OAuth2 → URL Generator:
   - Scopes: `bot`, `applications.commands`
   - Bot Permissions:
     - ✅ Manage Channels
     - ✅ Move Members
     - ✅ Connect
     - ✅ Speak
     - ✅ Send Messages
     - ✅ Manage Messages (optional)
7. Use the generated URL to invite the bot to your server

## 📖 Commands

### User Commands
| Command | Description |
|---------|-------------|
| `/poke @user` | Poke a user in their voice channel |
| `/poke_preference` | Set how you want to be poked (single/spam) |
| `/disable_poke [minutes]` | Disable pokes temporarily (default: 30 min) |
| `/enable_poke` | Re-enable pokes immediately |
| `/block_poke @user [minutes]` | Block pokes from a specific user |
| `/unblock_poke @user` | Unblock a user |
| `/blocked_list` | Show your blocked users |
| `/poke_status` | Check your poke status |
| `/set_language` | Choose your language (IT/EN) |
| `/poke_help` | Show help guide |

### Admin Commands
| Command | Description |
|---------|-------------|
| `/setup_pokeroom` | Create the PokeRoom system |
| `/set_server_language` | Set server language for bot name (admin only) |
| `/grant_torture @user` | Give torture permission to a user |
| `/revoke_torture @user` | Remove torture permission |

### Special Permission Commands
| Command | Description |
|---------|-------------|
| `/poketorture @user` | Start infinite poke spam on a user |
| `/stop_torture @user` | Stop an active torture |

## 🏗️ Project Structure

```
PokeBot/
├── discord_poke_bot_v2.py      # Main bot file
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment template
├── .gitignore                   # Git ignore rules
├── LICENSE                      # MIT License
├── README.md                    # This file
├── languages/                   # Translation files
│   ├── it.json                 # Italian translations
│   └── en.json                 # English translations
├── CONTRIBUTING_TRANSLATIONS.md # Translation guide
├── DEPLOY_ORACLE.md            # Oracle Cloud deployment guide
└── pokebot.service             # Systemd service file
```

## 🌐 Adding Translations

We welcome translations! See [CONTRIBUTING_TRANSLATIONS.md](CONTRIBUTING_TRANSLATIONS.md) for details.

Currently supported:
- 🇮🇹 Italian
- 🇬🇧 English

Want to add your language? Just create a JSON file in `languages/` folder!

## 🖥️ Deployment

### Local Development
```bash
python discord_poke_bot_v2.py
```

### Production (Linux/Oracle Cloud)
See [DEPLOY_ORACLE.md](DEPLOY_ORACLE.md) for detailed VPS deployment instructions.

Quick setup:
```bash
# Copy service file
sudo cp pokebot.service /etc/systemd/system/

# Enable and start
sudo systemctl enable pokebot
sudo systemctl start pokebot

# Check status
sudo systemctl status pokebot
```

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

Areas for contribution:
- 🌍 Translations (see [CONTRIBUTING_TRANSLATIONS.md](CONTRIBUTING_TRANSLATIONS.md))
- 🐛 Bug fixes
- ✨ New features
- 📖 Documentation improvements

## 📝 License

This project is licensed under the [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License](https://creativecommons.org/licenses/by-nc-sa/4.0/).

**You are free to:**
- ✅ Share and adapt the code for personal or educational use
- ✅ Modify and build upon this project

**Under these terms:**
- 📝 Give appropriate credit to the original authors
- 🚫 **No commercial use** - you cannot use this for commercial purposes
- 🔄 Share modifications under the same license

See the [LICENSE](LICENSE) file for full details.

## ⚠️ Disclaimer

This bot is for entertainment purposes. Use responsibly and respect other users' preferences and Discord's Terms of Service.

## 🙏 Acknowledgments

- Inspired by TeamSpeak's poke feature
- Built with [discord.py](https://github.com/Rapptz/discord.py)
- Thanks to all contributors and translators!

## 📞 Support

- 🐛 Report bugs via [GitHub Issues](https://github.com/yourusername/PokeBot/issues)
- 💬 Questions? Open a [Discussion](https://github.com/yourusername/PokeBot/discussions)
- ⭐ Star this repo if you find it useful!

---

Made with ❤️ by the PokeBot community
