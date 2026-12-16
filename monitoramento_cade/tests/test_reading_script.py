"""tools/ler_documentos.sh, with a fake ``uv`` that only records the commands: the order of the stages, and no model call without --executar."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "ler_documentos.sh"


@unittest.skipUnless(shutil.which("bash"), "precisa de bash")
class ReadingScriptTests(unittest.TestCase):
    def commands(self, *arguments: str) -> list[str]:
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "uv.log"
            fake = Path(directory) / "uv"
            fake.write_text(f'#!/usr/bin/env bash\necho "$*" >> "{log}"\n', encoding="utf-8")
            fake.chmod(0o755)
            environment = {**os.environ, "PATH": f"{directory}{os.pathsep}{os.environ['PATH']}", "CONFIG": "ensaio.toml", "PACOTES": str(Path(directory) / "pacotes")}
            subprocess.run(["bash", str(SCRIPT), *arguments], check=True, env=environment, capture_output=True, text=True)
            return [" ".join(line.split()[1:3]) for line in log.read_text(encoding="utf-8").splitlines()]

    def test_without_executar_nothing_goes_to_the_model(self) -> None:
        self.assertEqual(self.commands(), ["case-timeline-ai-filler plan-readings", "case-timeline-ai-filler export-readings", "case-timeline-ai-runner pending"])

    def test_the_rest_is_exported_only_after_the_anchors_are_imported(self) -> None:
        expected = ["case-timeline-ai-filler plan-readings", "case-timeline-ai-filler export-readings", "case-timeline-ai-runner pending",
                    "case-timeline-ai-runner run", "case-timeline-ai-filler import-readings"] * 2 + ["case-consolidation --config", "case-consolidation --config"]
        self.assertEqual(self.commands("--executar"), expected)

    def test_the_dashboard_refresh_never_reads_documents(self) -> None:
        self.assertNotIn("ler_documentos", (ROOT / "tools" / "atualizar_painel.sh").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
