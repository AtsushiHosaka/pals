#!/usr/bin/env python3
"""Observe the identity and remaining lifetime of a reviewed AWS CLI profile.

The profile and its credential providers must be trusted. Export may refresh
credentials through the profile's provider. This probe checks identity and the
exporter's expiry, and confers no release approval or AWS resource permissions.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
import json
import logging
import os
import re
import subprocess
import sys

MAX_REQUIRED_SECONDS = 12 * 60 * 60
MAX_EXPORT_BYTES = 64 * 1024
SECRET_KEYS = ("AccessKeyId", "SecretAccessKey", "SessionToken")
REFUSAL_CODES = frozenset({
    "invalid_arguments", "invalid_region", "credential_export_unavailable", "invalid_credential_export",
    "temporary_credentials_required", "credential_expiry_invalid", "credential_expiry_too_short",
    "sts_unavailable", "caller_account_mismatch", "caller_arn_mismatch",
})
EXPORT_ENV_KEYS = (
    "HOME", "PATH", "SYSTEMROOT", "TMPDIR", "LANG", "LC_ALL",
    "AWS_CONFIG_FILE", "AWS_SHARED_CREDENTIALS_FILE",
)


class Refusal(Exception):
    """A fixed, public refusal code."""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refusal("invalid_arguments")


class Discard:
    def write(self, value):
        return len(value)

    def flush(self):
        pass


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise Refusal("invalid_credential_export")
        value[key] = item
    return value


def export_profile(profile, region, *, run):
    env = {key: os.environ[key] for key in EXPORT_ENV_KEYS if key in os.environ}
    env.update(AWS_IGNORE_CONFIGURED_ENDPOINT_URLS="true", AWS_STS_REGIONAL_ENDPOINTS="regional")
    try:
        result = run(
            ["aws", "configure", "export-credentials", "--format", "process", "--profile", profile,
             "--region", region, "--no-cli-pager", "--no-cli-auto-prompt"],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=25, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        raise Refusal("credential_export_unavailable") from None
    if result.returncode != 0:
        raise Refusal("credential_export_unavailable")
    raw = result.stdout
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_EXPORT_BYTES:
        raise Refusal("invalid_credential_export")
    try:
        value = json.loads(raw, object_pairs_hook=unique_object)
        if type(value) is not dict or type(value.get("Version")) is not int or value["Version"] != 1:
            raise Refusal("invalid_credential_export")
        if any(not isinstance(value.get(key), str) or not re.fullmatch(r"[!-~]+", value[key])
               for key in SECRET_KEYS):
            raise Refusal("temporary_credentials_required")
        expiry = value.get("Expiration")
        if not isinstance(expiry, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})",
            expiry,
        ):
            raise Refusal("credential_expiry_invalid")
        return value, datetime.fromisoformat(expiry.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise Refusal("invalid_credential_export") from None


def caller_identity(credentials, region, *, session_factory, config_factory):
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        with redirect_stdout(Discard()), redirect_stderr(Discard()):
            if session_factory is None:
                import boto3
                session_factory = boto3.Session
            if config_factory is None:
                from botocore.config import Config
                config_factory = Config
            session = session_factory(
                aws_access_key_id=credentials["AccessKeyId"],
                aws_secret_access_key=credentials["SecretAccessKey"],
                aws_session_token=credentials["SessionToken"],
                region_name=region,
            )
            config = config_factory(
                connect_timeout=5, read_timeout=10,
                retries={"total_max_attempts": 1, "mode": "standard"},
                ignore_configured_endpoint_urls=True,
                proxies={}, use_fips_endpoint=False, use_dualstack_endpoint=False,
            )
            if session.get_partition_for_region(region) != "aws":
                raise Refusal("invalid_region")
            # Older botocore defaults to global STS even with some explicitly selected regions.
            client = session.client(
                "sts", region_name=region, endpoint_url=f"https://sts.{region}.amazonaws.com",
                use_ssl=True, verify=True, config=config,
            )
            return client.get_caller_identity()
    except Refusal:
        raise
    except Exception:
        raise Refusal("sts_unavailable") from None
    finally:
        logging.disable(previous)


def required_window(expires, now, required_seconds):
    remaining = expires - now
    if remaining <= timedelta(seconds=required_seconds):
        raise Refusal("credential_expiry_too_short")
    return int(remaining.total_seconds())


def main(argv=None, stdout=None, *, run=subprocess.run, now=lambda: datetime.now(timezone.utc),
         session_factory=None, config_factory=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--profile", required=True, help="Reviewed AWS CLI profile.")
    parser.add_argument("--region", required=True, help="AWS commercial region.")
    parser.add_argument("--account-id", required=True)
    parser.add_argument("--expected-caller-arn", required=True, help="Exact STS assumed-role ARN with session name.")
    parser.add_argument("--required-seconds", type=int, required=True, help="Minimum remaining lifetime, including safety margin.")
    output = sys.stdout if stdout is None else stdout
    try:
        args = parser.parse_args(argv)
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", args.profile)
                or not re.fullmatch(r"[a-z]{2}(?:-[a-z0-9]+)+-[1-9][0-9]?", args.region)
                or len(args.region) > 32
                or not re.fullmatch(r"[0-9]{12}", args.account_id)
                or not re.fullmatch(
                    rf"arn:aws:sts::{args.account_id}:assumed-role/[A-Za-z0-9_+=,.@-]{{1,64}}/[A-Za-z0-9_+=,.@-]{{2,64}}",
                    args.expected_caller_arn,
                )
                or not 1 <= args.required_seconds <= MAX_REQUIRED_SECONDS):
            raise Refusal("invalid_arguments")
        credentials, expiry = export_profile(args.profile, args.region, run=run)
        required_window(expiry, now(), args.required_seconds)
        identity = caller_identity(credentials, args.region, session_factory=session_factory, config_factory=config_factory)
        if type(identity) is not dict or identity.get("Account") != args.account_id:
            raise Refusal("caller_account_mismatch")
        if identity.get("Arn") != args.expected_caller_arn:
            raise Refusal("caller_arn_mismatch")
        remaining = required_window(expiry, now(), args.required_seconds)
        result = {
            "status": "passed",
            "expires_at_utc": expiry.isoformat(),
            "required_seconds": args.required_seconds,
            "remaining_seconds": remaining,
        }
        status = 0
    except Refusal as error:
        code = str(error)
        result, status = {"status": "refused", "code": code if code in REFUSAL_CODES else "credential_probe_failed"}, 2
    except (Exception, KeyboardInterrupt):
        result, status = {"status": "refused", "code": "credential_probe_failed"}, 2
    output.write(json.dumps(result, separators=(",", ":")) + "\n")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
