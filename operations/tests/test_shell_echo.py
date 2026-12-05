import os
from unittest import TestCase
from unittest.mock import patch

from operations.posix_shell import run


class ShellEchoTests(TestCase):
    @patch.dict(os.environ, {"OPSWATCH_NATIVE_SHELL": "0"})
    def test_echo_outputs_arguments_and_newline(self):
        for command, expected in (
            ("echo ok", "ok\n"),
            ('echo "hello world" 운영자', "hello world 운영자\n"),
            ("echo", "\n"),
        ):
            with self.subTest(command=command):
                result = run(command, cwd=".", timeout=1)
                self.assertEqual(result.stdout, expected)
                self.assertEqual(result.stderr, "")
                self.assertEqual(result.returncode, 0)

    @patch.dict(os.environ, {"OPSWATCH_NATIVE_SHELL": "0"})
    def test_echo_preserves_quoted_semicolon_and_command_order(self):
        result = run('echo "first;second";echo ok', cwd=".", timeout=1)
        self.assertEqual(result.stdout, "first;second\nok\n")
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 0)
