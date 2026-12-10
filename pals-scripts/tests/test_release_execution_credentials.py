"""Boundary tests for the standalone probe. No AWS calls or real credentials."""
import contextlib
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
import logging
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "release_execution_credentials", Path(__file__).resolve().parents[1] / "release-execution-credentials.py",
)
P = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P)

ACCOUNT = "123456789012"
ARN = f"arn:aws:sts::{ACCOUNT}:assumed-role/release-readonly/attempt-44"
NOW = datetime(2026, 12, 10, 3, tzinfo=timezone.utc)
PROFILE = "release-readonly"
REGION = "ap-northeast-1"
REQUIRED = 5700
ARGS = [
    "--profile", PROFILE, "--region", REGION, "--account-id", ACCOUNT,
    "--expected-caller-arn", ARN, "--required-seconds", str(REQUIRED),
]
EXPORT = {
    "Version": 1,
    "AccessKeyId": "FAKE_ACCESS_KEY",
    "SecretAccessKey": "FAKE_SECRET_KEY",
    "SessionToken": "FAKE_SESSION_TOKEN",
    "Expiration": "2026-12-10T05:00:00Z",
    "AccountId": ACCOUNT,
}


class Boundary:
    def __init__(self):
        self.calls = []
        self.export = EXPORT.copy()
        self.raw = None
        self.returncode = 0
        self.export_error = None
        self.sts_error = None
        self.identity = {"Account": ACCOUNT, "Arn": ARN}
        self.partition = "aws"

    def run(self, argv, **kwargs):
        self.calls.append(("export", argv, kwargs))
        if self.export_error is not None:
            raise self.export_error
        raw = self.raw if self.raw is not None else json.dumps(self.export).encode()
        return subprocess.CompletedProcess(argv, self.returncode, stdout=raw)

    def session(self, **kwargs):
        self.calls.append(("session", kwargs))
        return self

    def config(self, **kwargs):
        self.calls.append(("config", kwargs))
        return kwargs

    def get_partition_for_region(self, region):
        self.calls.append(("partition", region))
        return self.partition

    def client(self, name, **kwargs):
        self.calls.append(("client", name, kwargs))
        return self

    def get_caller_identity(self):
        self.calls.append(("get_caller_identity",))
        print(EXPORT["SecretAccessKey"])
        import sys
        print(EXPORT["AccessKeyId"], file=sys.stderr)
        logging.getLogger("test.sts").critical(EXPORT["SessionToken"])
        if self.sts_error is not None:
            raise self.sts_error
        return self.identity


class ExecutionCredentialsTest(unittest.TestCase):
    def invoke(self, aws, args=ARGS, now=lambda: NOW):
        result, incidental_out, incidental_err = io.StringIO(), io.StringIO(), io.StringIO()
        previous_logging_disable = logging.root.manager.disable
        with contextlib.redirect_stdout(incidental_out), contextlib.redirect_stderr(incidental_err):
            exit_code = P.main(args, result, run=aws.run, now=now, session_factory=aws.session, config_factory=aws.config)
        self.assertEqual(logging.root.manager.disable, previous_logging_disable)
        self.assertEqual((incidental_out.getvalue(), incidental_err.getvalue()), ("", ""))
        raw = result.getvalue()
        self.assertEqual(len(raw.splitlines()), 1)
        for value in (ACCOUNT, ARN, *[EXPORT[key] for key in P.SECRET_KEYS]):
            self.assertNotIn(value, raw)
        return exit_code, json.loads(raw)

    def refused(self, aws, code, args=ARGS, now=lambda: NOW):
        self.assertEqual(self.invoke(aws, args, now), (2, {"status": "refused", "code": code}))

    def test_pass_uses_exact_exported_credentials_and_validates_using_only_sts(self):
        aws = Boundary()
        with patch.dict(os.environ, {
            "AWS_CONFIG_FILE": "/approved/config",
            "AWS_PROFILE": "other-profile",
            "AWS_ACCESS_KEY_ID": "ENV_ACCESS",
            "AWS_SECRET_ACCESS_KEY": "ENV_SECRET",
            "AWS_SESSION_TOKEN": "ENV_TOKEN",
            "AWS_ENDPOINT_URL_STS": "https://wrong.invalid/",
            "AWS_CA_BUNDLE": "/other/cert",
            "HTTP_PROXY": "http://wrong.invalid/",
        }):
            status, result = self.invoke(aws)
        self.assertEqual((status, result), (0, {
            "status": "passed",
            "expires_at_utc": "2026-12-10T05:00:00+00:00",
            "required_seconds": REQUIRED, "remaining_seconds": 7200,
        }))
        self.assertEqual([call[0] for call in aws.calls], ["export", "session", "config", "partition", "client", "get_caller_identity"])
        _, argv, export = aws.calls[0]
        self.assertEqual(argv, [
            "aws", "configure", "export-credentials", "--format", "process", "--profile", PROFILE,
            "--region", REGION, "--no-cli-pager", "--no-cli-auto-prompt",
        ])
        self.assertEqual(export["env"]["AWS_CONFIG_FILE"], "/approved/config")
        self.assertEqual(export["env"]["AWS_IGNORE_CONFIGURED_ENDPOINT_URLS"], "true")
        self.assertEqual(export["env"]["AWS_STS_REGIONAL_ENDPOINTS"], "regional")
        self.assertTrue(export["env"].keys() <= {*P.EXPORT_ENV_KEYS, "AWS_IGNORE_CONFIGURED_ENDPOINT_URLS", "AWS_STS_REGIONAL_ENDPOINTS"})
        self.assertEqual((export["stdin"], export["stdout"], export["stderr"], export["timeout"]),
                         (subprocess.DEVNULL, subprocess.PIPE, subprocess.DEVNULL, 25))
        self.assertEqual(aws.calls[1], ("session", {
            "aws_access_key_id": EXPORT["AccessKeyId"], "aws_secret_access_key": EXPORT["SecretAccessKey"],
            "aws_session_token": EXPORT["SessionToken"], "region_name": REGION,
        }))
        options = aws.calls[2][1]
        self.assertEqual(options, {
            "connect_timeout": 5, "read_timeout": 10,
            "retries": {"total_max_attempts": 1, "mode": "standard"},
            "ignore_configured_endpoint_urls": True, "proxies": {}, "use_fips_endpoint": False, "use_dualstack_endpoint": False,
        })
        self.assertEqual(aws.calls[4], ("client", "sts", {
            "region_name": REGION, "endpoint_url": "https://sts.ap-northeast-1.amazonaws.com",
            "use_ssl": True, "verify": True, "config": options,
        }))

    def test_export_failure_never_retries_or_falls_back(self):
        for error in (None, OSError("private"), subprocess.TimeoutExpired("private", 25, b"private")):
            with self.subTest(error=type(error).__name__):
                aws = Boundary()
                aws.returncode, aws.export_error = 1, error
                self.refused(aws, "credential_export_unavailable")
                self.assertEqual([call[0] for call in aws.calls], ["export"])

    def test_rejects_non_temporary_and_wrong_expiry_export_without_sts(self):
        for key, value, code in (
            ("SessionToken", None, "temporary_credentials_required"),
            ("SecretAccessKey", "a\nb", "temporary_credentials_required"),
            ("Expiration", None, "credential_expiry_invalid"),
            ("Expiration", "2026-12-10T05:00:00", "credential_expiry_invalid"),
            ("Expiration", "2026-99-10T05:00:00Z", "invalid_credential_export"),
            ("Version", True, "invalid_credential_export"),
            ("Version", 2, "invalid_credential_export"),
        ):
            with self.subTest(key=key, code=code):
                aws = Boundary()
                aws.export[key] = value
                self.refused(aws, code)
                self.assertEqual([call[0] for call in aws.calls], ["export"])

    def test_rejects_invalid_duplicate_or_oversized_exports(self):
        for raw in (b"broken", b'{"Version":1,"Version":1}', b" " * (P.MAX_EXPORT_BYTES + 1)):
            with self.subTest(length=len(raw)):
                aws = Boundary()
                aws.raw = raw
                self.refused(aws, "invalid_credential_export")
                self.assertEqual([call[0] for call in aws.calls], ["export"])

    def test_uses_timezone_offset_and_accepts_optional_account_field(self):
        aws = Boundary()
        del aws.export["AccountId"]
        aws.export["Expiration"] = "2026-12-10T14:00:00+09:00"
        self.assertEqual(self.invoke(aws)[1]["remaining_seconds"], 7200)

    def test_checks_exact_account_and_role_session(self):
        for identity, code in (
            ({"Account": "098765432109", "Arn": ARN}, "caller_account_mismatch"),
            ({"Account": ACCOUNT, "Arn": ARN + "-different"}, "caller_arn_mismatch"),
        ):
            with self.subTest(code=code):
                aws = Boundary()
                aws.identity = identity
                self.refused(aws, code)

    def test_checks_strict_remaining_window_before_and_after_sts(self):
        for offset in (REQUIRED, REQUIRED - 1, -1):
            with self.subTest(offset=offset):
                aws = Boundary()
                aws.export["Expiration"] = (NOW + timedelta(seconds=offset)).isoformat()
                self.refused(aws, "credential_expiry_too_short")
                self.assertEqual([call[0] for call in aws.calls], ["export"])
        aws = Boundary()
        clocks = iter([NOW, NOW + timedelta(seconds=1500)])
        self.refused(aws, "credential_expiry_too_short", now=lambda: next(clocks))
        self.assertEqual(aws.calls[-1][0], "get_caller_identity")

    def test_sts_failure_drops_verbose_exceptions_and_no_noncommercial_call(self):
        aws = Boundary()
        aws.sts_error = RuntimeError(EXPORT["SecretAccessKey"])
        self.refused(aws, "sts_unavailable")
        aws = Boundary()
        aws.partition = "aws-cn"
        args = [entry if entry != REGION else "cn-north-1" for entry in ARGS]
        self.refused(aws, "invalid_region", args)
        self.assertNotIn("client", [call[0] for call in aws.calls])

    def test_unrecognized_refusal_does_not_emit_its_message(self):
        aws = Boundary()
        aws.sts_error = P.Refusal(EXPORT["SessionToken"])
        self.refused(aws, "credential_probe_failed")

    def test_invalid_args_refuse_before_any_command_with_no_echo(self):
        for args in (
            ARGS + ["--unknown", EXPORT["SecretAccessKey"]],
            ARGS[:-1] + ["0"],
            ARGS[:-1] + [str(P.MAX_REQUIRED_SECONDS + 1)],
            [entry if entry != ARN else ARN.replace(ACCOUNT, "098765432109") for entry in ARGS],
            [entry if entry != PROFILE else "profile name" for entry in ARGS],
            [entry if entry != REGION else "https://endpoint.invalid/" for entry in ARGS],
        ):
            aws = Boundary()
            self.refused(aws, "invalid_arguments", args)
            self.assertEqual(aws.calls, [])


if __name__ == "__main__":
    unittest.main()
