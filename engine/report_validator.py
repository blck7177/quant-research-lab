from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


# Strings that indicate a section was left as a placeholder.
FORBIDDEN_STRINGS: list[str] = ["TBD", "TODO", "FIXME", "placeholder", "PLACEHOLDER"]

# Sections that must be present AND have substantive content.
# The validator checks for the exact `## <name>` header and non-placeholder body.
REQUIRED_SECTIONS: list[str] = [
    "Hypothesis",
    "Data Used",
    "Results",
    "Baseline Comparison",
    "Diagnostics Summary",
    "Failure Modes",
    "Next Iteration",
]

# Minimum non-whitespace word count for a section to be considered filled.
MIN_SECTION_WORDS = 5

# Level 0 diagnostic modules that must all be present and "ok".
REQUIRED_DIAGNOSTIC_MODULES: list[str] = [
    "subperiod_sharpe",
    "drawdown_table",
    "benchmark_comparison",
    "turnover_stats",
]

# Allowed status values written into report.md's Status section.
VALID_STATUSES = {"success", "incomplete", "failed", "rejected"}


# ---------------------------------------------------------------------------
# Markdown parsing
# ---------------------------------------------------------------------------

def _parse_sections(text: str) -> dict[str, str]:
    """Parse a Markdown document into {section_title: body_text} for ## headers."""
    sections: dict[str, str] = {}
    current_title: str | None = None
    current_lines: list[str] = []

    for line in text.splitlines():
        h2 = re.match(r"^##\s+(.+)$", line)
        if h2:
            if current_title is not None:
                sections[current_title] = "\n".join(current_lines).strip()
            current_title = h2.group(1).strip()
            current_lines = []
        else:
            if current_title is not None:
                current_lines.append(line)

    if current_title is not None:
        sections[current_title] = "\n".join(current_lines).strip()

    return sections


def _contains_forbidden(text: str) -> list[str]:
    """Return list of forbidden strings found in text."""
    found = []
    for fs in FORBIDDEN_STRINGS:
        # Match as a word boundary so 'TODO' inside a word doesn't false-positive
        if re.search(rf"\b{re.escape(fs)}\b", text, re.IGNORECASE):
            found.append(fs)
    return found


def _word_count(text: str) -> int:
    return len(text.split())


# ---------------------------------------------------------------------------
# Validation logic
# ---------------------------------------------------------------------------

def validate_report(exp_dir: Path) -> dict[str, Any]:
    """Validate a completed experiment's report.md for completeness.

    Checks:
    1. report.md exists
    2. No TBD/TODO/placeholder strings in required sections
    3. All REQUIRED_SECTIONS present with substantive content (>= MIN_SECTION_WORDS)
    4. diagnostics/diagnostics_manifest.json exists and all Level 0 modules are "ok"

    Returns a result dict with:
      - status: "success" | "incomplete" | "rejected"
      - issues: list of specific problems found
      - sections_checked: per-section results
      - diagnostics_checked: diagnostic module results
    """
    result: dict[str, Any] = {
        "experiment_id": exp_dir.name,
        "status": "incomplete",
        "issues": [],
        "sections_checked": {},
        "diagnostics_checked": {},
    }

    report_path = exp_dir / "report.md"

    # --- Gate: report must exist ---
    if not report_path.exists():
        result["status"] = "rejected"
        result["issues"].append("report.md does not exist — experiment cannot be validated")
        return result

    report_text = report_path.read_text(encoding="utf-8")
    sections = _parse_sections(report_text)

    # --- Check 1: Required sections present and filled ---
    for section in REQUIRED_SECTIONS:
        body = sections.get(section, "")
        forbidden_found = _contains_forbidden(body)
        wc = _word_count(body)
        is_empty = wc < MIN_SECTION_WORDS

        section_result: dict[str, Any] = {
            "present": section in sections,
            "word_count": wc,
            "forbidden_strings": forbidden_found,
            "passed": False,
        }

        if section not in sections:
            result["issues"].append(
                f"Missing required section: '## {section}'"
            )
        elif forbidden_found:
            result["issues"].append(
                f"Section '{section}' contains placeholder text: {forbidden_found}"
            )
        elif is_empty:
            result["issues"].append(
                f"Section '{section}' has insufficient content ({wc} words, need >= {MIN_SECTION_WORDS})"
            )
        else:
            section_result["passed"] = True

        result["sections_checked"][section] = section_result

    # --- Check 2: No forbidden strings anywhere in the document ---
    # (catch forbidden text in sections not individually checked)
    all_forbidden = _contains_forbidden(report_text)
    if all_forbidden:
        # De-duplicate with issues already logged per-section
        new_forbidden = [
            f for f in all_forbidden
            if not any(f in issue for issue in result["issues"])
        ]
        if new_forbidden:
            result["issues"].append(
                f"Report contains placeholder text globally: {new_forbidden}"
            )

    # --- Check 3: Diagnostics present and complete ---
    diag_manifest_path = exp_dir / "diagnostics" / "diagnostics_manifest.json"

    if not diag_manifest_path.exists():
        result["issues"].append(
            "diagnostics/diagnostics_manifest.json not found — "
            "run qrlab_diagnose_experiment first"
        )
        result["diagnostics_checked"]["manifest"] = "missing"
    else:
        try:
            manifest = json.loads(diag_manifest_path.read_text(encoding="utf-8"))
            modules = manifest.get("modules", {})
            for mod in REQUIRED_DIAGNOSTIC_MODULES:
                mod_status = modules.get(mod, "missing")
                result["diagnostics_checked"][mod] = mod_status
                if mod_status != "ok":
                    result["issues"].append(
                        f"Diagnostic module '{mod}' is not ok: {mod_status}"
                    )
        except Exception as e:
            result["issues"].append(f"Cannot parse diagnostics_manifest.json: {e}")
            result["diagnostics_checked"]["manifest"] = f"parse_error: {e}"

    # --- Final status ---
    if not result["issues"]:
        result["status"] = "success"
    else:
        result["status"] = "incomplete"

    return result


def apply_validation(exp_dir: Path, validation: dict[str, Any]) -> None:
    """Write the validation outcome back to the experiment directory.

    Updates:
    - report.md: rewrites the '## Status' section to reflect the new status
    - validation_result.json: full validation details
    """
    new_status = validation["status"]

    # Update ## Status in report.md
    report_path = exp_dir / "report.md"
    if report_path.exists():
        text = report_path.read_text(encoding="utf-8")
        # Replace the content of the Status section (between ## Status and next ##)
        text = re.sub(
            r"(^## Status\s*\n)(.+?)(?=\n## |\Z)",
            rf"\g<1>\n{new_status}\n",
            text,
            flags=re.DOTALL | re.MULTILINE,
        )
        report_path.write_text(text, encoding="utf-8")

    # Write validation_result.json
    result_path = exp_dir / "validation_result.json"
    result_path.write_text(
        json.dumps(validation, indent=2, sort_keys=True), encoding="utf-8"
    )
