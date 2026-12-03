"""Stands in for the Claude CLI: prints its arguments and a variable, then echoes
each line of stdin as a JSON message, and ends when stdin does."""

import json
import os
import sys

print(json.dumps({"type": "args", "args": sys.argv[1:], "token": os.environ.get("TOKEN")}))
sys.stdout.flush()
for line in sys.stdin:
    print(json.dumps({"type": "echo", "line": line.strip(), "cwd": os.getcwd()}))
    sys.stdout.flush()
