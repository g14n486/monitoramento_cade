import tempfile
import unittest
from pathlib import Path

from sei_collector.portal.http_models import HttpRequest
from sei_collector.portal.traffic import RequestKind, TrafficMeter, classify_request
from sei_collector.settings import SessionBudget

BASE = "https://sei.cade.gov.br/sei/modulos/pesquisa/"
MIB = 1024 * 1024


class FakeClock:
    """Wall clock the meter reads; sleeping just moves it forward."""

    def __init__(self) -> None:
        self.now = 1_000_000.0
        self.slept: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


class RequestKindTests(unittest.TestCase):
    def test_each_portal_endpoint_has_its_own_kind(self) -> None:
        cases = [
            (HttpRequest(BASE + "md_pesq_processo_pesquisar.php?acao_externa=x"), RequestKind.SEARCH_FORM),
            (HttpRequest(BASE + "md_pesq_processo_pesquisar.php?acao_externa=x", {"q": "1"}), RequestKind.SEARCH),
            (HttpRequest(BASE + "md_pesq_processo_exibir.php?token"), RequestKind.CASE_PAGE),
            (HttpRequest(BASE + "md_pesq_documento_consulta_externa.php?token"), RequestKind.DOCUMENT),
            (HttpRequest("https://sei.cade.gov.br/sei/outra.php"), RequestKind.OTHER),
        ]
        for request, kind in cases:
            with self.subTest(url=request.url):
                self.assertEqual(classify_request(request), kind)


class TrafficMeterTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.state_path = Path(directory.name) / "traffic_session.json"
        self.clock = FakeClock()
        self.announcements: list[str] = []

    def meter(self, *, max_requests: int = 3, max_mib: int = 100, rest_minutes: float = 30) -> TrafficMeter:
        budget = SessionBudget(max_requests=max_requests, max_mib=max_mib, rest_minutes=rest_minutes)
        return TrafficMeter(budget, self.state_path, clock=self.clock.time, sleep=self.clock.sleep, announce=self.announcements.append)

    def send(self, meter: TrafficMeter, kind: RequestKind = RequestKind.DOCUMENT, byte_count: int = 0, *, gap: float = 3) -> None:
        meter.rest_if_session_spent()
        meter.record(kind, byte_count)
        self.clock.now += gap

    def test_rests_for_the_configured_time_once_the_request_budget_is_spent(self) -> None:
        meter = self.meter(max_requests=3)
        for _ in range(3):
            self.send(meter)
        self.assertEqual(self.clock.slept, [])

        self.send(meter)
        self.assertEqual(len(self.clock.slept), 1)
        self.assertAlmostEqual(self.clock.slept[0], 30 * 60 - 3)
        self.assertEqual(meter.run_totals().rests, 1)
        self.assertIn("3 requisições", self.announcements[0])

    def test_rests_when_the_byte_budget_is_spent_before_the_request_budget(self) -> None:
        meter = self.meter(max_requests=100, max_mib=2)
        self.send(meter, byte_count=2 * MIB)
        self.send(meter)
        self.assertEqual(len(self.clock.slept), 1)

    def test_an_idle_gap_as_long_as_the_rest_starts_a_new_session(self) -> None:
        meter = self.meter(max_requests=3)
        for _ in range(3):
            self.send(meter)
        self.clock.now += 30 * 60

        self.send(meter)
        self.assertEqual(self.clock.slept, [])
        self.assertEqual(meter.run_totals().rests, 0)

    def test_a_new_process_inherits_the_session_so_back_to_back_runs_cannot_skip_the_rest(self) -> None:
        first_run = self.meter(max_requests=3)
        for _ in range(3):
            self.send(first_run)

        second_run = self.meter(max_requests=3)
        self.send(second_run)
        self.assertEqual(len(self.clock.slept), 1)

    def test_run_totals_count_requests_by_kind_and_bytes_received(self) -> None:
        meter = self.meter(max_requests=100)
        self.send(meter, RequestKind.SEARCH_FORM, 10)
        self.send(meter, RequestKind.CASE_PAGE, 20)
        self.send(meter, RequestKind.DOCUMENT, 30)
        self.send(meter, RequestKind.DOCUMENT, 40)

        totals = meter.run_totals()
        self.assertEqual(totals.requests_by_kind, {"formulario": 1, "ficha": 1, "peca": 2})
        self.assertEqual((totals.bytes_received, totals.rests), (100, 0))

    def test_session_description_states_what_was_sent_since_the_last_rest(self) -> None:
        meter = self.meter(max_requests=100)
        self.send(meter, byte_count=MIB, gap=60)
        self.send(meter, byte_count=MIB, gap=60)
        self.assertEqual(meter.describe_session(), "2 requisições e 2.0 MiB em 1 min desde o último descanso")

    def test_unreadable_state_file_starts_a_fresh_session(self) -> None:
        self.state_path.write_text("not json", encoding="utf-8")
        meter = self.meter(max_requests=3)
        self.send(meter)
        self.assertEqual(self.clock.slept, [])


if __name__ == "__main__":
    unittest.main()
