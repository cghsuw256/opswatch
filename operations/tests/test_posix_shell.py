import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest import skipUnless
from unittest.mock import patch

from django.test import SimpleTestCase

from operations.posix_shell import run


@skipUnless(os.name == "posix", "requires /bin/sh")
class NativeShellTests(SimpleTestCase):
    def test_native_shell_supports_pipes_expansion_and_redirection(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, OPSWATCH_NATIVE_SHELL="1"):
            result = run("value=linux; printf '%s' \"$value\" | tr a-z A-Z > result; cat result",
                         cwd=directory, timeout=2)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "LINUX")
            self.assertEqual(Path(directory, "result").read_text(), "LINUX")

    def test_native_shell_preserves_exit_code_and_stderr(self):
        with patch.dict(os.environ, OPSWATCH_NATIVE_SHELL="1"):
            result = run("printf failed >&2; exit 7", cwd=Path.cwd(), timeout=2)
        self.assertEqual(result.returncode, 7)
        self.assertEqual(result.stderr, "failed")

    def test_timeout_stops_children_and_preserves_partial_output(self):
        start = monotonic()
        with patch.dict(os.environ, OPSWATCH_NATIVE_SHELL="1"):
            with self.assertRaises(subprocess.TimeoutExpired) as caught:
                run("printf started; sleep 10 & wait", cwd=Path.cwd(), timeout=0.3)
        self.assertIn(b"started", caught.exception.stdout)
        self.assertLess(monotonic() - start, 3)
