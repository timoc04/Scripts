import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sacoa_overlay_lock_v3 import SerialLineParser, SacoaOverlayApp


class ParserTests(unittest.TestCase):
    def test_fragmented(self):
        p = SerialLineParser()
        self.assertEqual(p.feed(b"TRIG"), [])
        self.assertEqual(p.feed(b"GER\r"), [])
        self.assertEqual(p.feed(b"\n"), [b"TRIGGER"])

    def test_many(self):
        p = SerialLineParser()
        self.assertEqual(p.feed(b"TRIGGER\r\nSTATUS v3 raw=HIGH\r\nTRIGGER\n"),
                         [b"TRIGGER", b"STATUS v3 raw=HIGH", b"TRIGGER"])

    def test_bad_data_not_trigger(self):
        p = SerialLineParser()
        data = p.feed(b"TRI\xffGGER\n TRIGGER\nTRIGGERx\nSTATUS v3 TRIGGER\n")
        self.assertNotIn(b"TRIGGER", data)

    def test_overlong_resync(self):
        p = SerialLineParser()
        self.assertEqual(p.feed(b"x" * 300 + b"TRIGGER\nTRIGGER\n"), [b"TRIGGER"])

    def test_1000_messages(self):
        p = SerialLineParser()
        wire = b"TRIGGER\r\n" * 1000
        lines = []
        for i in range(0, len(wire), 7):
            lines.extend(p.feed(wire[i:i+7]))
        self.assertEqual(lines, [b"TRIGGER"] * 1000)

    def test_reconnect_discards_partial(self):
        self.assertEqual(SerialLineParser().feed(b"TRIG"), [])
        self.assertNotIn(b"TRIGGER", SerialLineParser().feed(b"GER\n"))


class AppTests(unittest.TestCase):
    def test_debounce_and_rescan_after_10_seconds(self):
        app = SacoaOverlayApp.__new__(SacoaOverlayApp)
        app.last_trigger = None
        app.hide_overlay = Mock()
        app._start_relock_timer = Mock()
        app.on_serial_trigger(100)
        app.on_serial_trigger(100.5)
        app.on_serial_trigger(110)
        self.assertEqual(app.hide_overlay.call_count, 2)
        self.assertEqual(app._start_relock_timer.call_count, 2)

    def test_cancel_startup_or_previous_timer(self):
        app = SacoaOverlayApp.__new__(SacoaOverlayApp)
        app.root = Mock()
        app.relock_timer = "old"
        app.root.after.return_value = "new"
        app._start_relock_timer()
        app.root.after_cancel.assert_called_once_with("old")
        app.root.after.assert_called_once_with(240000, app._relock)
        self.assertEqual(app.relock_timer, "new")


if __name__ == "__main__":
    unittest.main()
