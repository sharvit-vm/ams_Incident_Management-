import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from infrastructure_fix.diagnostics import ams_aws_diagnostics as diagnostic


class AwsDiagnosticAssetTests(unittest.TestCase):
    def test_cpu_sampling_ignores_reused_pids_and_sorts_by_usage(self):
        before = {"1": ("app", 100, 10), "2": ("old", 30, 20), "3": ("worker", 50, 30)}
        after = {"1": ("app", 150, 10), "2": ("new", 100, 21), "3": ("worker", 70, 30)}
        with patch.object(diagnostic, "process_ticks", side_effect=[before, after]), \
             patch.object(diagnostic.os, "sysconf", return_value=100, create=True), \
             patch.object(diagnostic.time, "monotonic", side_effect=[10, 11]):
            result = diagnostic.sample_processes(sleeper=lambda _: None)
        self.assertEqual(result, [{"name": "app", "cpu_percent": 50.0},
                                  {"name": "worker", "cpu_percent": 20.0}])

    def test_service_command_is_fixed_and_rejects_shell_input(self):
        with patch.object(diagnostic.subprocess, "run", return_value=SimpleNamespace(stdout="active\n")) as run:
            self.assertEqual(diagnostic.service_status("ams-test-app.service"), "active")
            self.assertEqual(run.call_args.args[0], ["systemctl", "is-active", "ams-test-app.service"])
            with self.assertRaises(ValueError):
                diagnostic.service_status("app.service;touch /tmp/x")
            self.assertEqual(run.call_count, 1)

    def test_ssm_document_uses_only_the_pinned_command(self):
        path = Path(__file__).resolve().parents[1] / "infrastructure_fix" / "diagnostics" / "ams-aws-ssm-document.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        self.assertNotIn("parameters", document)
        self.assertEqual(document["mainSteps"][0]["inputs"]["runCommand"],
                         ["/usr/bin/python3 /usr/local/sbin/ams-aws-diagnostics ams-test-app.service"])


if __name__ == "__main__":
    unittest.main()
