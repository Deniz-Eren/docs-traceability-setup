##
# @file     test_doxygen_templates.py
# @brief    Unit tests for Doxygen tagfile and source-link template modules
#
# @copyright
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# MIT License
#

"""Unit tests for target Doxygen converter and source-link modules."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_module(name: str, relative_path: str) -> ModuleType:
    path = REPO_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


converter = _load_module(
    "doxygen_tagfile_to_links",
    "assets/repo/tools/traceability/doxygen_tagfile_to_links.py",
)
source_links = _load_module(
    "doxygen_source_links",
    "assets/repo/config/sphinx/source_links.py",
)

SAMPLE_TAGFILE = """\
<?xml version='1.0' encoding='UTF-8' standalone='no'?>
<tagfile>
  <compound kind="file">
    <name>monitor.c</name>
    <path>src/power</path>
    <filename>monitor_8c.html</filename>
    <member kind="function">
      <name>monitor_sample</name>
      <anchorfile>monitor_8c.html</anchorfile>
      <anchor>a123456789</anchor>
    </member>
  </compound>
</tagfile>
"""


class DoxygenTemplateTests(unittest.TestCase):
    """Tests for tagfile parsing and source-link resolution."""

    def test_tagfile_parsing_and_conversion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tagfile = Path(tmp) / "doxygen.tag"
            output = Path(tmp) / "links.json"
            tagfile.write_text(SAMPLE_TAGFILE, encoding="utf-8")
            data = converter.convert_tagfile(tagfile, output)
            raw = output.read_text(encoding="utf-8")

        self.assertEqual(data["schema_version"], 1)
        entry = data["files"]["src/power/monitor.c"]
        self.assertEqual(entry["page"], "monitor_8c.html")
        self.assertEqual(entry["source"], "monitor_8c_source.html")
        self.assertEqual(
            entry["members"]["monitor_sample"],
            "monitor_8c.html#a123456789",
        )
        self.assertEqual(json.loads(raw), data)
        self.assertTrue(raw.endswith("\n"))

    def test_source_link_rewriting(self) -> None:
        link_map = {
            "files": {
                "src/power/monitor.c": {
                    "page": "monitor_8c.html",
                    "source": "monitor_8c_source.html",
                }
            }
        }
        self.assertEqual(
            source_links.resolve_source_link(
                "src/power/monitor.c",
                12,
                link_map,
                relative_link_base="../doxygen/html",
                from_docname="60-verification/code-trace",
            ),
            "../../doxygen/html/monitor_8c_source.html#l00012",
        )
        self.assertEqual(
            source_links.resolve_source_link(
                "src/power/monitor.c",
                7,
                link_map,
                relative_link_base="../doxygen/html",
                doxygen_external_base_url="https://docs.example.com/doxygen/",
            ),
            "https://docs.example.com/doxygen/"
            "monitor_8c_source.html#l00007",
        )
        self.assertEqual(
            source_links.resolve_source_link(
                "src/power/monitor.c",
                7,
                link_map,
                relative_link_base="../doxygen/html",
                docs_external_base_url="https://docs.example.com/manual/",
            ),
            "https://docs.example.com/doxygen/html/"
            "monitor_8c_source.html#l00007",
        )
        self.assertIsNone(
            source_links.resolve_source_link("src/other.c", 1, link_map)
        )


if __name__ == "__main__":
    unittest.main()
