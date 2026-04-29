# Examy Bot — Form Parser
# Reference: CLAUDE.md Section 5 (form fields)
#
# Parses free-text form input from Telegram into structured dict.

import re
import logging

logger = logging.getLogger(__name__)

# Mapping dari label Indonesia ke key internal
FIELD_ALIASES = {
    "mata pelajaran": "mata_pelajaran",
    "mapel": "mata_pelajaran",
    "pelajaran": "mata_pelajaran",
    "jenjang": "jenjang",
    "tingkat": "jenjang",
    "jenis soal": "jenis_soal",
    "tipe soal": "jenis_soal",
    "jenis": "jenis_soal",
    "jumlah soal": "jumlah_soal",
    "jumlah": "jumlah_soal",
    "kesulitan": "kesulitan",
    "tingkat kesulitan": "kesulitan",
    "topik": "topik",
    "materi": "topik",
    "kunci jawaban": "kunci_jawaban",
    "kunci": "kunci_jawaban",
    "jawaban": "kunci_jawaban",
}


def parse_form_text(text: str) -> dict:
    """
    Parse free-text form from Telegram user into structured dict.

    Example input:
        Mata Pelajaran: Fisika
        Jenjang: SMA
        Jenis Soal: Pilihan Ganda
        Jumlah Soal: 30
        Kesulitan: Sedang
        Kunci Jawaban: Ya

    Returns:
        {
            "mata_pelajaran": "Fisika",
            "jenjang": "SMA",
            "jenis_soal": "Pilihan Ganda",
            "jumlah_soal": 30,
            "kesulitan": "Sedang",
            "kunci_jawaban": True
        }
    """
    result = {}

    for line in text.strip().split("\n"):
        line = line.strip()
        if not line or ":" not in line:
            continue

        # Split on first colon
        key_raw, value_raw = line.split(":", 1)
        key_raw = key_raw.strip().lower()
        value_raw = value_raw.strip()

        if not value_raw:
            continue

        # Match key to internal field name
        field_key = FIELD_ALIASES.get(key_raw)
        if not field_key:
            # Try partial matching
            for alias, internal_key in FIELD_ALIASES.items():
                if alias in key_raw or key_raw in alias:
                    field_key = internal_key
                    break

        if not field_key:
            logger.debug(f"Unknown form field: '{key_raw}'")
            continue

        # Type conversion
        if field_key == "jumlah_soal":
            try:
                result[field_key] = int(re.sub(r"[^\d]", "", value_raw))
            except ValueError:
                result[field_key] = value_raw
        elif field_key == "kunci_jawaban":
            result[field_key] = value_raw.lower() in ("ya", "yes", "iya", "true", "1")
        else:
            result[field_key] = value_raw

    return result


def validate_form(data: dict) -> list[str]:
    """
    Validate parsed form data. Returns list of error messages.
    Empty list = valid.
    """
    errors = []

    # Required fields
    if not data.get("mata_pelajaran"):
        errors.append("❌ *Mata Pelajaran* belum diisi")
    if not data.get("jenjang"):
        errors.append("❌ *Jenjang* belum diisi (SD/SMP/SMA/Kuliah)")
    if not data.get("jenis_soal"):
        errors.append("❌ *Jenis Soal* belum diisi (Pilihan Ganda/Essay/Campuran)")
    if not data.get("jumlah_soal"):
        errors.append("❌ *Jumlah Soal* belum diisi")
    elif isinstance(data.get("jumlah_soal"), int):
        if data["jumlah_soal"] < 1 or data["jumlah_soal"] > 100:
            errors.append("❌ *Jumlah Soal* harus 1–100")
    if not data.get("kesulitan"):
        errors.append("❌ *Kesulitan* belum diisi (Mudah/Sedang/Sulit)")

    return errors


def format_form_summary(data: dict) -> str:
    """Format parsed form data into a nice Telegram message."""
    kunci = "Ya ✅" if data.get("kunci_jawaban") else "Tidak"
    topik = data.get("topik", "—")
    return (
        f"📝 *Detail Soal*\n"
        f"─────────────────────\n"
        f"📚 Mata Pelajaran : *{data.get('mata_pelajaran', '—')}*\n"
        f"🏫 Jenjang        : *{data.get('jenjang', '—')}*\n"
        f"📋 Jenis Soal     : *{data.get('jenis_soal', '—')}*\n"
        f"🔢 Jumlah Soal    : *{data.get('jumlah_soal', '—')}*\n"
        f"⚡ Kesulitan      : *{data.get('kesulitan', '—')}*\n"
        f"📌 Topik          : *{topik}*\n"
        f"🔑 Kunci Jawaban  : *{kunci}*\n"
        f"─────────────────────"
    )
