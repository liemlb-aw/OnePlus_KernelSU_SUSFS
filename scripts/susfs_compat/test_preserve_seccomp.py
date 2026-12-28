#!/usr/bin/env python3

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from preserve_seccomp import preserve_sukisu_cred, preserve_sukisu_sucompat


ORIGINAL_GATE = (
    "\tif (likely(ksu_is_seccomp_enabled()))\n"
    "\t\treturn false;\n\n"
    "\t// pass through tagged task from setuid hook\n"
    "\tif (test_thread_flag(TIF_KSU_MANAGED))\n"
    "\t\tgoto check_ptr;\n"
)


class PreserveSeccompTests(unittest.TestCase):
    def test_setuid_preserves_filter_and_marker(self):
        source = (
            "if (ksu_is_allow_uid_for_current(new_uid))\n"
            "\tgoto kill_seccomp;\n"
            "kill_seccomp:\n\tdisable_seccomp();\n"
            "\tset_thread_flag(TIF_KSU_MANAGED);\n"
        )
        result = preserve_sukisu_cred(source)
        self.assertNotIn("disable_seccomp();", result)
        self.assertIn("goto mark_managed;", result)
        self.assertIn("set_thread_flag(TIF_KSU_MANAGED);", result)
        self.assertEqual(preserve_sukisu_cred(result), result)

    def test_gate_rejects_unexpected_layout(self):
        with self.assertRaises(ValueError):
            preserve_sukisu_sucompat("unexpected upstream source")
        with self.assertRaises(ValueError):
            preserve_sukisu_sucompat(ORIGINAL_GATE * 2)

    def test_filtered_access_requires_marker_and_current_authorization(self):
        patched = preserve_sukisu_sucompat(ORIGINAL_GATE)
        self.assertEqual(preserve_sukisu_sucompat(patched), patched)
        program = (
            "#include <stdbool.h>\n"
            "#define likely(value) (value)\n"
            "#define TIF_KSU_MANAGED 1\n"
            "#define ksu_is_seccomp_enabled() filtered\n"
            "#define test_thread_flag(flag) managed\n"
            "#define __ksu_is_allow_uid_for_current(uid) authorized\n"
            "#define current_uid() ((struct uid){.val = 42})\n"
            "struct uid { int val; };\n"
            "static int filtered, managed, authorized;\n"
            "static bool check(void) {\n"
            + patched
            + "check_ptr:\n\treturn true;\n}\n"
            "int main(void) {\n"
            "  for (filtered = 0; filtered < 2; filtered++)\n"
            "    for (managed = 0; managed < 2; managed++)\n"
            "      for (authorized = 0; authorized < 2; authorized++)\n"
            "        if (check() != (!filtered || (managed && authorized)))\n"
            "          return 1;\n"
            "  return 0;\n}\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "gate-test"
            subprocess.run(
                [
                    os.environ.get("CC", "cc"), "-x", "c", "-o",
                    str(executable), "-",
                ],
                input=program,
                text=True,
                check=True,
            )
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
