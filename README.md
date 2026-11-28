# 🏋️ Telegram AI Fitness Coach Bot (Bilingual VI / EN)

A clean, modular, multi-user **Telegram Personal Trainer & Workout Tracking Bot** built with Python, `python-telegram-bot`, and `SQLite`, with optional **Google Gemini AI** coaching (`google-genai`) and **100% reliable rule-based fallback** when no API key is configured.

---

## 📑 Table of Contents
- [Features / Tính năng](#-features--tính-năng)
- [Project Structure / Cấu trúc thư mục](#-project-structure--cấu-trúc-thư-mục)
- [Commands / Danh sách lệnh](#-commands--danh-sách-lệnh)
- [Create a Bot with @BotFather](#-create-a-bot-with-botfather)
- [Run Locally (Windows / Linux)](#-run-locally-windows--linux)
- [Deploy 24/7 with Docker](#-deploy-247-with-docker)
- [Running Tests](#-running-tests)

---

## ✨ Features / Tính năng

| Feature | English | Tiếng Việt |
|---|---|---|
| **Bilingual i18n** | Full UI, exercises, guides & meal plans in `en` / `vi` via `locales/*.json` | Toàn bộ giao diện, bài tập, hướng dẫn & thực đơn song ngữ `vi` / `en` |
| **Multi-user Onboarding** | `/start` wizard: gender, age, height, weight, goal, home/gym, multi-select equipment, frequency & reminder | Khởi tạo hồ sơ từng bước bằng nút bấm, hỗ trợ chọn nhiều dụng cụ tại nhà |
| **Smart Workout Planner** | 40+ exercises; strict equipment filtering; 3-day Full Body, 4-day Upper/Lower, 5-day PPL+UL | Kho 40+ bài tập; lọc chuẩn dụng cụ đang có; tự chia lịch 3/4/5 buổi/tuần |
| **Interactive Session** | Exercise check-in (`⬜`→`✅`), paginated technical guide, `60s/90s/120s` rest timer, exercise swap | Check-in từng bài, xem hướng dẫn chi tiết phân trang, đếm ngược nghỉ, đổi bài |
| **Nutrition & Stats** | BMI, BMR/TDEE (Mifflin-St Jeor), macros, localized meal plans, streak & weight history | Tính BMI, BMR/TDEE, macro, gợi ý thực đơn Việt Nam/Quốc tế, streak & cân nặng |
| **Auto Reminders** | Per-user timezone-aware daily reminders via `JobQueue` | Nhắc nhở tập luyện tự động đúng giờ theo từng user |
| **Optional Gemini AI** | Natural-language Q&A with user context; seamless rule-based fallback without API key | Trợ lý AI Gemini tùy chọn; hoạt động 100% chế độ rule-based nếu không có API key |

---

## 🗂 Project Structure / Cấu trúc thư mục

```text
.
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── main.py                      # Application entrypoint & JobQueue setup
├── bot/
│   ├── config.py                # Env loading & console/file logging (pathlib.Path)
│   ├── database.py              # SQLite schema & multi-user CRUD operations
│   ├── i18n.py                  # JSON locale loader (vi / en)
│   ├── nutrition.py             # BMI, BMR/TDEE (Mifflin-St Jeor) & macros
│   ├── planner.py               # Equipment filtering, 3/4/5-day split generator & swap
│   ├── ai_assistant.py          # Optional Gemini AI + rule-based fallback
│   └── handlers/
│       ├── onboarding.py        # /start & /profile ConversationHandler wizard
│       ├── workout.py           # /today, /plan, check-in, guide, timer, swap
│       ├── tracking.py          # /nutrition, /stats, /weight, /lang, /help
│       ├── jobs.py              # Per-minute timezone-aware reminder scanner
│       └── chat.py              # Natural text handler & global error handler
├── data/
│   └── exercises.json           # 40+ bilingual exercises with detailed form guides
├── locales/
│   ├── vi.json                  # Vietnamese strings
│   └── en.json                  # English strings
└── tests/
    ├── test_planner.py
    ├── test_database.py
    └── test_i18n_ai.py
```

---

## 🤖 Commands / Danh sách lệnh

- `/start` — Create your profile & generate a personalized weekly plan / Tạo hồ sơ & giáo án
- `/profile` — Update body metrics, equipment, or reminder time / Cập nhật hồ sơ & dụng cụ
- `/today` — View & check off today's workout, guides, rest timer, swap / Lịch tập hôm nay
- `/plan` — View your full weekly workout schedule / Xem lịch tập cả tuần
- `/nutrition` — View BMI, TDEE, daily macros & meal ideas / Xem calo, macro & thực đơn
- `/stats` — View workout streak, session counts & weight progress / Thống kê & cân nặng
- `/weight <kg>` — Log a new weight (e.g. `/weight 68.5`) / Cập nhật cân nặng
- `/lang` — Switch language (`Tiếng Việt` / `English`) / Đổi ngôn ngữ
- `/help` — Show help message / Xem hướng dẫn

---

## 🛠 Create a Bot with @BotFather

1. Open Telegram and search for **@BotFather**.
2. Send `/newbot` and follow the prompts to choose a display name and username (must end with `bot`).
3. Copy the **HTTP API Token** provided by BotFather.
4. *(Optional)* Send `/setcommands` to `@BotFather` and paste the command list above for a clean Telegram menu.

---

## 💻 Run Locally (Windows / Linux)

### 1. Clone & configure environment
```bash
git clone <your-repo-url>
cd <repo-folder>
cp .env.example .env
```
Edit `.env` and paste your `TELEGRAM_BOT_TOKEN`. Leave `GEMINI_API_KEY=` empty if you want pure rule-based mode.

### 2. Create virtual environment & install dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

---

## 🐳 Deploy 24/7 with Docker

`docker-compose.yml` mounts `./data` and `./logs` so your SQLite database (`data/bot.db`) and `logs/bot.log` persist across container restarts.

```bash
cp .env.example .env
# Add TELEGRAM_BOT_TOKEN to .env
docker compose up -d --build
```

View logs:
```bash
docker compose logs -f
```

---

## 🧪 Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

