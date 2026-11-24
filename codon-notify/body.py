#!/usr/bin/env python3
"""Build the Codon /notify body for codon-notify (stdlib only).

Reads the job's facts from the environment the action sets (STATUS, MESSAGE,
DETAILS, STEP, REPO, RUN_URL, RUN_ID, RUN_ATTEMPT, AI_ACTIONS) and prints the
JSON body. On a failure, AI_ACTIONS (a comma list from `explain` and
`fix-pr`) adds buttons that start an AI run on this failed run through the
lab portal; `--no-buttons` leaves them off (the action's fallback when Codon
refuses buttons, for example because the key has no callback yet).
"""

from __future__ import annotations

import json
import os
import sys

DISCORD_LIMIT = 2000
#: The lab portal's labels for these presets (agent-runners
#: agents/common/run-actions.json); keep them the same.
PRESET_LABELS = {"explain": "Explore and explain", "fix-pr": "Fix and open PR"}
BUTTON_EXPIRES_S = 7 * 24 * 3600

HEADS = {
    "success": "✅ **{m} succeeded**",
    "failure": "❌ **{m} failed**",
    "cancelled": "⚠️ **{m} was cancelled**",
}


def presets(raw: str) -> tuple[list[str], list[str]]:
    """(known presets in order, unknown names) from a comma list."""
    known, unknown = [], []
    for name in (p.strip() for p in raw.split(",")):
        if not name:
            continue
        (known if name in PRESET_LABELS else unknown).append(name)
    return list(dict.fromkeys(known)), unknown


def build(env: dict[str, str], buttons: bool = True) -> dict:
    status, message = env.get("STATUS", ""), env.get("MESSAGE", "")
    head = HEADS.get(status, "❔ **{m}: " + status + "**").format(m=message)
    lines = [head]
    if status == "failure" and env.get("STEP"):
        lines.append(f"Failed step: {env['STEP']}")
    if env.get("DETAILS"):
        lines.append(env["DETAILS"])
    repo = env.get("REPO", "")
    lines.append(f"[Run log]({env.get('RUN_URL', '')}) · {repo.split('/', 1)[-1]}")
    body: dict = {"text": "\n".join(lines)[:DISCORD_LIMIT]}

    names, _ = presets(env.get("AI_ACTIONS", ""))
    if buttons and status == "failure" and names and env.get("RUN_ID", "").isdigit():
        attempt = env.get("RUN_ATTEMPT", "1")
        payload = {
            "kind": "run",
            "repo": repo,
            "number": int(env["RUN_ID"]),
            "run_attempt": int(attempt) if attempt.isdigit() else 1,
        }
        body["buttons"] = [
            {
                "label": PRESET_LABELS[p],
                "action": "itemaction.run",
                "payload": {**payload, "preset": p},
                **({"style": "primary"} if i == 0 else {}),
            }
            for i, p in enumerate(names)
        ]
        body.update(allow="admins", once=False, expires_in=BUTTON_EXPIRES_S)
    return body


def main(argv: list[str]) -> int:
    _, unknown = presets(os.environ.get("AI_ACTIONS", ""))
    for name in unknown:
        print(
            f"::warning::codon-notify: unknown ai-actions preset {name!r}; use explain or fix-pr",
            file=sys.stderr,
        )
    print(json.dumps(build(dict(os.environ), buttons="--no-buttons" not in argv)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
