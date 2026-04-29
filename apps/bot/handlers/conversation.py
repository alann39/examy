# Examy Bot — Main Conversation Handler
# Reference: CLAUDE.md Section 5, 15
#
# State machine:
#   WAITING_FILE → WAITING_FORM → WAITING_PAKET → CONFIRM_ORDER → END

import logging
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardRemove,
)
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

from config import (
    WAITING_FILE,
    WAITING_FORM,
    WAITING_PAKET,
    CONFIRM_ORDER,
    MAX_FILE_SIZE,
    ALLOWED_EXTENSIONS,
    PRICE_BASIC,
    PRICE_PRO,
)
from services import workers_api
from services.form_parser import parse_form_text, validate_form, format_form_summary
from handlers.start import MAIN_MENU_KEYBOARD

logger = logging.getLogger(__name__)


# ─── Entry point: "📄 Buat Soal" ──────────────────────────
async def buat_soal(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Start the order flow — ask user to upload file."""
    context.user_data.clear()
    await update.message.reply_text(
        "📎 *Kirim file materi kamu*\n"
        "Format: PDF atau Word \\(\\.docx\\)\n"
        "Ukuran maksimal: 20 MB\n\n"
        "Atau ketik /batal untuk membatalkan\\.",
        parse_mode="MarkdownV2",
        reply_markup=ReplyKeyboardRemove(),
    )
    return WAITING_FILE


# ─── State: WAITING_FILE ──────────────────────────────────
async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Process uploaded document file."""
    document = update.message.document

    if not document:
        await update.message.reply_text(
            "⚠️ Kirim file sebagai *dokumen*, bukan foto\\.\n"
            "Klik ikon 📎 → File → pilih PDF/DOCX kamu\\.",
            parse_mode="MarkdownV2",
        )
        return WAITING_FILE

    # Validate file size
    if document.file_size and document.file_size > MAX_FILE_SIZE:
        size_mb = document.file_size / (1024 * 1024)
        await update.message.reply_text(
            f"❌ File terlalu besar \\({size_mb:.1f} MB\\)\\.\n"
            "Batas maksimal 20 MB\\. Coba kompres file kamu dulu\\.",
            parse_mode="MarkdownV2",
        )
        return WAITING_FILE

    # Validate file type
    file_name = document.file_name or ""
    extension = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""

    if extension not in ALLOWED_EXTENSIONS:
        await update.message.reply_text(
            "❌ Format file tidak didukung\\.\n"
            "Kirim file *PDF* atau *Word \\(\\.docx\\)* saja\\.",
            parse_mode="MarkdownV2",
        )
        return WAITING_FILE

    # Download file from Telegram
    await update.message.reply_text("⏳ Mengunduh file\\.\\.\\.", parse_mode="MarkdownV2")

    try:
        tg_file = await document.get_file()
        file_bytes = await tg_file.download_as_bytearray()
    except Exception as e:
        logger.error(f"Failed to download file from Telegram: {e}")
        await update.message.reply_text(
            "❌ Gagal mengunduh file dari Telegram\\. Coba kirim ulang\\.",
            parse_mode="MarkdownV2",
        )
        return WAITING_FILE

    # Store file data temporarily in context
    context.user_data["file_bytes"] = bytes(file_bytes)
    context.user_data["file_type"] = extension
    context.user_data["file_name"] = file_name

    # Ask for form data
    await update.message.reply_text(
        "✅ *File diterima\\!*\n\n"
        "Sekarang isi detail soal dengan format berikut:\n\n"
        "```\n"
        "Mata Pelajaran: \\(contoh: Fisika\\)\n"
        "Jenjang: \\(SD/SMP/SMA/Kuliah\\)\n"
        "Jenis Soal: \\(Pilihan Ganda/Essay/Campuran\\)\n"
        "Jumlah Soal: \\(contoh: 30\\)\n"
        "Kesulitan: \\(Mudah/Sedang/Sulit\\)\n"
        "Topik: \\(opsional\\)\n"
        "Kunci Jawaban: \\(Ya/Tidak\\)\n"
        "```\n\n"
        "Salin format di atas, isi, lalu kirim 👇",
        parse_mode="MarkdownV2",
    )
    return WAITING_FORM


async def handle_file_invalid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle non-document messages when waiting for file."""
    await update.message.reply_text(
        "⚠️ Saya menunggu file dokumen \\(PDF/DOCX\\)\\.\n"
        "Kirim file via ikon 📎 atau ketik /batal\\.",
        parse_mode="MarkdownV2",
    )
    return WAITING_FILE


# ─── State: WAITING_FORM ──────────────────────────────────
async def handle_form(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Parse and validate the form text."""
    text = update.message.text

    # Parse form
    form_data = parse_form_text(text)

    # Validate
    errors = validate_form(form_data)
    if errors:
        error_list = "\n".join(errors)
        await update.message.reply_text(
            f"⚠️ Form belum lengkap:\n\n{error_list}\n\n"
            "Kirim ulang form yang sudah diperbaiki.",
        )
        return WAITING_FORM

    # Store form data
    context.user_data["form_data"] = form_data

    # Show summary and ask for paket
    summary = format_form_summary(form_data)

    price_basic = f"{PRICE_BASIC:,}".replace(",", ".")
    price_pro = f"{PRICE_PRO:,}".replace(",", ".")

    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    f"📄 Basic — Rp {price_basic}", callback_data="paket_basic"
                ),
            ],
            [
                InlineKeyboardButton(
                    f"📄+🌐 Pro — Rp {price_pro}", callback_data="paket_pro"
                ),
            ],
        ]
    )

    await update.message.reply_text(
        f"{summary}\n\n"
        "Pilih paket output:",
        reply_markup=keyboard,
    )
    return WAITING_PAKET


# ─── State: WAITING_PAKET ─────────────────────────────────
async def handle_paket(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle paket selection callback."""
    query = update.callback_query
    await query.answer()

    paket = "basic" if query.data == "paket_basic" else "pro"
    context.user_data["paket"] = paket

    price = PRICE_BASIC if paket == "basic" else PRICE_PRO
    price_str = f"{price:,}".replace(",", ".")
    paket_label = "Basic — PDF Soal" if paket == "basic" else "Pro — PDF + Form Online"

    form = context.user_data.get("form_data", {})
    file_name = context.user_data.get("file_name", "—")

    summary = (
        f"📋 *RINGKASAN ORDER*\n"
        f"─────────────────────────\n"
        f"📎 File       : {_escape_md(file_name)}\n"
        f"📚 Mapel      : {_escape_md(form.get('mata_pelajaran', '—'))}\n"
        f"🏫 Jenjang    : {_escape_md(form.get('jenjang', '—'))}\n"
        f"📋 Jenis      : {_escape_md(form.get('jenis_soal', '—'))}\n"
        f"🔢 Jumlah     : {form.get('jumlah_soal', '—')}\n"
        f"📦 Paket      : *{_escape_md(paket_label)}*\n"
        f"💰 Total      : *Rp {_escape_md(price_str)}*\n"
        f"─────────────────────────"
    )

    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✅ Konfirmasi Order", callback_data="confirm_yes"),
                InlineKeyboardButton("❌ Batal", callback_data="confirm_no"),
            ],
        ]
    )

    await query.edit_message_text(
        summary,
        parse_mode="MarkdownV2",
        reply_markup=keyboard,
    )
    return CONFIRM_ORDER


# ─── State: CONFIRM_ORDER ─────────────────────────────────
async def handle_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle order confirmation — create order + upload file + get payment URL."""
    query = update.callback_query
    await query.answer()

    if query.data == "confirm_no":
        await query.edit_message_text("❌ Order dibatalkan.")
        await query.message.reply_text(
            "Kembali ke menu utama.",
            reply_markup=MAIN_MENU_KEYBOARD,
        )
        context.user_data.clear()
        return ConversationHandler.END

    # confirm_yes → create order & upload & get payment
    await query.edit_message_text("⏳ Membuat order dan mengupload file...")

    file_bytes = context.user_data.get("file_bytes")
    file_type = context.user_data.get("file_type")
    form_data = context.user_data.get("form_data", {})
    paket = context.user_data.get("paket", "basic")
    user = update.effective_user

    try:
        # Step 1: Create order in D1
        order = workers_api.create_order(
            chat_id=user.id,
            paket=paket,
            form_data=form_data,
            file_type=file_type,
            username=user.username,
        )
        order_id = order["order_id"]
        amount = order["amount"]

        # Step 2: Upload file to R2
        workers_api.upload_file(order_id, file_bytes, file_type)

        # Step 3: Get Midtrans Snap payment URL
        snap_url = workers_api.get_snap_url(order_id)

        price_str = f"{amount:,}".replace(",", ".")

        # Send payment button
        payment_keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        f"💳 Bayar Rp {price_str} via Midtrans →",
                        url=snap_url,
                    ),
                ],
            ]
        )

        await query.message.reply_text(
            f"✅ *Order berhasil dibuat\\!*\n\n"
            f"🆔 Order ID: `{order_id}`\n"
            f"💰 Total: Rp {_escape_md(price_str)}\n\n"
            "Klik tombol di bawah untuk membayar:\n"
            "Tersedia: Transfer Bank, QRIS, GoPay, OVO, ShopeePay, dll\\.\n\n"
            "⚠️ Link aktif *1 jam*\\.",
            parse_mode="MarkdownV2",
            reply_markup=payment_keyboard,
        )

        await query.message.reply_text(
            "Setelah pembayaran berhasil, kamu akan menerima notifikasi otomatis di sini\\. 📩",
            parse_mode="MarkdownV2",
            reply_markup=MAIN_MENU_KEYBOARD,
        )

    except Exception as e:
        logger.error(f"Order creation/upload/payment failed: {e}")
        await query.message.reply_text(
            "❌ Terjadi kesalahan saat membuat order.\n"
            "Silakan coba lagi nanti atau hubungi admin.",
            reply_markup=MAIN_MENU_KEYBOARD,
        )

    # Clear temp data
    context.user_data.clear()
    return ConversationHandler.END


# ─── Cancel ───────────────────────────────────────────────
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /batal command — cancel conversation."""
    context.user_data.clear()
    await update.message.reply_text(
        "❌ Proses dibatalkan. Kembali ke menu utama.",
        reply_markup=MAIN_MENU_KEYBOARD,
    )
    return ConversationHandler.END


# ─── Helper ───────────────────────────────────────────────
def _escape_md(text: str) -> str:
    """Escape special characters for MarkdownV2."""
    if not isinstance(text, str):
        text = str(text)
    special_chars = r"_*[]()~`>#+-=|{}.!"
    for char in special_chars:
        text = text.replace(char, f"\\{char}")
    return text


# ─── Build ConversationHandler ────────────────────────────
def get_conversation_handler() -> ConversationHandler:
    """Build and return the main ConversationHandler."""
    return ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex(r"^📄 Buat Soal$"), buat_soal),
            CommandHandler("buat", buat_soal),
        ],
        states={
            WAITING_FILE: [
                MessageHandler(filters.Document.ALL, handle_file),
                MessageHandler(
                    ~filters.COMMAND & ~filters.Document.ALL, handle_file_invalid
                ),
            ],
            WAITING_FORM: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_form),
            ],
            WAITING_PAKET: [
                CallbackQueryHandler(handle_paket, pattern=r"^paket_"),
            ],
            CONFIRM_ORDER: [
                CallbackQueryHandler(handle_confirm, pattern=r"^confirm_"),
            ],
        },
        fallbacks=[
            CommandHandler("batal", cancel),
            CommandHandler("start", cancel),
        ],
        per_user=True,
        per_chat=True,
    )
