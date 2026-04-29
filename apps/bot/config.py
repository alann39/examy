# Examy Bot — Configuration
# Reference: CLAUDE.md Section 14, 15

import os
from dotenv import load_dotenv

load_dotenv()

# ── Telegram ──────────────────────────────────────────────
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
ADMIN_TELEGRAM_ID = int(os.getenv("ADMIN_TELEGRAM_ID", "0"))

# ── Workers API ───────────────────────────────────────────
WORKERS_URL = os.getenv("WORKERS_URL", "http://localhost:3000")
WORKERS_KEY = os.getenv("WORKERS_KEY", "")

# ── Bot notify endpoint secret ────────────────────────────
BOT_SECRET = os.getenv("BOT_SECRET", "")

# ── Pricing ───────────────────────────────────────────────
PRICE_BASIC = int(os.getenv("PRICE_BASIC", "5000"))
PRICE_PRO = int(os.getenv("PRICE_PRO", "10000"))

# ── Flask ─────────────────────────────────────────────────
PORT = int(os.getenv("PORT", "10000"))

# ── File constraints ─────────────────────────────────────
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20MB
ALLOWED_EXTENSIONS = {"pdf", "docx"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

# ── ConversationHandler states ────────────────────────────
# Reference: CLAUDE.md Section 15
WAITING_FILE = 0
WAITING_FORM = 1
WAITING_PAKET = 2
CONFIRM_ORDER = 3

# ── Form fields ──────────────────────────────────────────
REQUIRED_FIELDS = [
    "mata_pelajaran",
    "jenjang",
    "jenis_soal",
    "jumlah_soal",
    "kesulitan",
]

OPTIONAL_FIELDS = [
    "topik",
    "kunci_jawaban",
]

VALID_JENJANG = {"SD", "SMP", "SMA", "Kuliah"}
VALID_JENIS_SOAL = {"Pilihan Ganda", "Essay", "Campuran"}
VALID_KESULITAN = {"Mudah", "Sedang", "Sulit"}
