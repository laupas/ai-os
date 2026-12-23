"""Runs one script in the sandbox, as the image build's check that `run_python`
works there: `python -m aios.sandbox.smoke_test`. Exits non-zero when it does not."""

import io
import sys
from pathlib import Path

from openpyxl import load_workbook

from aios.config.python_config import PythonConfig
from aios.config.settings import Settings
from aios.sandbox.python_sandbox import PythonSandbox
from aios.sandbox.wasi_python import WasiPython

SCRIPT = """
import json, os, openpyxl
from openpyxl.comments import Comment
from openpyxl.styles import PatternFill
rows = json.load(open("/in/rows.json"))
book = openpyxl.Workbook()
sheet = book.active
for row in rows:
    sheet.append(row)
sheet["A1"].fill = PatternFill("solid", fgColor="92D050")
sheet["A1"].comment = Comment("check", "ai-os")
book.save("/out/check.xlsx")
print(sum(r[1] for r in rows))
print(",".join(sorted(os.environ)))
"""


OWN = ("HOME", "PYTHONDONTWRITEBYTECODE", "PYTHONPATH", "PYTHONUTF8", "TMPDIR")
"""The only environment variables a script sees (`PythonSandbox`)."""


def main() -> int:
    sandbox = PythonSandbox(WasiPython(Settings().wasi_python), lambda: PythonConfig(seconds=60))
    if not sandbox.available:
        print("python.wasm is missing", file=sys.stderr)
        return 1
    run = sandbox.run(SCRIPT, {"rows.json": b'[["a", 1.5], ["b", 2.25]]'})
    lines = run.stdout.split()
    if run.exit_code != 0 or not lines or lines[0] != "3.75":
        print(f"the script failed: {run.exit_code} {run.stopped}\n{run.stderr}", file=sys.stderr)
        return 1
    if lines[1:] != [",".join(sorted(OWN))]:
        print(f"the sandbox sees more than its own environment: {run.stdout}", file=sys.stderr)
        return 1
    sheet = load_workbook(io.BytesIO(run.files["check.xlsx"])).active
    if sheet["A1"].comment is None or sheet.max_row != 2:
        print("the workbook is not right", file=sys.stderr)
        return 1
    print(f"run_python works ({Path(Settings().wasi_python)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
