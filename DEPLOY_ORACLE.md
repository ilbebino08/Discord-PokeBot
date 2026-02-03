# Deploy on Oracle Cloud VPS

## Initial Setup

### 1. SSH Connection
```bash
ssh ubuntu@<vps-ip>
```

### 2. Install System Dependencies
```bash
sudo apt update
sudo apt install python3 python3-pip git -y
```

### 3. Upload Code
Option A - Git:
```bash
cd ~
git clone <repository-url> PokeBot
cd PokeBot
```

Option B - SCP (from your local PC):
```bash
scp -r E:\Documenti\Progetti\PokeBot ubuntu@<vps-ip>:~/
ssh ubuntu@<vps-ip>
cd PokeBot
```

### 4. Install Python Dependencies
```bash
pip3 install -r requirements.txt --break-system-packages
```

### 5. Configure Token
```bash
nano .env
```
Insert:
```
DISCORD_BOT_TOKEN=your_discord_bot_token_here
```
Save with CTRL+X, Y, Enter

### 6. Manual Test
```bash
python3 discord_poke_bot_v2.py
```
Press CTRL+C to stop

## Systemd Service Configuration (Auto-start)

### 1. Copy Service File
```bash
sudo cp pokebot.service /etc/systemd/system/
```

### 2. Edit Paths if Needed
```bash
sudo nano /etc/systemd/system/pokebot.service
```
Verify that paths match your installation.

### 3. Enable and Start Service
```bash
sudo systemctl daemon-reload
sudo systemctl enable pokebot
sudo systemctl start pokebot
```

### 4. Check Status
```bash
sudo systemctl status pokebot
```

## Useful Commands

```bash
# View logs
sudo journalctl -u pokebot -f

# Stop the bot
sudo systemctl stop pokebot

# Restart the bot
sudo systemctl restart pokebot

# Check status
sudo systemctl status pokebot

# Disable auto-start
sudo systemctl disable pokebot
```

## Bot Updates

```bash
cd ~/PokeBot

# If using Git
git pull

# If using SCP (from your local PC)
scp discord_poke_bot_v2.py ubuntu@<vps-ip>:~/PokeBot/

# Restart the service
sudo systemctl restart pokebot
```

## Oracle Cloud Firewall

Make sure Oracle Cloud allows outbound connections (the bot connects to Discord).
Outbound connections are generally enabled by default.

## Troubleshooting

### Bot Won't Start
```bash
# Check logs
sudo journalctl -u pokebot -n 50

# Test manually
cd ~/PokeBot
python3 discord_poke_bot_v2.py
```

### Permissions
```bash
chmod +x discord_poke_bot_v2.py
```

### Python Not Found
```bash
# Find Python path
which python3

# Update ExecStart in service file with correct path
sudo nano /etc/systemd/system/pokebot.service
sudo systemctl daemon-reload
sudo systemctl restart pokebot
```