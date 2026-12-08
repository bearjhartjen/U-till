#!/usr/bin/env python3
"""Gate for the board CI workflow (U-till).

Checks that the workflow has the jobs and steps the board needs, then runs
the same ERC and DRC the CI job runs. U-till is mid-layout, so known errors and
unconnected pads are allowed up to the baselines; the gate fails only when a
count rises above one. Reports go to a temp folder; only reports/gate.xml
(ignored) is written.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "board-checks.yml"
REPORT = ROOT / "reports" / "gate.xml"
BOARD_DIR = ROOT / "HARDWARE" / "Kicadfiles" / "u-till"
BOARD = "u-till"
ERC_BASELINE = 0
DRC_BASELINE = 499          # every "; error" line, including unconnected pads
UNCONNECTED_BASELINE = 499

CASES: list[tuple[str, bool, str, float]] = []


def case(name: str, passed: bool, detail: str = "", seconds: float = 0.0) -> None:
    CASES.append((name, passed, detail, seconds))


def run(cmd: list[str]) -> tuple[int, str, float]:
    started = time.monotonic()
    try:
        done = subprocess.run(
            cmd, cwd=ROOT, capture_output=True, text=True, errors="replace"
        )
        output = (done.stdout or "") + (done.stderr or "")
        return done.returncode, output, time.monotonic() - started
    except OSError as error:
        return 127, f"cannot start {cmd[0]}: {error}", time.monotonic() - started


def check_workflow() -> None:
    try:
        import yaml
    except ImportError:
        case("the workflow check has PyYAML", False, "python3 -m pip install pyyaml")
        return

    try:
        doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        case("the workflow parses as YAML", True)
    except Exception as error:  # noqa: BLE001 - the message is the result
        case("the workflow parses as YAML", False, str(error))
        return

    if not isinstance(doc, dict):
        case("the workflow is a mapping", False, repr(type(doc)))
        return

    # Fix 4: baseline drift check
    env = doc.get("env") or {}
    case(
        "workflow env ERC_BASELINE matches module",
        str(env.get("ERC_BASELINE")) == str(ERC_BASELINE),
        f"wf={env.get('ERC_BASELINE')!r} module={ERC_BASELINE}",
    )
    case(
        "workflow env DRC_BASELINE matches module",
        str(env.get("DRC_BASELINE")) == str(DRC_BASELINE),
        f"wf={env.get('DRC_BASELINE')!r} module={DRC_BASELINE}",
    )
    case(
        "workflow env UNCONNECTED_BASELINE matches module",
        str(env.get("UNCONNECTED_BASELINE")) == str(UNCONNECTED_BASELINE),
        f"wf={env.get('UNCONNECTED_BASELINE')!r} module={UNCONNECTED_BASELINE}",
    )

    jobs = doc.get("jobs") or {}
    board = jobs.get("board") or {}
    runs_on = board.get("runs-on") or []
    if isinstance(runs_on, str):
        runs_on = [runs_on]
    case(
        "the board job runs on the cactuslab self-hosted runner",
        "self-hosted" in runs_on and "cactuslab" in runs_on,
        repr(runs_on),
    )

    guard = str(board.get("if") or "")
    case(
        "fork pull requests stay off the self-hosted runner",
        "pull_request.head.repo.full_name == github.repository" in guard,
        guard,
    )

    for job_name, job in jobs.items():
        for step in job.get("steps") or []:
            if "actions/checkout" in str(step.get("uses") or ""):
                persisted = (step.get("with") or {}).get("persist-credentials")
                case(
                    f"{job_name}: the checkout does not persist credentials",
                    persisted is False,
                    repr(persisted),
                )

    steps = "\n".join(str(step.get("run") or "") for step in board.get("steps") or [])
    for command, name in (
        ("kicad-cli sch erc", "ERC"),
        ("kicad-cli pcb drc", "DRC"),
        ("kicad-cli sch export pdf", "the schematic render"),
        ("tools/render_3d.py", "the 3D renders"),
        ("generate_interactive_bom.py", "the iBOM"),
        ("git push", "the artifact commit on a push"),
        ("x-access-token", "the artifact push is authenticated explicitly"),
        ("ERC_BASELINE", "the ERC baseline"),
        ("DRC_BASELINE", "the DRC baseline"),
        ("UNCONNECTED_BASELINE", "the unconnected baseline"),
    ):
        case(f"the workflow runs {name}", command in steps, command)

    case(
        "a stale pull request fails instead of pushing",
        "Generated board files are stale" in steps,
    )
    case(
        "the workflow links the private KiCad libraries before checking",
        "KiCad library folder" in steps,
    )
    # Fix 3: render steps must keep running after failure and check checkout outcome
    for step in board.get("steps") or []:
        run_text = str(step.get("run") or "")
        if "kicad-cli sch export pdf" in run_text or "tools/render_3d.py" in run_text:
            if_text = str(step.get("if") or "")
            step_name = str(step.get("name") or ("render step: " + run_text.strip().splitlines()[0][:60]))
            case(
                f"render step keeps running after failure: {step_name}",
                ("success() || failure()" in if_text) and ("steps.checkout.outcome" in if_text),
                if_text,
            )
    # Fix 5: DRC step still runs after a failed ERC
    for step in board.get("steps") or []:
        run_text = str(step.get("run") or "")
        if "kicad-cli pcb drc" in run_text:
            if_text = str(step.get("if") or "")
            case(
                "DRC step still runs after a failed ERC",
                "success() || failure()" in if_text,
                if_text,
            )
            break
    case(
        "fork pull requests still get the hosted render check",
        "fork-check" in jobs,
    )


def check_reports() -> None:
    with tempfile.TemporaryDirectory(prefix="board-gate-") as tmp:
        tmp_path = Path(tmp)

        erc = tmp_path / "erc.rpt"
        code, output, seconds = run(
            [
                "kicad-cli",
                "sch",
                "erc",
                "--severity-all",
                "--output",
                str(erc),
                str(BOARD_DIR / f"{BOARD}.kicad_sch"),
            ]
        )
        text = erc.read_text(encoding="utf-8", errors="replace") if erc.is_file() else output
        case("ERC runs", code == 0 and "ERC report" in text, output.strip()[-300:], seconds)
        errors = [line for line in text.splitlines() if "; error" in line]
        case(
            "ERC has no new errors above the baseline",
            len(errors) <= ERC_BASELINE,
            f"{len(errors)} error(s), baseline {ERC_BASELINE}",
        )

        drc = tmp_path / "drc.rpt"
        code, output, seconds = run(
            [
                "kicad-cli",
                "pcb",
                "drc",
                "--severity-all",
                "--refill-zones",
                "--output",
                str(drc),
                str(BOARD_DIR / f"{BOARD}.kicad_pcb"),
            ]
        )
        text = drc.read_text(encoding="utf-8", errors="replace") if drc.is_file() else output
        case("DRC runs", code == 0 and "Drc report" in text, output.strip()[-300:], seconds)
        errors = [line for line in text.splitlines() if "; error" in line]
        case(
            "DRC has no new errors above the baseline",
            len(errors) <= DRC_BASELINE,
            f"{len(errors)} error(s), baseline {DRC_BASELINE}",
        )
        match = re.search(r"Found (\d+) unconnected", text)
        unconnected = int(match.group(1)) if match else None
        case("the DRC report has an unconnected count", unconnected is not None, "no 'Found N unconnected' line")
        case("DRC has no new unconnected items above the baseline", unconnected is not None and unconnected <= UNCONNECTED_BASELINE, f"{unconnected} unconnected, baseline {UNCONNECTED_BASELINE}")


def write_report() -> int:
    failures = sum(1 for _, passed, _, _ in CASES if not passed)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<testsuite name="board-ci" tests="{len(CASES)}" failures="{failures}">',
    ]
    for name, passed, detail, seconds in CASES:
        lines.append('  <testcase name="' + escape(name, {'"': '&quot;'}) + f'" time="{seconds:.3f}">')
        if not passed:
            lines.append(
                '    <failure message="'
                + escape(detail, {'"': "&quot;"})
                + '"/>'
            )
        lines.append("  </testcase>")
    lines.append("</testsuite>")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    for name, passed, detail, _ in CASES:
        print(("PASS  " if passed else "FAIL  ") + name + (f"  [{detail}]" if detail and not passed else ""))
    print(f"{len(CASES) - failures} passed, {failures} failed -> {REPORT.relative_to(ROOT)}")
    return 0 if failures == 0 else 1


def main() -> int:
    check_workflow()
    check_reports()
    return write_report()


if __name__ == "__main__":
    sys.exit(main())
