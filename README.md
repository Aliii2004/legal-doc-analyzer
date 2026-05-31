# 🏛 Legal Doc Analyzer Bot

Yuridik hujjatlarni (PDF/DOCX) AI yordamida professional tahlil qilib,
Google Drive'ga hisobot saqlaydigan Telegram bot.

---

## 📁 Loyiha tuzilmasi

```
legal-doc-analyzer/
├── bot/
│   ├── handlers/
│   │   ├── start.py        # /start, /status, til tanlash
│   │   ├── auth.py         # Google OAuth2
│   │   └── documents.py    # Fayl qabul qilish, tahlil boshlash
│   ├── keyboards/
│   │   └── inline.py       # Inline tugmalar
│   ├── middlewares/
│   │   └── user.py         # Auto user yaratish
│   └── main.py             # Bot entry point
├── services/
│   ├── google_auth.py      # OAuth2 flow
│   ├── google_drive.py     # Drive yuklash
│   ├── document_parser.py  # PDF/DOCX → matn
│   ├── ai_analyzer.py      # Gemini AI tahlil
│   └── report_generator.py # JSON → DOCX hisobot
├── database/
│   ├── models.py           # SQLAlchemy modellari
│   ├── crud.py             # DB operatsiyalar
│   └── session.py          # DB ulanish
├── tasks/
│   └── analyze.py          # Celery background tasks
├── config/
│   └── settings.py         # Sozlamalar
├── webapp.py               # OAuth callback server
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

---

## ⚙️ Local ishga tushirish

### 1. Repository clone qilish

```bash
git clone <repo-url>
cd legal-doc-analyzer
```

### 2. Virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Linux/Mac
# yoki
venv\Scripts\activate           # Windows
```

### 3. Kutubxonalar o'rnatish

```bash
pip install -r requirements.txt
```

### 4. .env fayl yaratish

```bash
cp .env.example .env
```

`.env` faylni to'ldiring:

```env
TELEGRAM_BOT_TOKEN=7xxxxxxxxx:AAxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
GEMINI_API_KEY=AIzaSyxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
GOOGLE_CLIENT_ID=xxxxxxxxxx.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-xxxxxxxxxxxxxxxxxxxxxxxxx
GOOGLE_REDIRECT_URI=http://localhost:8000/oauth/callback
DATABASE_URL=postgresql+asyncpg://legalanalyzer:password@localhost:5432/legal_analyzer
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=your-secret-key-minimum-32-characters-long
DEBUG=True
```

### 5. PostgreSQL va Redis ishga tushirish

```bash
# Docker bilan (eng oson)
docker run -d --name postgres \
  -e POSTGRES_USER=legalanalyzer \
  -e POSTGRES_PASSWORD=password \
  -e POSTGRES_DB=legal_analyzer \
  -p 5432:5432 postgres:16-alpine

docker run -d --name redis \
  -p 6379:6379 redis:7-alpine
```

### 6. Xizmatlarni alohida terminallarda ishga tushirish

**Terminal 1 — Bot:**
```bash
python bot/main.py
```

**Terminal 2 — OAuth Web Server:**
```bash
uvicorn webapp:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 3 — Celery Worker:**
```bash
celery -A tasks.analyze worker --loglevel=info --concurrency=2
```

---

## 🐳 Docker Compose bilan ishga tushirish (tavsiya)

```bash
# .env faylni to'ldiring, keyin:
docker-compose up -d --build

# Loglarni ko'rish
docker-compose logs -f bot
docker-compose logs -f celery_worker
```

---

## 🚀 Railway.app ga deploy qilish

### 1. GitHub'ga push qiling

```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin <github-repo-url>
git push -u origin main
```

### 2. Railway.app sozlash

1. [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**
2. Loyihangizni tanlang
3. **Add Service** → **PostgreSQL** (avtomatik DATABASE_URL qo'shiladi)
4. **Add Service** → **Redis** (avtomatik REDIS_URL qo'shiladi)

### 3. Environment Variables qo'shish

Railway dashboard → **Variables** tabida:

```
TELEGRAM_BOT_TOKEN     = ...
GEMINI_API_KEY         = ...
GOOGLE_CLIENT_ID       = ...
GOOGLE_CLIENT_SECRET   = ...
GOOGLE_REDIRECT_URI    = https://YOUR-APP.railway.app/oauth/callback
SECRET_KEY             = ...
```

### 4. Servislarni alohida yaratish

Railway'da 3 ta servis kerak:

**Bot servis:**
- Start command: `python bot/main.py`

**Web App servis:**
- Start command: `uvicorn webapp:app --host 0.0.0.0 --port $PORT`

**Celery Worker servis:**
- Start command: `celery -A tasks.analyze worker --loglevel=info --concurrency=2`

### 5. Google Cloud'da Redirect URI yangilang

Google Cloud Console → **Credentials** → OAuth client → **Authorized redirect URIs**:
```
https://YOUR-APP.railway.app/oauth/callback
```

---

## 🔄 Bot ishlash tartibi

```
1. User /start → Google Drive ulash taklifi
2. User "☁️ Google Drive ulash" → OAuth link yuboriladi
3. User Google'da login → Drive ruxsat beradi
4. Callback → token saqlanadi → "✅ Ulandi"
5. User PDF/DOCX fayllarni yuboradi (1-20 ta)
6. Har fayl → "📄 qabul qilindi, jami X ta" xabari
7. User "🔍 Tahlil boshlash" tugmasini bosadi
8. Celery task ishga tushadi:
   a. Har fayl Telegram'dan yuklab olinadi
   b. PDF/DOCX → matn (pymupdf / python-docx)
   c. Matn → Gemini 1.5 Pro → JSON tahlil
   d. Barcha JSON → bitta professional DOCX
   e. DOCX → Google Drive'ga yuklash
   f. DOCX → Telegram'da userga yuborish
9. User natija oladi ✅
```

---

## 📊 Hisobot strukturasi

Har bir hujjat uchun:
1. **Umumiy ma'lumot** — tur, raqam, sana, tomonlar
2. **Asosiy mazmun** — maqsad, asosiy shartlar, muddatlar, summalar
3. **Huquqiy tahlil** — qonunchilik, haq va majburiyatlar, cheklovlar
4. **Xavf tahlili** — ⚠️ yuqori, 🔶 o'rta, 📌 e'tibor
5. **Xulosa va tavsiyalar** — ball (1-10), xulosalar, tavsiyalar

---

## 🔧 Sozlamalar

`.env` faylidagi muhim parametrlar:

| Parametr | Tavsif | Default |
|---|---|---|
| `GEMINI_MODEL` | AI modeli | `gemini-1.5-pro` |
| `GEMINI_MAX_TOKENS` | Maksimal javob hajmi | `8192` |
| `MAX_FILE_SIZE_MB` | Maksimal fayl hajmi | `20` |
| `MAX_FILES_PER_SESSION` | Sessiyada maksimal fayllar | `20` |

---

## ❗ Muhim eslatmalar

- **Gemini 1.5 Pro bepul tier:** 50 so'rov/kun, 1500 so'rov/oy
- **20 hujjat/kun** uchun yetarli (50 > 20)
- Agar limit tugasa, keyingi kun avtomatik tiklanadi
- Kelajakda Claude Sonnet'ga o'tish uchun faqat `ai_analyzer.py` ni o'zgartirish kerak

---

## 🆘 Muammolar va yechimlar

**Bot ishlamayapti:**
```bash
docker-compose logs bot
```

**Celery task ishlamayapti:**
```bash
docker-compose logs celery_worker
```

**Drive ulanmayapti:**
- Google Cloud Console'da Redirect URI to'g'riligini tekshiring
- OAuth consent screen'da test user qo'shing (agar External bo'lsa)

**Gemini xatoligi:**
- API key to'g'riligini tekshiring
- Kunlik limit tugagandir — ertaga qayta urinib ko'ring
