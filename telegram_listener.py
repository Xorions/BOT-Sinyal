"""Listener perintah Telegram (/wr, /help) via long polling getUpdates.

Bot utama (bot.py) tetap berjalan normal lewat GitHub Actions — keduanya hanya
berbagi token yang sama dan tidak saling mengganggu. Jalankan listener di
mesin yang selalu aktif (PC lokal, VPS, dsb):

    venv\\Scripts\\python.exe telegram_listener.py
"""

import logging
import sys
import time
from typing import Any, Dict, Optional, Tuple

import requests

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (ValueError, OSError):
        pass

from config import REQUEST_TIMEOUT, TELEGRAM_BOT_TOKEN
from data.history import win_rate_summary
from telegram_sender import send_telegram, TelegramSendError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("signal-bot-listener")

API_URL = "https://api.telegram.org/bot{token}/{method}"
POLL_TIMEOUT = 50  # detik, long polling

HELP_TEXT = (
    "<b>🤖 Perintah BOT Sinyal Trading</b>\n"
    "/wr — win rate sinyal (7 hari & total)\n"
    "/help — tampilkan daftar perintah"
)

WR_COMMANDS = ("wr", "winrate")
HELP_COMMANDS = ("start", "help")


def parse_command(text: Optional[str]) -> Optional[str]:
    """Ekstrak nama perintah dari pesan: '/wr@NamaBot halo' -> 'wr'."""
    if not text or not text.startswith("/"):
        return None
    token = text.split()[0][1:]
    name = token.split("@")[0].lower()
    return name or None


def _wr_line(label: str, summary: Dict[str, Any]) -> str:
    if not summary["decided"]:
        return f"{label}: belum ada data"
    line = f"{label}: <b>{summary['win_rate']:.0f}%</b> ({summary['wins']}/{summary['decided']} sinyal)"
    if summary["floating"]:
        line += f" · ⏳ {summary['floating']} floating"
    return line


def format_wr_reply() -> str:
    """Balasan /wr: win rate rolling 7 hari + keseluruhan dari history."""
    return "\n".join(
        [
            "<b>📈 WIN RATE SINYAL</b>",
            _wr_line("🗓️ 7 hari", win_rate_summary()),
            _wr_line("📊 Total", win_rate_summary(days=3650)),
            "<i>FLOATING/belum dievaluasi tidak dihitung sebagai kalah.</i>",
        ]
    )


def handle_update(update: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """Petakan satu update Telegram menjadi (chat_id, balasan); None jika diabaikan."""
    message = update.get("message") or {}
    chat_id = str(message.get("chat", {}).get("id", "") or "")
    command = parse_command(message.get("text"))
    if not chat_id or command is None:
        return None
    if command in WR_COMMANDS:
        return chat_id, format_wr_reply()
    if command in HELP_COMMANDS:
        return chat_id, HELP_TEXT
    return chat_id, "Perintah tidak dikenal.\n\n" + HELP_TEXT


def main() -> int:
    token = TELEGRAM_BOT_TOKEN.strip()
    if not token:
        log.error("TELEGRAM_BOT_TOKEN belum diisi di .env.")
        return 1

    log.info("Listener Telegram aktif — kirim /wr atau /help ke bot.")
    offset = 0
    while True:
        try:
            resp = requests.get(
                API_URL.format(token=token, method="getUpdates"),
                params={"timeout": POLL_TIMEOUT, "offset": offset},
                timeout=POLL_TIMEOUT + REQUEST_TIMEOUT,
                headers={"User-Agent": "BOT-Sinyal-Trading listener"},
            )
            payload = resp.json() if resp.status_code == 200 else {}
            if resp.status_code != 200:
                log.warning("getUpdates gagal %s: %s", resp.status_code, resp.text[:200])
                time.sleep(10)
                continue
        except requests.RequestException as exc:
            log.warning("Koneksi getUpdates error: %s", exc)
            time.sleep(10)
            continue

        for update in payload.get("result", []):
            offset = int(update.get("update_id", offset)) + 1
            handled = handle_update(update)
            if not handled:
                continue
            chat_id, reply = handled
            try:
                send_telegram(reply, chat_id=chat_id)
                log.info("Balasan terkirim ke chat %s.", chat_id)
            except TelegramSendError as exc:
                log.warning("Gagal membalas chat %s: %s", chat_id, exc)


if __name__ == "__main__":
    sys.exit(main())
