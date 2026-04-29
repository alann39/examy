# Examy Bot — Start & Help Handlers
# Reference: CLAUDE.md Section 5 (Step 1)

import logging
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ContextTypes

logger = logging.getLogger(__name__)

MAIN_MENU_KEYBOARD = ReplyKeyboardMarkup(
    [["📄 Buat Soal", "❓ Bantuan"]],
    resize_keyboard=True,
    one_time_keyboard=False,
)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command — show main menu."""
    user = update.effective_user
    logger.info(f"/start from {user.username or user.id}")

    await update.message.reply_text(
        f"👋 Halo, *{user.first_name}*\\!\n\n"
        "Selamat datang di *Examy* — platform pembuat soal ujian otomatis\\.\n\n"
        "Kirim file materi \\(PDF/Word\\), isi detail soal, "
        "dan terima soal jadi dalam hitungan menit\\! 🚀\n\n"
        "Pilih menu di bawah untuk memulai:",
        parse_mode="MarkdownV2",
        reply_markup=MAIN_MENU_KEYBOARD,
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command and ❓ Bantuan button."""
    help_text = (
        "📖 *Cara Menggunakan Examy*\n"
        "─────────────────────────\n\n"
        "*1\\.* Tekan *📄 Buat Soal*\n"
        "*2\\.* Upload file materi \\(PDF atau Word, maks 20MB\\)\n"
        "*3\\.* Isi form detail soal \\(mata pelajaran, jenjang, dll\\)\n"
        "*4\\.* Pilih paket \\(Basic / Pro\\)\n"
        "*5\\.* Bayar via Midtrans \\(Transfer, QRIS, GoPay, dll\\)\n"
        "*6\\.* Terima soal dalam 1–3 menit\\! 🎉\n\n"
        "*Paket:*\n"
        "📄 Basic — PDF soal \\| Rp 5\\.000\n"
        "📄\\+🌐 Pro — PDF \\+ Form Online \\| Rp 10\\.000\n\n"
        "*Perintah:*\n"
        "/start \\- Menu utama\n"
        "/help \\- Bantuan\n"
        "/batal \\- Batalkan proses"
    )
    await update.message.reply_text(
        help_text,
        parse_mode="MarkdownV2",
        reply_markup=MAIN_MENU_KEYBOARD,
    )
