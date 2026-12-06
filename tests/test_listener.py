"""Tes unit untuk telegram_listener.py: parsing perintah & balasan win rate."""

import os
import tempfile
import unittest
from datetime import timedelta

import data.history as history
import telegram_listener as listener


def _entry_with_results(date, session, results):
    return {
        "date": date,
        "session": session,
        "signals": [
            {
                "coin_id": f"coin-{index}",
                "symbol": f"S{index}",
                "action": "BUY",
                "entry": 1.0,
                "sl": 0.9,
                "tp1": 1.05,
                "tp2": 1.10,
                "result": result,
            }
            for index, result in enumerate(results)
        ],
    }


class TestParseCommand(unittest.TestCase):
    def test_basic_command(self):
        self.assertEqual(listener.parse_command("/wr"), "wr")

    def test_case_and_bot_mention_ignored(self):
        self.assertEqual(listener.parse_command("/WR@SinyalBot hari ini"), "wr")

    def test_non_command_returns_none(self):
        self.assertIsNone(listener.parse_command("winrate dong"))
        self.assertIsNone(listener.parse_command(""))
        self.assertIsNone(listener.parse_command(None))
        self.assertIsNone(listener.parse_command("/"))


class TestHandleUpdate(unittest.TestCase):
    def test_wr_command(self):
        handled = listener.handle_update(
            {"message": {"chat": {"id": 123}, "text": "/wr"}}
        )
        self.assertIsNotNone(handled)
        chat_id, reply = handled
        self.assertEqual(chat_id, "123")
        self.assertIn("WIN RATE", reply)

    def test_help_commands(self):
        for cmd in ("/help", "/start"):
            handled = listener.handle_update(
                {"message": {"chat": {"id": 1}, "text": cmd}}
            )
            self.assertIn("Perintah", handled[1])

    def test_unknown_command_gets_help(self):
        handled = listener.handle_update(
            {"message": {"chat": {"id": 1}, "text": "/ngab"}}
        )
        self.assertIn("tidak dikenal", handled[1])

    def test_plain_message_ignored(self):
        self.assertIsNone(
            listener.handle_update({"message": {"chat": {"id": 1}, "text": "pagi"}})
        )
        self.assertIsNone(listener.handle_update({}))


class TestFormatWrReply(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        history.HISTORY_FILE = os.path.join(self._tmp.name, "history.json")

    def tearDown(self):
        self._tmp.cleanup()

    def test_reply_contains_weekly_and_total(self):
        now = history._now_wib()
        today = now.strftime("%Y-%m-%d")
        yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
        history._save_entries(
            [
                _entry_with_results(today, history.SESSION_PAGI, [history.RESULT_TP2]),
                _entry_with_results(
                    yesterday, history.SESSION_MALAM, [history.RESULT_SL]
                ),
            ]
        )
        text = listener.format_wr_reply()
        self.assertIn("7 hari", text)
        self.assertIn("<b>50%</b> (1/2 sinyal)", text)
        self.assertIn("Total", text)

    def test_reply_without_data(self):
        text = listener.format_wr_reply()
        self.assertIn("belum ada data", text)


if __name__ == "__main__":
    unittest.main()
