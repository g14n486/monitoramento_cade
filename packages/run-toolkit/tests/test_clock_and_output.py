import io
import unittest
from datetime import datetime

from run_toolkit.clock import utc_now_iso
from run_toolkit.json_output import emit_json


class ClockTests(unittest.TestCase):
    def test_the_default_timestamp_is_utc_to_the_second(self) -> None:
        stamp = utc_now_iso()
        self.assertTrue(stamp.endswith("+00:00"))
        self.assertEqual(datetime.fromisoformat(stamp).microsecond, 0)

    def test_a_finer_timestamp_can_be_asked_for(self) -> None:
        self.assertEqual(len(utc_now_iso("microseconds")), len("2026-12-10T12:00:00.000000+00:00"))


class JsonOutputTests(unittest.TestCase):
    def test_json_keeps_accents_and_is_indented(self) -> None:
        stream = io.StringIO()
        emit_json({"situação": "ok"}, stream)
        self.assertEqual(stream.getvalue(), '{\n  "situação": "ok"\n}\n')


if __name__ == "__main__":
    unittest.main()
