"""Answers `sign-in start|finish|refresh` the way a service that redeems its own
codes would; the tests check what ai-os does with the answers."""

import json
import os
import sys

SETTINGS = json.loads(os.environ.get("AIOS_CONNECTOR_SETTINGS") or "{}")

if sys.argv[1:2] == ["sign-in"]:
    asked = json.loads(sys.stdin.read() or "{}")
    step = sys.argv[2]
    if step == "start":
        print(
            json.dumps(
                {
                    "authorization_endpoint": SETTINGS["login"],
                    "client_id": "service-client",
                    "scopes": ["openid"],
                    "params": {"response_mode": "query", "seen": asked["redirect_uri"]},
                    "pkce": False,
                }
            )
        )
    elif step == "finish":
        if asked["code"] != "good-code":
            sys.exit("the service refused the code")
        account = {"name": "Ada Lovelace", "details": {"Employee": "1234"}}
        signed = {"access_token": "session-1", "refresh_token": "session-1", "expires_in": 60}
        print(json.dumps({**signed, "account": account}))
    elif step == "refresh":
        renewed = asked["refresh_token"].replace("1", "2")
        signed = {"access_token": renewed, "refresh_token": renewed, "expires_in": 60}
        print(json.dumps({**signed, "note": "opened a new\nsession"}))
    sys.exit(0)
