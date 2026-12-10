#!/usr/bin/env python3
"""Issue the post-deployment acceptance session without the owner's browser.

A release operator uses the production AWS SSO profile (pals-prod-member) by default.
A reviewed workload may select a named AWS profile and pin its exact STS assumed-role ARN.
The operator or workload mints a session for ONE dedicated, non-admin acceptance user in the
exact format the release gate and the acceptance browser already consume
(`pals.acceptance-session.v1`). Nothing in the web app, the API, the Cognito app
client or the release tooling changes.

How: the pool's public app client already allows USER_PASSWORD_AUTH. The operator
sets a fresh random permanent password for the acceptance user (AdminSetUserPassword),
logs in once, then immediately sets a different random password and discards both.
No password is ever stored, printed or passed through argv/env. After acceptance the
`revoke` command signs the user out globally, rotates the password and disables the user.

Commands (all print one JSON line with fixed codes only; no token, password or claim value):
  check      read-only: account, app-client policy, user state
  issue      mutate: enable user, set random password, login, rotate password, write the file
  revoke     mutate: global sign-out, rotate password, disable user
  provision  one-time creation of the acceptance user. Dry run unless --apply.

Production use of `provision`, `issue` and `revoke` requires the owner's separate approval
(see docs/release-acceptance-session-issuer.md). The tests use fake SDK clients only and
are not evidence about live Cognito.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import json
import logging
import os
import re
import secrets
import stat
import string
import sys
import time

REGION = "ap-northeast-1"
PROFILE = "pals-prod-member"
ASSUMED_ROLE_ARN = re.compile(
    r"arn:aws:sts::(?P<account>[0-9]{12}):assumed-role/[A-Za-z0-9_+=,.@-]{1,64}/[A-Za-z0-9_+=,.@-]{2,64}"
)
SCHEMA = "pals.acceptance-session.v1"
ORIGIN = "https://palschat.site"
SYMBOLS = "!#$%&*+-=?@^_~"
MIN_REMAINING_S = 300           # sanity only: production issues 15-minute id and 30-minute access tokens; the gate and capture rely on the refresh token (1 day)
CODES = frozenset({
    "invalid_arguments", "aws_unavailable", "caller_account_mismatch", "caller_arn_mismatch", "client_response_invalid",
    "client_identity_mismatch", "client_secret_present", "refresh_rotation_not_disabled",
    "refresh_auth_flow_unavailable", "password_auth_flow_unavailable", "user_missing",
    "user_exists", "user_not_confirmed", "user_is_grouped", "user_has_mfa", "user_email_mismatch",
    "login_failed", "login_challenge", "tokens_invalid", "token_claims_mismatch", "token_too_short_lived",
    "password_rotation_failed", "output_directory_unsafe", "output_exists", "output_write_failed",
    "revoke_incomplete", "provision_failed",
})


class Refusal(Exception):
    """Only fixed, non-sensitive codes may leave this module."""


class _Discard:
    def write(self, value):
        return len(value)

    def flush(self):
        pass


@contextlib.contextmanager
def _quiet_sdk():
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        with contextlib.redirect_stdout(_Discard()), contextlib.redirect_stderr(_Discard()):
            yield
    finally:
        logging.disable(previous)


def need(condition, code):
    if not condition:
        raise Refusal(code)


def validate(args):
    need(re.fullmatch(r"[0-9]{12}", args.account_id or "") is not None
         and re.fullmatch(re.escape(REGION) + r"_[A-Za-z0-9]{1,64}", args.user_pool_id or "") is not None
         and re.fullmatch(r"[A-Za-z0-9]{1,128}", args.client_id or "") is not None
         and re.fullmatch(r"[A-Za-z0-9._+-]{1,64}@[A-Za-z0-9.-]{1,200}", args.username or "") is not None,
         "invalid_arguments")
    need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", args.aws_profile) is not None, "invalid_arguments")
    if args.expected_caller_arn is None:
        need(args.aws_profile == PROFILE, "invalid_arguments")
    else:
        caller = ASSUMED_ROLE_ARN.fullmatch(args.expected_caller_arn)
        need(caller is not None and caller["account"] == args.account_id, "invalid_arguments")


def new_password(rng=secrets):
    """48 characters with lower, upper, digit and symbol guaranteed. The production pool requires all four (min length 14);
    its Terraform text says otherwise, so the pool's real policy is the contract."""
    alphabet = string.ascii_letters + string.digits + SYMBOLS
    while True:
        value = "".join(rng.choice(alphabet) for _ in range(48))
        if (any(c.islower() for c in value) and any(c.isupper() for c in value)
                and any(c.isdigit() for c in value) and any(c in SYMBOLS for c in value)):
            return value


def claims(token):
    need(isinstance(token, str) and re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token) is not None
         and len(token) <= 16384, "tokens_invalid")
    try:
        payload = token.split(".")[1]
        value = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except (ValueError, UnicodeError):
        raise Refusal("tokens_invalid") from None
    need(isinstance(value, dict), "tokens_invalid")
    return value


class Aws:
    """The small SDK surface used here. `session_factory`/`config_factory`/`unsigned` are test seams."""

    def __init__(self, session_factory=None, config_factory=None, unsigned=None, *, profile_name=PROFILE):
        if session_factory is None:
            import boto3
            session_factory = boto3.Session
        if config_factory is None:
            from botocore.config import Config
            config_factory = Config
        if unsigned is None:
            from botocore import UNSIGNED
            unsigned = UNSIGNED
        base = dict(connect_timeout=5, read_timeout=15, retries={"total_max_attempts": 1, "mode": "standard"},
                    ignore_configured_endpoint_urls=True)
        session = session_factory(profile_name=profile_name, region_name=REGION)
        self.sts = session.client("sts", config=config_factory(**base))
        self.idp = session.client("cognito-idp", config=config_factory(**base))
        # InitiateAuth on a public client is unauthenticated; the signing role is only for admin calls.
        self.public = session.client("cognito-idp", config=config_factory(signature_version=unsigned, **base))


def verify_caller_identity(aws, args):
    identity = aws.sts.get_caller_identity()
    need(isinstance(identity, dict) and identity.get("Account") == args.account_id, "caller_account_mismatch")
    if args.expected_caller_arn is not None:
        need(identity.get("Arn") == args.expected_caller_arn, "caller_arn_mismatch")


def verify_client(aws, args):
    response = aws.idp.describe_user_pool_client(UserPoolId=args.user_pool_id, ClientId=args.client_id)
    client = response.get("UserPoolClient") if isinstance(response, dict) else None
    need(isinstance(client, dict), "client_response_invalid")
    need(client.get("UserPoolId") == args.user_pool_id and client.get("ClientId") == args.client_id, "client_identity_mismatch")
    need("ClientSecret" not in client, "client_secret_present")
    rotation = client.get("RefreshTokenRotation")
    need(rotation is None or (isinstance(rotation, dict) and rotation.get("Feature", "DISABLED") == "DISABLED"),
         "refresh_rotation_not_disabled")
    flows = client.get("ExplicitAuthFlows")
    need(isinstance(flows, list) and "ALLOW_REFRESH_TOKEN_AUTH" in flows, "refresh_auth_flow_unavailable")
    need("ALLOW_USER_PASSWORD_AUTH" in flows, "password_auth_flow_unavailable")


def user_state(aws, args):
    """-> (sub, enabled). Refuses an unconfirmed, grouped (admin-like), MFA-enrolled or other-address user."""
    try:
        user = aws.idp.admin_get_user(UserPoolId=args.user_pool_id, Username=args.username)
    except Exception as error:  # noqa: BLE001
        if type(error).__name__ == "UserNotFoundException":
            raise Refusal("user_missing") from None
        raise
    need(user.get("UserStatus") == "CONFIRMED", "user_not_confirmed")
    need(not user.get("UserMFASettingList") and not user.get("MFAOptions"), "user_has_mfa")
    attributes = {a.get("Name"): a.get("Value") for a in user.get("UserAttributes", [])}
    need(attributes.get("email", "").lower() == args.username.lower() and attributes.get("sub"), "user_email_mismatch")
    groups = aws.idp.admin_list_groups_for_user(UserPoolId=args.user_pool_id, Username=args.username)
    need(not groups.get("Groups"), "user_is_grouped")
    return attributes["sub"], bool(user.get("Enabled", True))


def set_password(aws, args, password):
    aws.idp.admin_set_user_password(UserPoolId=args.user_pool_id, Username=args.username, Password=password, Permanent=True)


def check(args, aws):
    verify_caller_identity(aws, args)
    verify_client(aws, args)
    _, enabled = user_state(aws, args)
    return {"status": "ready", "user_enabled": enabled}


def login(aws, args, password):
    try:
        response = aws.public.initiate_auth(ClientId=args.client_id, AuthFlow="USER_PASSWORD_AUTH",
                                            AuthParameters={"USERNAME": args.username, "PASSWORD": password})
    except Exception:  # noqa: BLE001 -- the SDK message can carry request context
        raise Refusal("login_failed") from None
    need(isinstance(response, dict) and not response.get("ChallengeName"), "login_challenge")
    result = response.get("AuthenticationResult")
    need(isinstance(result, dict), "tokens_invalid")
    return result


def session_document(result, args, sub, now):
    access, ident, refresh = result.get("AccessToken"), result.get("IdToken"), result.get("RefreshToken")
    need(isinstance(refresh, str) and re.fullmatch(r"[A-Za-z0-9._~+/=-]{16,16384}", refresh) is not None, "tokens_invalid")
    a, i = claims(access), claims(ident)
    issuer = f"https://cognito-idp.{REGION}.amazonaws.com/{args.user_pool_id}"
    need(a.get("token_use") == "access" and i.get("token_use") == "id" and a.get("client_id") == args.client_id
         and i.get("aud") == args.client_id and a.get("sub") == i.get("sub") == sub
         and a.get("iss") == i.get("iss") == issuer and not a.get("cognito:groups") and not i.get("cognito:groups"),
         "token_claims_mismatch")
    need(isinstance(a.get("exp"), int) and isinstance(i.get("exp"), int)
         and min(a["exp"], i["exp"]) - now >= MIN_REMAINING_S, "token_too_short_lived")
    prefix = f"CognitoIdentityServiceProvider.{args.client_id}"
    user = f"{prefix}.{args.username}"
    storage = {f"{prefix}.LastAuthUser": args.username, f"{user}.idToken": ident, f"{user}.accessToken": access,
               f"{user}.refreshToken": refresh, f"{user}.clockDrift": "0"}
    return {"schema_version": SCHEMA, "origin": ORIGIN, "session_storage": storage}, min(a["exp"], i["exp"]) - now


def write_private(path, data):
    need(os.path.isabs(path), "output_directory_unsafe")
    directory = os.path.dirname(path)
    info = os.lstat(directory) if os.path.lexists(directory) else None
    need(info is not None and stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid() and not info.st_mode & 0o077,
         "output_directory_unsafe")
    need(not os.path.lexists(path), "output_exists")
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError:
        raise Refusal("output_write_failed") from None


def issue(args, aws, *, clock=time.time, rng=secrets):
    need(bool(args.out), "invalid_arguments")
    verify_caller_identity(aws, args)
    verify_client(aws, args)
    sub, enabled = user_state(aws, args)
    if not enabled:
        aws.idp.admin_enable_user(UserPoolId=args.user_pool_id, Username=args.username)
    document, remaining = None, 0
    password = new_password(rng)
    set_password(aws, args, password)
    try:
        result = login(aws, args, password)
    finally:
        # The login password is valid only for the instant of the login above.
        try:
            set_password(aws, args, new_password(rng))
        except Exception:  # noqa: BLE001
            raise Refusal("password_rotation_failed") from None
        password = None
    document, remaining = session_document(result, args, sub, int(clock()))
    raw = json.dumps(document, separators=(",", ":")).encode()
    write_private(args.out, raw)
    return {"status": "issued", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "refresh_tokens": 1, "access_tokens": 1, "id_tokens": 1, "valid_for_s": remaining}


def revoke(args, aws, *, rng=secrets):
    verify_caller_identity(aws, args)
    failures = 0
    for step in (lambda: aws.idp.admin_user_global_sign_out(UserPoolId=args.user_pool_id, Username=args.username),
                 lambda: set_password(aws, args, new_password(rng)),
                 lambda: aws.idp.admin_disable_user(UserPoolId=args.user_pool_id, Username=args.username)):
        try:
            step()
        except Exception:  # noqa: BLE001 -- keep going: every step narrows the exposure
            failures += 1
    need(failures == 0, "revoke_incomplete")
    return {"status": "revoked"}


def provision(args, aws, *, rng=secrets):
    verify_caller_identity(aws, args)
    verify_client(aws, args)
    exists = False
    try:
        existing = aws.idp.admin_get_user(UserPoolId=args.user_pool_id, Username=args.username)
        # A user that was created but never finished (the password step was refused) has never logged in: finish it.
        need(existing.get("UserStatus") == "FORCE_CHANGE_PASSWORD", "user_exists")
        exists = True
    except Refusal:
        raise
    except Exception as error:  # noqa: BLE001
        need(type(error).__name__ == "UserNotFoundException", "aws_unavailable")
    plan = ([] if exists else ["admin_create_user(MessageAction=SUPPRESS,email_verified=true)"]) + [
        "admin_set_user_password(random,permanent)", "admin_disable_user"]
    if not args.apply:
        return {"status": "dry_run", "would_run": plan}
    try:
        if not exists:
            aws.idp.admin_create_user(UserPoolId=args.user_pool_id, Username=args.username, MessageAction="SUPPRESS",
                                      UserAttributes=[{"Name": "email", "Value": args.username},
                                                      {"Name": "email_verified", "Value": "true"}])
        set_password(aws, args, new_password(rng))
        aws.idp.admin_disable_user(UserPoolId=args.user_pool_id, Username=args.username)
    except Exception:  # noqa: BLE001
        raise Refusal("provision_failed") from None
    return {"status": "provisioned", "enabled": False}


def parser():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("command", choices=["check", "issue", "revoke", "provision"])
    for name in ("account-id", "user-pool-id", "client-id", "username"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--aws-profile", default=PROFILE, help="named AWS profile (default: pals-prod-member)")
    p.add_argument("--expected-caller-arn", help="exact STS assumed-role ARN, required for a non-default profile")
    p.add_argument("--out", help="absolute path of the session file to create (issue); its directory must be 0700")
    p.add_argument("--apply", action="store_true", help="provision only: actually create the user")
    return p


def main(argv=None, stdout=None, *, aws_factory=None, clock=time.time, rng=secrets):
    out = stdout if stdout is not None else sys.stdout
    try:
        try:
            with contextlib.redirect_stderr(_Discard()):
                args = parser().parse_args(argv)
        except SystemExit:
            raise Refusal("invalid_arguments") from None
        validate(args)
        with _quiet_sdk():
            try:
                aws = aws_factory() if aws_factory is not None else Aws(profile_name=args.aws_profile)
                if args.command == "check":
                    result = check(args, aws)
                elif args.command == "issue":
                    result = issue(args, aws, clock=clock, rng=rng)
                elif args.command == "revoke":
                    result = revoke(args, aws, rng=rng)
                else:
                    result = provision(args, aws, rng=rng)
            except Refusal:
                raise
            except Exception:  # noqa: BLE001
                raise Refusal("aws_unavailable") from None
        status = 0
    except Refusal as error:
        code = str(error)
        result, status = {"status": "refused", "code": code if code in CODES else "aws_unavailable"}, 2
    out.write(json.dumps(result, separators=(",", ":")) + "\n")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
