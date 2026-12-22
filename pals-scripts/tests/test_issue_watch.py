import importlib.util
import json
import pathlib
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location(
    "issue_watch", pathlib.Path(__file__).parents[1] / "issue_watch.py")
watch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(watch)


def comment(cid=1, login=watch.OWNER, body="進めて", created="2001-01-02T00:00:00Z", kind="issues"):
    return {"id": cid, "user": {"login": login}, "body": body, "created_at": created,
            "html_url": f"https://github.com/{watch.REPO}/{kind}/7#issuecomment-{cid}",
            "issue_url": f"https://api.github.com/repos/{watch.REPO}/issues/7"}


STATE = {"installed_at": "2001-01-01T00:00:00Z", "processed": [2], "posted": [3]}


class TriggerTests(unittest.TestCase):
    def test_owner_reply_triggers(self):
        self.assertTrue(watch.is_trigger(comment(), STATE))

    def test_everything_else_is_ignored(self):
        for other in (comment(login="someone"), comment(body=f"x {watch.MARKER}"), comment(cid=2),
                      comment(cid=3), comment(created="1999-01-01T00:00:00Z"), comment(kind="pull")):
            self.assertFalse(watch.is_trigger(other, STATE), other)


class ParsingTests(unittest.TestCase):
    def test_limit_is_twice_the_estimate_within_bounds(self):
        self.assertEqual([watch.limit_minutes(t) for t in ("1", "20", "500", "", "x", "nan")],
                         [10, 40, 120, 30, 30, 30])

    def test_reply_status(self):
        self.assertEqual(watch.parse_reply("status: blocked\nb"), ("blocked", "b"))
        self.assertEqual(watch.parse_reply("status: nonsense\nb"),
                         ("needs-decision", "status: nonsense\nb"))


class PollTests(unittest.TestCase):
    def test_batches_per_issue_and_keeps_waiting_replies(self):
        with tempfile.TemporaryDirectory() as directory:
            watcher = watch.Watcher(pathlib.Path(directory), pathlib.Path(directory), "claude")
            watcher.state["installed_at"] = "2001-01-01T00:00:00Z"
            page = json.dumps([[comment(1), comment(4, created="2001-01-03T00:00:00Z")]])
            with mock.patch.object(watch, "gh", return_value=page), \
                    mock.patch.object(watcher, "start") as start:
                watcher.poll()
                self.assertEqual([c["id"] for c in start.call_args.args[1]], [1, 4])
                start.reset_mock()
                watcher.state["running"]["7"] = {}
                watcher.poll()
                start.assert_not_called()
                self.assertEqual(watcher.state["since"], "2001-01-02T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
