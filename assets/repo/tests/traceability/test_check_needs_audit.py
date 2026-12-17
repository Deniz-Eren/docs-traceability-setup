##
# @file     test_check_needs_audit.py
# @brief    Unit tests for check_needs_audit.py model validation rules
#
# @copyright
# {{FILE_HEADER_01}}
# {{FILE_HEADER_02}}
#

"""Unit tests for `tools/traceability/check_needs_audit.py`."""

# need:: {{VER_POWER_LOW_ID}}

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "traceability"))

from check_needs_audit import audit_needs, audit_task_plans  # noqa: E402


def _make_valid_model() -> dict[str, dict[str, object]]:
    return {
        "BDR_MAGIC_LINKS": {
            "type": "bdr",
            "status": "accepted",
            "docname": "10-product/bdr/BDR_MAGIC_LINKS",
            "lineno": 5,
            "tags": [],
            "drives": ["SYS_POWER_SUPPLY"],
        },
        "SYS_POWER_SUPPLY": {
            "type": "sys",
            "status": "active",
            "docname": "20-system/power",
            "lineno": 5,
            "tags": [],
            "drives_back": ["BDR_MAGIC_LINKS"],
            "derives_back": ["SWR_POWER_MONITOR"],
            "verifies_back": ["VER_POWER_SUPPLY"],
        },
        "SWR_POWER_MONITOR": {
            "type": "swr",
            "status": "active",
            "docname": "20-system/power",
            "lineno": 15,
            "tags": [],
            "derives": ["SYS_POWER_SUPPLY"],
            "verifies_back": ["VER_POWER_MONITOR"],
        },
        "VER_POWER_SUPPLY": {
            "type": "ver",
            "status": "active",
            "docname": "60-verification/power",
            "lineno": 5,
            "tags": ["integration"],
            "verifies": ["SYS_POWER_SUPPLY"],
        },
        "VER_POWER_MONITOR": {
            "type": "ver",
            "status": "active",
            "docname": "60-verification/power",
            "lineno": 15,
            "tags": ["unit"],
            "verifies": ["SWR_POWER_MONITOR"],
        },
    }


class CheckNeedsAuditTests(unittest.TestCase):
    """Tests for `audit_needs` traceability checks."""

    def test_valid_chain_passes(self) -> None:
        self.assertEqual(audit_needs(_make_valid_model()), [])

    def test_disallowed_satisfies_between_requirements_fails(self) -> None:
        model = _make_valid_model()
        model["SWR_POWER_MONITOR"]["satisfies"] = ["SYS_POWER_SUPPLY"]
        model["SYS_POWER_SUPPLY"]["satisfies_back"] = ["SWR_POWER_MONITOR"]
        findings = audit_needs(model)
        self.assertTrue(
            any("disallowed satisfies" in m for _, _, m in findings)
        )

    def test_verifies_to_component_fails(self) -> None:
        model = _make_valid_model()
        model["COMP_POWER_MONITOR"] = {
            "type": "comp",
            "status": "active",
            "docname": "50-components/power",
            "lineno": 5,
            "tags": [],
            "satisfies": ["SWR_POWER_MONITOR"],
            "verifies_back": ["VER_POWER_MONITOR"],
        }
        model["SWR_POWER_MONITOR"]["satisfies_back"] = ["COMP_POWER_MONITOR"]
        model["VER_POWER_MONITOR"]["verifies"] = [
            "SWR_POWER_MONITOR",
            "COMP_POWER_MONITOR",
        ]
        findings = audit_needs(model)
        self.assertTrue(any("disallowed verifies" in m for _, _, m in findings))

    def test_wrong_domain_filename_fails(self) -> None:
        model = _make_valid_model()
        model["SYS_POWER_SUPPLY"]["docname"] = "20-system/thermal"
        findings = audit_needs(model)
        self.assertTrue(
            any("does not match filename" in m for _, _, m in findings)
        )

    def test_wrong_decision_filename_fails(self) -> None:
        model = _make_valid_model()
        model["BDR_MAGIC_LINKS"]["docname"] = "10-product/bdr/BDR_WRONG"
        findings = audit_needs(model)
        self.assertTrue(any("decision filename" in m for _, _, m in findings))

    def test_task_plans_missing_dir_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "docs" / "records" / "tasks"
            self.assertEqual(
                audit_needs(_make_valid_model(), tasks_dir=missing), []
            )

    def test_task_plan_valid_active_and_archived_pass(self) -> None:
        model = _make_valid_model()
        task_id = "{{TSK_POWER_MONITOR_ID}}"
        model[task_id] = {
            "type": "task",
            "status": "in_progress",
            "docname": "records/TASKS",
            "lineno": 26,
            "tags": [],
            "traces": ["SWR_POWER_MONITOR"],
        }
        model["SWR_POWER_MONITOR"]["traces_back"] = [task_id]
        with tempfile.TemporaryDirectory() as tmp:
            tasks_dir = Path(tmp) / "docs" / "records" / "tasks"
            tasks_dir.mkdir(parents=True)
            plan = tasks_dir / f"{task_id}.md"
            plan.write_text(
                "---\n"
                f"id: {task_id}\n"
                "status: in_progress\n"
                "created: 2026-12-18\n"
                "updated: 2026-12-18\n"
                "---\n"
                "\n"
                "# Detailed Plan\n"
                "\n"
                "````markdown\n"
                "```{task} Example inside code fence\n"
                "```\n"
                "````\n",
                encoding="utf-8",
            )
            self.assertEqual(audit_needs(model, tasks_dir=tasks_dir), [])

            model[task_id]["status"] = "done"
            model[task_id]["docname"] = "records/HISTORY"
            plan.write_text(
                "---\n"
                f"id: {task_id}\n"
                "status: done\n"
                "created: 2026-12-18\n"
                "updated: 2026-12-19\n"
                "---\n"
                "\n"
                "# Detailed Plan\n",
                encoding="utf-8",
            )
            self.assertEqual(audit_needs(model, tasks_dir=tasks_dir), [])

    def test_task_plan_id_mismatch_and_status_drift_fail(self) -> None:
        model = _make_valid_model()
        task_id = "{{TSK_POWER_MONITOR_ID}}"
        model[task_id] = {
            "type": "task",
            "status": "done",
            "docname": "records/HISTORY",
            "lineno": 20,
            "tags": [],
            "traces": ["SWR_POWER_MONITOR"],
        }
        model["SWR_POWER_MONITOR"]["traces_back"] = [task_id]
        with tempfile.TemporaryDirectory() as tmp:
            tasks_dir = Path(tmp) / "docs" / "records" / "tasks"
            tasks_dir.mkdir(parents=True)
            plan = tasks_dir / f"{task_id}.md"
            plan.write_text(
                "---\n"
                f"id: {task_id}\n"
                "status: open\n"
                "created: 2026-12-18\n"
                "updated: 2026-12-18\n"
                "---\n",
                encoding="utf-8",
            )
            findings = audit_task_plans(model, tasks_dir, repo_root=Path(tmp))
            self.assertTrue(
                any(
                    "does not match canonical task status" in m
                    for _, _, m in findings
                )
            )

            plan.write_text(
                "---\n"
                "id: TSK_WRONG\n"
                "status: done\n"
                "created: 2026-12-18\n"
                "updated: 2026-12-18\n"
                "---\n",
                encoding="utf-8",
            )
            findings = audit_task_plans(model, tasks_dir, repo_root=Path(tmp))
            self.assertTrue(
                any("does not match filename" in m for _, _, m in findings)
            )
            self.assertTrue(
                any("no canonical task entry" in m for _, _, m in findings)
            )

    def test_task_plan_invalid_format_dates_and_duplicate_directive_fail(
        self,
    ) -> None:
        model = _make_valid_model()
        task_id = "{{TSK_POWER_MONITOR_ID}}"
        model[task_id] = {
            "type": "task",
            "status": "open",
            "docname": "records/TASKS",
            "lineno": 26,
            "tags": [],
            "traces": ["SWR_POWER_MONITOR"],
        }
        model["SWR_POWER_MONITOR"]["traces_back"] = [task_id]
        with tempfile.TemporaryDirectory() as tmp:
            tasks_dir = Path(tmp) / "docs" / "records" / "tasks"
            tasks_dir.mkdir(parents=True)
            (tasks_dir / "bad_name.md").write_text(
                "# No frontmatter\n", encoding="utf-8"
            )
            (tasks_dir / f"{task_id}.md").write_text(
                "---\n"
                f"id: {task_id}\n"
                "status: active\n"
                "created: 2026-02-30\n"
                "updated: 18-12-2026\n"
                "---\n"
                "\n"
                "```{task} Duplicate directive\n"
                f":id: {task_id}\n"
                ":status: open\n"
                "```\n",
                encoding="utf-8",
            )
            findings = audit_task_plans(model, tasks_dir, repo_root=Path(tmp))
            msgs = [m for _, _, m in findings]
            self.assertTrue(any("configured TSK_ ID format" in m for m in msgs))
            self.assertTrue(any("missing YAML frontmatter" in m for m in msgs))
            self.assertTrue(any("invalid planning status" in m for m in msgs))
            self.assertTrue(any("invalid ISO date" in m for m in msgs))
            self.assertTrue(
                any("duplicate {task} directives" in m for m in msgs)
            )


if __name__ == "__main__":
    unittest.main()
