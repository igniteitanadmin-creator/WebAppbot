# 📚 Agape EduMate Bot

> A Telegram bot **+** Mini App for Agape Christian School, Malaba —  
> giving Primary students (P1–P7) instant access to learning notes, revision papers, and study resources.

---

## Project Structure

```
agape_edumate_bot/
├── bot.py           # Telegram bot (polling, file delivery, admin commands)
├── api_server.py    # Flask JSON API + static file server for the Mini App
├── requirements.txt # Python dependencies
├── .env.example     # Environment variables template  ← copy to .env
├── .env             # Your actual config (never commit this!)
├── edumate.db       # SQLite database (auto-created on first run)
└── webapp/
    └── index.html   # Telegram Mini App frontend
```

---

## Quick Start

### 1. Create your Telegram bot

1. Open **@BotFather** → `/newbot`
2. Name it `Agape EduMate`, username e.g. `AgapeEduMateBot`
3. Copy the **Bot Token**

### 2. Get your Admin Telegram ID

Open **@userinfobot** → `/start` → copy your numeric ID (e.g. `987654321`)

### 3. Install Python dependencies

```bash
# Python 3.10+ required
pip install -r requirements.txt
pip install flask flask-cors   # for api_server.py (Mini App backend)
```

### 4. Configure your environment

```bash
cp .env.example .env
nano .env          # fill in BOT_TOKEN, ADMIN_IDS, WEBAPP_URL
```

### 5. Run the bot

```bash
python bot.py
```

You should see:
```
🤖 Agape EduMate Bot is live. Ctrl+C to stop.
```

### 6. (Optional) Run the Mini App API server

```bash
python api_server.py
```

This starts on `http://0.0.0.0:5000` and serves:
- `GET /webapp/` — Mini App HTML
- `GET /api/resources?class=P4&subject=Mathematics` — Resource list
- `GET /api/stats` — Usage stats

---

## Setting Up the Mini App (Telegram Web App)

1. Host the Mini App — either:
   - **Deploy `api_server.py`** on Railway / Render / a VPS with HTTPS
   - **Upload `webapp/index.html`** to any static host (GitHub Pages, Netlify, Cloudflare Pages)
   
2. Set the `WEBAPP_URL` in your `.env` to the public HTTPS URL:
   ```
   WEBAPP_URL=https://your-domain.com/webapp/index.html
   ```

3. Register the Mini App with BotFather:
   - `/mybots` → select your bot → **Bot Settings** → **Menu Button** → set URL

4. The bot `/start` button will show **"📱 Open Study Portal"** — tapping it opens the Mini App.

---

## Admin Commands

| Command | Description |
|---|---|
| `/upload` | Guided upload wizard (class → subject → topic → file) |
| `/list P4 Mathematics` | List all files for a class & subject |
| `/delete 12` | Delete resource with ID 12 |
| `/stats` | View users, downloads, top files |
| `/broadcast Your message` | Send announcement to all users |
| `/cancel` | Cancel any ongoing wizard |

---

## Student Flow

1. `/start` → choose class → choose subject → tap a resource → file sent ✅
2. Or open the Mini App via the menu button for a richer visual interface

---

## Deployment Options

### Railway (Free tier)
```
1. Push project to GitHub
2. railway.app → New Project → Deploy from GitHub
3. Add environment variables in Railway dashboard
4. Set Start Command: python bot.py
```

### Running both bot + API on a VPS
```bash
# Run in background with screen or tmux:
screen -S bot  → python bot.py       → Ctrl+A D
screen -S api  → python api_server.py → Ctrl+A D

# Or use systemd (see deployment guide below)
```

### Systemd (Recommended for VPS)
```ini
# /etc/systemd/system/edumate-bot.service
[Unit]
Description=Agape EduMate Bot
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/agape_edumate_bot
ExecStart=/usr/bin/python3 bot.py
Restart=always
EnvironmentFile=/home/ubuntu/agape_edumate_bot/.env

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable edumate-bot
sudo systemctl start  edumate-bot
sudo systemctl status edumate-bot
```

---

## Database Schema

```sql
resources  — id, class, subject, topic, file_id, file_name, file_type, uploaded_by, created_at
users      — user_id, username, first_name, last_name, first_seen, last_active
downloads  — id, user_id, resource_id, downloaded_at
```

Files are stored **on Telegram's servers** using `file_id` — no separate storage needed.

---

## Uganda NCDC Curriculum Coverage

| Class | Subjects |
|---|---|
| P1–P2 | Literacy I, Literacy II, Numeracy, Religious Education, Creative Arts & PE |
| P3 | English, Mathematics, Integrated Science & SST, Religious Education, Creative Arts & PE |
| P4–P7 | English, Mathematics, Science, Social Studies, CRE/IRE, Creative Arts & Technology |

---

*Agape EduMate v1.0 — Built for Agape Christian School, Malaba 🇺🇬*
