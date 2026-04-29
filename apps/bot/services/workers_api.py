# Examy Bot — Workers API Client
# Reference: CLAUDE.md Section 9
#
# Bot Python tidak punya database/storage sendiri.
# Semua operasi data lewat HTTP ke Cloudflare Workers API.

import logging
import requests
from config import WORKERS_URL, WORKERS_KEY

logger = logging.getLogger(__name__)


def _headers(content_type: str = "application/json") -> dict:
    """Standard headers with shared secret auth."""
    return {"X-Secret": WORKERS_KEY, "Content-Type": content_type}


def create_order(
    chat_id: int,
    paket: str,
    form_data: dict,
    file_type: str,
    username: str | None = None,
) -> dict:
    """
    Create a new order in D1 via Workers API.

    POST /api/orders
    Returns: { order_id, r2_key, amount }
    """
    try:
        res = requests.post(
            f"{WORKERS_URL}/api/orders",
            json={
                "chat_id": str(chat_id),
                "paket": paket,
                "form_data": form_data,
                "file_type": file_type,
                "telegram_username": username,
            },
            headers=_headers(),
            timeout=15,
        )
        res.raise_for_status()
        return res.json()
    except requests.RequestException as e:
        logger.error(f"create_order failed: {e}")
        raise


def upload_file(order_id: str, file_bytes: bytes, file_type: str) -> dict:
    """
    Upload file to R2 via Workers proxy endpoint.

    POST /api/orders/{id}/upload-url
    Body: raw binary file data
    Returns: { success, r2_key, size_bytes }
    """
    content_type = (
        "application/pdf"
        if file_type == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    try:
        res = requests.post(
            f"{WORKERS_URL}/api/orders/{order_id}/upload-url",
            data=file_bytes,
            headers=_headers(content_type),
            timeout=30,
        )
        res.raise_for_status()
        return res.json()
    except requests.RequestException as e:
        logger.error(f"upload_file failed: {e}")
        raise


def get_order(order_id: str) -> dict:
    """
    Get order details from D1 via Workers API.

    GET /api/orders/{id}
    Returns: full order object
    """
    try:
        res = requests.get(
            f"{WORKERS_URL}/api/orders/{order_id}",
            headers=_headers(),
            timeout=10,
        )
        res.raise_for_status()
        return res.json()
    except requests.RequestException as e:
        logger.error(f"get_order failed: {e}")
        raise


def get_snap_url(order_id: str) -> str:
    """
    Create Midtrans Snap transaction, return redirect URL.
    (Will be used in Sprint 3)

    POST /api/orders/{id}/payment
    Returns: snap_url string
    """
    try:
        res = requests.post(
            f"{WORKERS_URL}/api/orders/{order_id}/payment",
            headers=_headers(),
            timeout=10,
        )
        res.raise_for_status()
        return res.json()["snap_url"]
    except requests.RequestException as e:
        logger.error(f"get_snap_url failed: {e}")
        raise
