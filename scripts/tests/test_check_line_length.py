##
# @file     test_check_line_length.py
# @brief    Unit tests for check_line_length.py and check_text.py CLI
#
# @copyright
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# MIT License
#

"""Unit tests for `check_line_length.py` and `check_text.py`."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from check_line_length import check_file_lines  # noqa: E402
from check_text import main as check_text_main  # noqa: E402
from file_kinds import (  # noqa: E402
    KIND_C_CPP,
    KIND_MARKDOWN,
    KIND_PYTHON,
    KIND_RST,
)


class CheckLineLengthTests(unittest.TestCase):
    """Tests for line length limits, greedy packing, and exclusions."""

    def test_81_char_line_fails_80_char_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "doc.md"
            p.write_text("a" * 80 + "\n", encoding="utf-8")
            self.assertEqual(
                check_file_lines(root, Path("doc.md"), KIND_MARKDOWN, 80), []
            )
            p.write_text("a" * 81 + "\n", encoding="utf-8")
            findings = check_file_lines(root, Path("doc.md"), KIND_MARKDOWN, 80)
            self.assertEqual(len(findings), 1)
            self.assertIn("81", findings[0].message)

    def test_unpacked_markdown_fixed_without_touching_protected_blocks(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "spec.md"
            p.write_text(
                "# Title\n"
                "\n"
                "This line is short\n"
                "and should pack onto the previous line cleanly.\n"
                "\n"
                "| Col A | Col B |\n"
                "| --- | --- |\n"
                "| short | val |\n"
                "\n"
                "```python\n"
                "x = 1\n"
                "y = 2\n"
                "```\n"
                "\n"
                "````{swr} Monitor supply\n"
                "---\n"
                "id: SWR_POWER_MONITOR\n"
                "status: active\n"
                "---\n"
                "\n"
                "Short line\n"
                "that packs inside a need directive body.\n"
                "\n"
                "```{swr} Child check\n"
                ":id: SWR_POWER_MONITOR_LOW\n"
                ":status: active\n"
                "\n"
                "Child\n"
                "body.\n"
                "```\n"
                "````\n",
                encoding="utf-8",
            )
            before = check_file_lines(root, Path("spec.md"), KIND_MARKDOWN, 80)
            self.assertEqual(len(before), 3)

            after = check_file_lines(
                root, Path("spec.md"), KIND_MARKDOWN, 80, fix=True
            )
            self.assertEqual(after, [])
            content = p.read_text(encoding="utf-8")
            self.assertIn(
                "This line is short and should pack onto the previous line "
                "cleanly.",
                content,
            )
            self.assertIn(
                "---\nid: SWR_POWER_MONITOR\nstatus: active\n---", content
            )
            self.assertIn("| short | val |", content)
            self.assertIn("```python\nx = 1\ny = 2\n```", content)
            self.assertIn("Child body.", content)

    def test_python_docstrings_preserve_need_tags_and_string_literals(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "mod.py"
            p.write_text(
                "##\n"
                "# @file     mod.py\n"
                "# @brief    Sample module\n"
                "#\n"
                "# @copyright\n"
                "# Copyright (c) 2026 Example\n"
                "#\n"
                "\n"
                '"""Opening line\n'
                "wraps cleanly.\n"
                "\n"
                "# need:: COMP_POWER_MONITOR\n"
                "# need:: ARC_POWER_MONITOR\n"
                '"""\n'
                "\n"
                "# First short comment\n"
                "# line that should pack.\n"
                "def run() -> str:\n"
                '    """\n'
                "    Short docstring\n"
                "    line to pack.\n"
                '    """\n'
                '    raw = """\n'
                "    not a docstring\n"
                "    keep untouched\n"
                '    """\n'
                "    return raw\n",
                encoding="utf-8",
            )
            before = check_file_lines(root, Path("mod.py"), KIND_PYTHON, 80)
            self.assertEqual(len(before), 3)

            after = check_file_lines(
                root, Path("mod.py"), KIND_PYTHON, 80, fix=True
            )
            self.assertEqual(after, [])
            text = p.read_text(encoding="utf-8")
            self.assertIn('"""Opening line wraps cleanly.\n', text)
            self.assertIn(
                "# need:: COMP_POWER_MONITOR\n# need:: ARC_POWER_MONITOR\n",
                text,
            )
            self.assertIn("# First short comment line that should pack.", text)
            self.assertIn("    Short docstring line to pack.", text)
            self.assertIn(
                "    not a docstring\n    keep untouched\n",
                text,
            )

    def test_verbatim_file_header_notice_exempt_in_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "LICENSE.md"
            p.write_text(
                "# License\n\n"
                "Copyright (c) 2026 Example Corp\n"
                "All Rights Reserved.\n",
                encoding="utf-8",
            )
            findings = check_file_lines(
                root,
                Path("LICENSE.md"),
                KIND_MARKDOWN,
                80,
                notice_values=(
                    "Copyright (c) 2026 Example Corp",
                    "All Rights Reserved.",
                ),
            )
            self.assertEqual(findings, [])

    def test_top_of_file_yaml_frontmatter_not_packed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "SKILL.md"
            p.write_text(
                "---\n"
                "name: demo-skill\n"
                "license: MIT\n"
                "---\n\n"
                "# Demo\n\n"
                "Packed paragraph line.\n",
                encoding="utf-8",
            )
            self.assertEqual(
                check_file_lines(root, Path("SKILL.md"), KIND_MARKDOWN, 80), []
            )

    def test_rst_literal_block_not_packed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "doc.rst"
            p.write_text(
                "Heading\n=======\n\nExample::\n\n    short\n    lines\n",
                encoding="utf-8",
            )
            self.assertEqual(
                check_file_lines(root, Path("doc.rst"), KIND_RST, 80), []
            )

    def test_c_single_line_block_comment_untouched_under_fix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "clean.c"
            original = (
                "/**\n"
                " * @file     clean.c\n"
                " * @brief    Sample clean C source\n"
                " *\n"
                " * @copyright\n"
                " * Copyright (c) 2026 Example\n"
                " *\n"
                " */\n"
                "\n"
                "#include <stdint.h>\n"
                "\n"
                "/* short comment */\n"
                "/*tight*/\n"
                "/* keep  double  spacing */\n"
                "enum { TOK_WHILE = 1 };\n"
                "\n"
                "void demo(void) {\n"
                "    /* indented short comment */\n"
                "    uint64_t count = 0;\n"
                "    (void)count;\n"
                "}\n"
            )
            p.write_text(original, encoding="utf-8")
            self.assertEqual(
                check_file_lines(root, Path("clean.c"), KIND_C_CPP, 80), []
            )
            findings = check_file_lines(
                root, Path("clean.c"), KIND_C_CPP, 80, fix=True
            )
            self.assertEqual(findings, [])
            self.assertEqual(p.read_text(encoding="utf-8"), original)

    def test_c_overlong_single_line_block_comment_wraps_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "wrap.c"
            p.write_text(
                "/* This is an overlong single-line block comment that "
                "exceeds eighty columns and must wrap cleanly. */\n"
                "uint64_t a = 1;\n"
                "\n"
                "void fn(void) {\n"
                "    /* Indented single-line comment that also exceeds eighty "
                "columns and needs aligned star continuation. */\n"
                "\t/* Tab-indented single-line comment that exceeds eighty "
                "columns and wraps with a tab-aligned star line. */\n"
                "}\n"
                "\n"
                "/** Doxygen single-line comment that exceeds eighty columns "
                "and wraps cleanly onto a star continuation line. */\n"
                "void after(void);\n",
                encoding="utf-8",
            )
            findings1 = check_file_lines(
                root, Path("wrap.c"), KIND_C_CPP, 80, fix=True
            )
            self.assertEqual(findings1, [])
            after_first = p.read_text(encoding="utf-8")
            self.assertEqual(
                after_first,
                "/* This is an overlong single-line block comment that exceeds "
                "eighty columns and\n"
                " * must wrap cleanly. */\n"
                "uint64_t a = 1;\n"
                "\n"
                "void fn(void) {\n"
                "    /* Indented single-line comment that also exceeds eighty "
                "columns and needs\n"
                "     * aligned star continuation. */\n"
                "\t/* Tab-indented single-line comment that exceeds eighty "
                "columns and wraps with\n"
                "\t * a tab-aligned star line. */\n"
                "}\n"
                "\n"
                "/** Doxygen single-line comment that exceeds eighty columns "
                "and wraps cleanly\n"
                " * onto a star continuation line. */\n"
                "void after(void);\n",
            )

            # Second pass must be strictly idempotent (zero findings, zero diff)
            findings2 = check_file_lines(
                root, Path("wrap.c"), KIND_C_CPP, 80, fix=True
            )
            self.assertEqual(findings2, [])
            self.assertEqual(p.read_text(encoding="utf-8"), after_first)

    def test_c_suffix_length_accounted_for_on_wrap_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "edge.c"
            # Without " */" it is 38 chars (<= 40), with " */" it is 41 (> 40).
            p.write_text(
                "/* alpha beta gamma delta epsilon zeta */\n",
                encoding="utf-8",
            )
            findings1 = check_file_lines(
                root, Path("edge.c"), KIND_C_CPP, 40, fix=True
            )
            self.assertEqual(findings1, [])
            expected = "/* alpha beta gamma delta epsilon\n * zeta */\n"
            self.assertEqual(p.read_text(encoding="utf-8"), expected)

            findings2 = check_file_lines(
                root, Path("edge.c"), KIND_C_CPP, 40, fix=True
            )
            self.assertEqual(findings2, [])
            self.assertEqual(p.read_text(encoding="utf-8"), expected)

    def test_c_multiline_block_comments_pack_and_preserve_closer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "multi.c"
            p.write_text(
                "/* First short line\n"
                " * second short line.\n"
                " */\n"
                "int a = 1;\n"
                "\n"
                "/*\n"
                " * Standalone opener line\n"
                " * packs with next line.\n"
                " */\n"
                "int b = 2;\n"
                "\n"
                "/* Trailing closer line\n"
                " * must keep its delimiter. */\n"
                "uint64_t c = 3;\n"
                "\n"
                "/** Doxygen opener line\n"
                " * packs with continuation. */\n"
                "void d(void);\n",
                encoding="utf-8",
            )
            before = check_file_lines(root, Path("multi.c"), KIND_C_CPP, 80)
            self.assertEqual(len(before), 4)

            findings1 = check_file_lines(
                root, Path("multi.c"), KIND_C_CPP, 80, fix=True
            )
            self.assertEqual(findings1, [])
            after_first = p.read_text(encoding="utf-8")
            self.assertEqual(
                after_first,
                "/* First short line second short line.\n"
                " */\n"
                "int a = 1;\n"
                "\n"
                "/*\n"
                " * Standalone opener line packs with next line.\n"
                " */\n"
                "int b = 2;\n"
                "\n"
                "/* Trailing closer line must keep its delimiter. */\n"
                "uint64_t c = 3;\n"
                "\n"
                "/** Doxygen opener line packs with continuation. */\n"
                "void d(void);\n",
            )

            findings2 = check_file_lines(
                root, Path("multi.c"), KIND_C_CPP, 80, fix=True
            )
            self.assertEqual(findings2, [])
            self.assertEqual(p.read_text(encoding="utf-8"), after_first)

    def test_c_multi_comment_and_code_after_closer_not_mangled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "mixed.c"
            original = (
                "/* a */ int x = 1; /* b */\n"
                "/* tag */ int y = 2;\n"
                "/* first */ /* second */\n"
                "/* multi-line\n"
                " * end */ int z = 3;\n"
                "/* Note: comments start with /* and end here */\n"
                "enum { TOK_WHILE = 4 };\n"
            )
            p.write_text(original, encoding="utf-8")
            self.assertEqual(
                check_file_lines(root, Path("mixed.c"), KIND_C_CPP, 80), []
            )
            findings1 = check_file_lines(
                root, Path("mixed.c"), KIND_C_CPP, 80, fix=True
            )
            self.assertEqual(findings1, [])
            self.assertEqual(p.read_text(encoding="utf-8"), original)

            findings2 = check_file_lines(
                root, Path("mixed.c"), KIND_C_CPP, 80, fix=True
            )
            self.assertEqual(findings2, [])
            self.assertEqual(p.read_text(encoding="utf-8"), original)

    def test_c_line_comments_pack_cleanly_and_are_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "slashes.c"
            p.write_text(
                "// Single clean line comment.\n"
                "\n"
                "// First short line\n"
                "// second short line.\n"
                "\n"
                "/// Doxygen slash line\n"
                "/// continues cleanly.\n"
                "\n"
                "/* Block comment does not merge */\n"
                "// with following line comment.\n"
                "\n"
                "// Overlong line comment that exceeds eighty columns and "
                "should wrap cleanly onto a second line.\n",
                encoding="utf-8",
            )
            findings1 = check_file_lines(
                root, Path("slashes.c"), KIND_C_CPP, 80, fix=True
            )
            self.assertEqual(findings1, [])
            after_first = p.read_text(encoding="utf-8")
            self.assertIn("// Single clean line comment.\n", after_first)
            self.assertIn(
                "// First short line second short line.\n", after_first
            )
            self.assertIn(
                "/// Doxygen slash line continues cleanly.\n", after_first
            )
            self.assertIn(
                "/* Block comment does not merge */\n"
                "// with following line comment.\n",
                after_first,
            )
            self.assertNotIn("/// Doxygen slash line /", after_first)

            findings2 = check_file_lines(
                root, Path("slashes.c"), KIND_C_CPP, 80, fix=True
            )
            self.assertEqual(findings2, [])
            self.assertEqual(p.read_text(encoding="utf-8"), after_first)

    def test_markdown_task_plan_yaml_frontmatter_preserved_and_body_packed(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rel = Path("docs/records/tasks/TSK_0029.md")
            p = root / rel
            p.parent.mkdir(parents=True)
            p.write_text(
                "---\n"
                "id: TSK_0029\n"
                "status: open\n"
                "created: 2026-12-18\n"
                "updated: 2026-12-18\n"
                "---\n"
                "\n"
                "# Implementation Plan\n"
                "\n"
                "Short line\n"
                "that packs cleanly in the Markdown body.\n",
                encoding="utf-8",
            )
            before = check_file_lines(root, rel, KIND_MARKDOWN, 80)
            self.assertEqual(len(before), 1)
            after = check_file_lines(root, rel, KIND_MARKDOWN, 80, fix=True)
            self.assertEqual(after, [])
            content = p.read_text(encoding="utf-8")
            self.assertTrue(
                content.startswith(
                    "---\n"
                    "id: TSK_0029\n"
                    "status: open\n"
                    "created: 2026-12-18\n"
                    "updated: 2026-12-18\n"
                    "---\n"
                )
            )
            self.assertIn(
                "Short line that packs cleanly in the Markdown body.\n",
                content,
            )

    def test_check_text_cli_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".editorconfig").write_text(
                "root = true\n\n"
                "[*]\nmax_line_length = 80\n\n"
                "[file-header]\n01 = Copyright (c) 2026 Test\n",
                encoding="utf-8",
            )
            (root / "ok.py").write_text(
                "##\n"
                "# @file     ok.py\n"
                "# @brief    Valid module\n"
                "#\n"
                "# @copyright\n"
                "# Copyright (c) 2026 Test\n"
                "#\n"
                "\n"
                "x = 1\n",
                encoding="utf-8",
            )
            out = io.StringIO()
            err = io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc = check_text_main(["--root", str(root)])
            self.assertEqual(rc, 0, out.getvalue() + err.getvalue())

            # Bad .editorconfig yields exit code 2
            (root / ".editorconfig").write_text(
                "[*]\nmax_line_length = bogus\n", encoding="utf-8"
            )
            with (
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                rc_bad = check_text_main(["--root", str(root)])
            self.assertEqual(rc_bad, 2)


if __name__ == "__main__":
    unittest.main()
