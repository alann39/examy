# Examy Bot — Entry Point
# Reference: CLAUDE.md Section 9, 16
#
# Dual-mode: Telegram polling (async) + Flask web server (sync)
# - Flask: GET /health (UptimeRobot), POST /notify (Workers callback)
# - Telegram: ConversationHandler for order flow

import asyncio
import logging
import os
import sys
import threading

from flask import Flask, request, jsonify
from telegram import Bot
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
)

from config import TELEGRAM_TOKEN, BOT_SECRET, PORT
from handlers.start import start_command, help_command
from handlers.conversation import get_conversation_handler

# ── Logging ───────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ── Flask app (health check + notify endpoint) ───────────
flask_app = Flask(__name__)

# Store the telegram bot instance for notify endpoint
_bot_instance: Bot | None = None
_event_loop: asyncio.AbstractEventLoop | None = None


@flask_app.route("/health", methods=["GET"])
def health():
    """Health check for UptimeRobot."""
    return jsonify({"status": "ok", "service": "examy-bot"})


@flask_app.route("/notify", methods=["POST"])
def notify():
    """
    Receive notifications from Workers API.
    Workers calls this when:
    - Payment confirmed (Sprint 3)
    - n8n processing done (Sprint 4)
    """
    # Verify secret
    if request.headers.get("X-Secret") != BOT_SECRET:
        return jsonify({"error": "unauthorized"}), 401

    data = request.get_json()
    if not data:
        return jsonify({"error": "no data"}), 400

    chat_id = data.get("chat_id")
    notif_type = data.get("type")

    if not chat_id or not notif_type:
        return jsonify({"error": "missing chat_id or type"}), 400

    logger.info(f"Notify: type={notif_type}, chat_id={chat_id}")

    # Send message to user via Telegram
    if _bot_instance and _event_loop:
        try:
            if notif_type == "processing":
                future = asyncio.run_coroutine_threadsafe(
                    _bot_instance.send_message(
                        chat_id=int(chat_id),
                        text="✅ Pembayaran berhasil!\nSoal kamu sedang dibuat... ⏳ (1–3 menit)",
                    ),
                    _event_loop,
                )
                future.result(timeout=10)
            elif notif_type == "done":
                pdf_url = data.get("pdf_url", "")
                fillout_url = data.get("fillout_url")
                msg = "🎉 Soal siap!\n\n"
                msg += f"⬇️ Unduh PDF: {pdf_url}\n"
                if fillout_url:
                    msg += f"🌐 Form Online: {fillout_url}\n"
                msg += "\n⚠️ Link aktif 30 menit."

                future = asyncio.run_coroutine_threadsafe(
                    _bot_instance.send_message(chat_id=int(chat_id), text=msg),
                    _event_loop,
                )
                future.result(timeout=10)
        except Exception as e:
            logger.error(f"Failed to send notify message: {e}")
            return jsonify({"error": str(e)}), 500

    return jsonify({"ok": True})


def run_flask():
    """Run Flask in a separate thread."""
    flask_app.run(host="0.0.0.0", port=PORT, debug=False, use_reloader=False)


# ── Main ──────────────────────────────────────────────────
def main():
    global _bot_instance, _event_loop

    if not TELEGRAM_TOKEN:
        logger.error("TELEGRAM_TOKEN not set! Check your .env file.")
        sys.exit(1)

    logger.info("Starting Examy Bot...")

    # Build telegram application
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    # Store bot instance for Flask notify endpoint
    _bot_instance = app.bot

    # Register handlers
    # 1. Commands
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))

    # 2. Main conversation flow
    conv_handler = get_conversation_handler()
    app.add_handler(conv_handler)

    # 3. Fallback: ❓ Bantuan button
    app.add_handler(
        MessageHandler(filters.Regex(r"^❓ Bantuan$"), help_command)
    )

    # Start Flask in background thread
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    logger.info(f"Flask health/notify server running on port {PORT}")

    # Start Telegram polling (this blocks)
    logger.info("Starting Telegram polling...")
    _event_loop = asyncio.get_event_loop()
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
