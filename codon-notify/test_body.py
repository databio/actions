"""codon-notify/body.py: the message and the AI buttons.

Run: python3 -m unittest discover -s codon-notify -p 'test_*.py'
"""

import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "body", Path(__file__).resolve().parent / "body.py"
)
body = importlib.util.module_from_spec(spec)
spec.loader.exec_module(body)

ENV = {
    "STATUS": "failure",
    "MESSAGE": "BEDbase upload",
    "STEP": "Upload samples",
    "DETAILS": "",
    "REPO": "databio/bedbase-loader",
    "RUN_URL": "https://github.com/databio/bedbase-loader/actions/runs/9",
    "RUN_ID": "9",
    "RUN_ATTEMPT": "2",
    "AI_ACTIONS": "",
}


class Message(unittest.TestCase):
    def test_text_leads_with_the_result(self):
        self.assertEqual(
            body.build(ENV),
            {
                "text": "❌ **BEDbase upload failed**\nFailed step: Upload samples\n"
                "[Run log](https://github.com/databio/bedbase-loader/actions/runs/9)"
                " · bedbase-loader"
            },
        )
        ok = body.build({**ENV, "STATUS": "success", "DETAILS": "42 rows"})
        self.assertEqual(
            ok["text"].splitlines()[:2], ["✅ **BEDbase upload succeeded**", "42 rows"]
        )
        self.assertTrue(
            body.build({**ENV, "STATUS": "odd"})["text"].startswith(
                "❔ **BEDbase upload: odd**"
            )
        )

    def test_text_is_capped(self):
        self.assertEqual(len(body.build({**ENV, "DETAILS": "x" * 3000})["text"]), 2000)


class Buttons(unittest.TestCase):
    def test_failure_gets_the_buttons(self):
        b = body.build({**ENV, "AI_ACTIONS": "explain, fix-pr, explain"})
        payload = {
            "kind": "run",
            "repo": "databio/bedbase-loader",
            "number": 9,
            "run_attempt": 2,
        }
        self.assertEqual(
            b["buttons"],
            [
                {
                    "label": "Explore and explain",
                    "action": "itemaction.run",
                    "payload": {**payload, "preset": "explain"},
                    "style": "primary",
                },
                {
                    "label": "Fix and open PR",
                    "action": "itemaction.run",
                    "payload": {**payload, "preset": "fix-pr"},
                },
            ],
        )
        self.assertEqual(
            (b["allow"], b["once"], b["expires_in"]), ("admins", False, 604800)
        )

    def test_no_buttons_on_success_without_input_or_when_asked(self):
        self.assertNotIn(
            "buttons", body.build({**ENV, "STATUS": "success", "AI_ACTIONS": "explain"})
        )
        self.assertNotIn("buttons", body.build(ENV))
        self.assertNotIn(
            "buttons", body.build({**ENV, "AI_ACTIONS": "explain"}, buttons=False)
        )
        self.assertNotIn("allow", body.build({**ENV, "AI_ACTIONS": "nope"}))

    def test_unknown_presets_are_reported(self):
        self.assertEqual(
            body.presets("explain,nope,,fix-pr"), (["explain", "fix-pr"], ["nope"])
        )


if __name__ == "__main__":
    unittest.main()
