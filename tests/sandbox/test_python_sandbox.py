import io
import os
from pathlib import Path

import pytest
from openpyxl import load_workbook

from aios.config.python_config import PythonConfig
from aios.sandbox.python_sandbox import PythonSandbox
from aios.sandbox.wasi_python import WasiPython

RUNTIME = WasiPython(Path(os.environ.get("AIOS_WASI_PYTHON", "/opt/wasi-python")))
needs_runtime = pytest.mark.skipif(
    not RUNTIME.available, reason="python.wasm is only in the image (AIOS_WASI_PYTHON)"
)


def _sandbox(**limits: int) -> PythonSandbox:
    config = PythonConfig(**{"seconds": 30, **limits})
    return PythonSandbox(RUNTIME, lambda: config)


def test_without_the_runtime_it_says_it_is_not_available(tmp_path) -> None:
    assert not PythonSandbox(WasiPython(tmp_path), lambda: PythonConfig()).available


@needs_runtime
def test_a_script_reads_its_inputs_and_writes_a_formatted_workbook() -> None:
    run = _sandbox().run(
        """
import json, openpyxl
from openpyxl.styles import PatternFill
rows = json.load(open("/in/rows.json"))
book = openpyxl.Workbook()
for row in rows:
    book.active.append(row)
book.active["A1"].fill = PatternFill("solid", fgColor="FFFF00")
book.save("/out/sum.xlsx")
print(sum(r[1] for r in rows))
""",
        {"rows.json": b'[["a", 1.25], ["b", 2]]'},
    )
    assert run.exit_code == 0 and run.stdout.strip() == "3.25" and run.stopped is None
    sheet = load_workbook(io.BytesIO(run.files["sum.xlsx"])).active
    assert sheet["B2"].value == 2 and sheet["A1"].fill.fgColor.rgb.endswith("FFFF00")


@needs_runtime
def test_a_script_sees_nothing_of_ai_os(monkeypatch) -> None:
    monkeypatch.setenv("AIOS_SECRETS_KEY", "never-seen")
    run = _sandbox().run(
        """
import os, socket
print(sorted(os.environ))
for path in ["/proc/1/environ", "/etc/passwd", "/data", "/app", "/opt/wasi-python"]:
    try:
        open(path).read(1)
        print("OPEN", path)
    except Exception:
        pass
for path in ["/in/new", "/lib/new", "/site/new", "/job/main.py"]:
    try:
        open(path, "w").write("x")
        print("WRITABLE", path)
    except Exception:
        pass
try:
    socket.create_connection(("1.1.1.1", 80), 1)
    print("NETWORK")
except Exception:
    pass
""",
        {},
    )
    assert run.exit_code == 0, run.stderr
    assert "AIOS" not in run.stdout and "never-seen" not in run.stdout
    assert "OPEN" not in run.stdout and "WRITABLE" not in run.stdout
    assert "NETWORK" not in run.stdout


@needs_runtime
def test_a_script_is_stopped_when_it_runs_too_long_or_writes_too_much() -> None:
    late = _sandbox(seconds=5).run("while True:\n    pass", {})
    assert late.stopped == "time" and late.exit_code is None
    big = _sandbox(disk_mb=2).run(
        "f = open('/out/big.bin', 'wb')\nwhile True:\n    f.write(b'x' * 100_000)", {}
    )
    assert big.stopped == "disk" and big.files == {}


@needs_runtime
def test_exit_codes_errors_and_only_plain_files_come_back() -> None:
    run = _sandbox().run(
        "import os, sys\nos.mkdir('/out/dir')\nopen('/out/a.md', 'w').write('# A')\n"
        "print('done')\nraise SystemExit(3)",
        {},
    )
    assert run.exit_code == 3 and run.stdout.strip() == "done"
    assert list(run.files) == ["a.md"]
    crash = _sandbox().run("raise ValueError('bad row')", {})
    assert crash.exit_code == 1 and "bad row" in crash.stderr
