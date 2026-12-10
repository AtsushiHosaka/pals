#!/usr/bin/env python3
"""Issue the post-deployment acceptance session without the owner's browser.

A release operator uses the production AWS SSO profile (pals-prod-member) by default.
A reviewed workload may select a named AWS profile and pin its exact STS assumed-role ARN.
The workload can also invoke a published issuer Lambda version with a fixed Cognito subject.
The operator or workload mints a `pals.acceptance-session.v1` session for one
dedicated, non-admin user. The production acceptance runner consumes this private file.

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

Production writes use the approved provisioning or release procedure. The tests use
simulated SDK responses.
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
BROKER_ARN = re.compile(r"arn:aws:lambda:ap-northeast-1:(?P<account>[0-9]{12}):function:[A-Za-z0-9_-]{1,64}:(?P<version>[1-9][0-9]{0,18})")
COGNITO_SUB = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
BROKER_ACTIONS = frozenset({"check", "issue", "revoke"})
LEASE_TABLE = "pals-release-acceptance-issuer-lock"
LEASE_ID = "cognito-acceptance"
LEASE_MARGIN_S = 30
BROKER_BINDING = ("account_id", "user_pool_id", "client_id", "username", "broker_expected_sub")
TOKEN_KEYS = ("AccessToken", "IdToken", "RefreshToken")
SCHEMA = "pals.acceptance-session.v1"
ORIGIN = "https://palschat.site"
SYMBOLS = "!#$%&*+-=?@^_~"
MIN_REMAINING_S = 300           # The issued ID and access tokens must have at least five minutes remaining.
CODES = frozenset({
    "invalid_arguments", "aws_unavailable", "caller_account_mismatch", "caller_arn_mismatch", "client_response_invalid",
    "client_identity_mismatch", "client_secret_present", "refresh_rotation_not_disabled",
    "refresh_auth_flow_unavailable", "password_auth_flow_unavailable", "user_missing",
    "user_exists", "user_not_confirmed", "user_is_grouped", "user_has_mfa", "user_email_mismatch",
    "login_failed", "login_challenge", "tokens_invalid", "token_claims_mismatch", "token_too_short_lived",
    "password_rotation_failed", "output_directory_unsafe", "output_exists", "output_write_failed",
    "revoke_incomplete", "provision_failed", "provision_cleanup_unverified",
    "broker_binding_mismatch", "broker_response_invalid", "user_already_enabled", "user_subject_mismatch",
    "issuer_serialization_invalid", "issuer_busy", "issuer_lease_unavailable",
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


def refusal(error=None):
    code = str(error) if isinstance(error, Refusal) else None
    return {"status": "refused", "code": code if code in CODES else "aws_unavailable"}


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
    broker_arn = args.broker_function_arn
    need((broker_arn is None) == (args.broker_expected_sub is None), "invalid_arguments")
    if broker_arn is not None:
        function = BROKER_ARN.fullmatch(broker_arn)
        need(function is not None and function["account"] == args.account_id
             and COGNITO_SUB.fullmatch(args.broker_expected_sub) is not None
             and args.command in BROKER_ACTIONS and not args.apply, "invalid_arguments")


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


def sdk_options(read_timeout=15):
    return dict(connect_timeout=5, read_timeout=read_timeout, retries={"total_max_attempts": 1, "mode": "standard"},
                ignore_configured_endpoint_urls=True)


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
        base = sdk_options()
        session = session_factory(profile_name=profile_name, region_name=REGION)
        self.sts = session.client("sts", config=config_factory(**base))
        self.idp = session.client("cognito-idp", config=config_factory(**base))
        self.lease_store = session.client("dynamodb", config=config_factory(**sdk_options(read_timeout=3)))
        # InitiateAuth on a public client is unauthenticated; the signing role is only for admin calls.
        self.public = session.client("cognito-idp", config=config_factory(signature_version=unsigned, **base))


class Broker:
    """The release workload uses STS and Lambda, with no Cognito admin client."""

    def __init__(self, profile_name):
        import boto3
        from botocore.config import Config

        session = boto3.Session(profile_name=profile_name, region_name=REGION)
        self.sts = session.client("sts", config=Config(**sdk_options()))
        self.function = session.client("lambda", config=Config(**sdk_options(read_timeout=105)))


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
        user = aws.idp.admin_get_user(UserPoolId=args.user_pool_id, Username=admin_subject(args))
    except Exception as error:  # noqa: BLE001
        if type(error).__name__ == "UserNotFoundException":
            raise Refusal("user_missing") from None
        raise
    need(user.get("UserStatus") == "CONFIRMED", "user_not_confirmed")
    need(not any(user.get(field) for field in ("UserMFASettingList", "MFAOptions", "PreferredMfaSetting")), "user_has_mfa")
    attributes = {a.get("Name"): a.get("Value") for a in user.get("UserAttributes", [])}
    need(attributes.get("email", "").lower() == args.username.lower() and attributes.get("sub"), "user_email_mismatch")
    if args.broker_expected_sub is not None:
        need(attributes["sub"] == args.broker_expected_sub, "user_subject_mismatch")
        need(type(user.get("Enabled")) is bool, "aws_unavailable")
    groups = aws.idp.admin_list_groups_for_user(UserPoolId=args.user_pool_id, Username=admin_subject(args))
    need(groups.get("Groups") == [] and not groups.get("NextToken"), "user_is_grouped")
    return attributes["sub"], bool(user.get("Enabled", True))


def admin_subject(args):
    # Cognito's sub selects the original user even if an email alias is transferred.
    return args.broker_expected_sub or args.username


def set_password(aws, args, password):
    aws.idp.admin_set_user_password(UserPoolId=args.user_pool_id, Username=admin_subject(args), Password=password, Permanent=True)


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


def verify_output(path):
    need(os.path.isabs(path), "output_directory_unsafe")
    directory = os.path.dirname(path)
    info = os.lstat(directory) if os.path.lexists(directory) else None
    need(info is not None and stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid() and not info.st_mode & 0o077,
         "output_directory_unsafe")
    need(not os.path.lexists(path), "output_exists")


def write_private(path, data):
    verify_output(path)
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
    result = rotate_login(args, aws, enabled, rng)
    return save_session(args, result, sub, clock)


def rotate_login(args, aws, enabled, rng):
    if not enabled:
        aws.idp.admin_enable_user(UserPoolId=args.user_pool_id, Username=admin_subject(args))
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
    return result


def save_session(args, result, sub, clock):
    document, remaining = session_document(result, args, sub, int(clock()))
    raw = json.dumps(document, separators=(",", ":")).encode()
    write_private(args.out, raw)
    return {"status": "issued", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "refresh_tokens": 1, "access_tokens": 1, "id_tokens": 1, "valid_for_s": remaining}


def revoke(args, aws, *, rng=secrets):
    verify_caller_identity(aws, args)
    return revoke_subject(args, aws, rng)


def revoke_subject(args, aws, rng):
    failures = 0
    for step in (lambda: aws.idp.admin_user_global_sign_out(UserPoolId=args.user_pool_id, Username=admin_subject(args)),
                 lambda: set_password(aws, args, new_password(rng)),
                 lambda: aws.idp.admin_disable_user(UserPoolId=args.user_pool_id, Username=admin_subject(args))):
        try:
            step()
        except Exception:  # noqa: BLE001 -- keep going: every step narrows the exposure
            failures += 1
    need(failures == 0, "revoke_incomplete")
    return {"status": "revoked"}


def binding_sha256(args):
    fields = {name: getattr(args, name) for name in BROKER_BINDING}
    return hashlib.sha256(json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@contextlib.contextmanager
def serialize_issuer(aws, context, source, clock, *, writes):
    mode = source.get("PALS_ISSUER_SERIALIZATION_MODE")
    table = source.get("PALS_ISSUER_LEASE_TABLE")
    need((mode == "reserved" and not table) or (mode == "lease" and table == LEASE_TABLE),
         "issuer_serialization_invalid")
    if mode == "reserved" or not writes:
        yield
        return
    request_id = getattr(context, "aws_request_id", "")
    need(isinstance(request_id, str) and COGNITO_SUB.fullmatch(request_id), "issuer_serialization_invalid")
    remaining_ms = context.get_remaining_time_in_millis()
    need(type(remaining_ms) is int and 0 < remaining_ms <= 90_000, "issuer_serialization_invalid")
    now = int(clock())
    expires_at = now + (remaining_ms + 999) // 1000 + LEASE_MARGIN_S
    key = {"lock_id": {"S": LEASE_ID}}
    owner = {"S": request_id}
    try:
        aws.lease_store.put_item(
            TableName=table, Item={**key, "owner": owner, "expires_at": {"N": str(expires_at)}},
            ConditionExpression="attribute_not_exists(lock_id) OR expires_at <= :now",
            ExpressionAttributeValues={":now": {"N": str(now)}},
        )
    except Exception as error:
        code = getattr(error, "response", {}).get("Error", {}).get("Code")
        raise Refusal("issuer_busy" if code == "ConditionalCheckFailedException" else "issuer_lease_unavailable") from None
    try:
        yield
    finally:
        try:
            aws.lease_store.delete_item(
                TableName=table, Key=key, ConditionExpression="#owner = :owner",
                ExpressionAttributeNames={"#owner": "owner"}, ExpressionAttributeValues={":owner": owner},
            )
        except Exception:
            # The bounded lease still prevents overlap if the release reply is lost.
            pass


def invoke_broker(args, broker, clock):
    if args.command == "issue":
        need(bool(args.out), "invalid_arguments")
        verify_output(args.out)
    verify_caller_identity(broker, args)
    request = {"version": 1, "action": args.command, "binding_sha256": binding_sha256(args)}
    response = broker.function.invoke(FunctionName=args.broker_function_arn, InvocationType="RequestResponse",
                                      Payload=json.dumps(request, separators=(",", ":")).encode())
    with contextlib.closing(response["Payload"]) as stream:
        need(response.get("StatusCode") == 200 and "FunctionError" not in response
             and response.get("ExecutedVersion") == args.broker_function_arn.rsplit(":", 1)[1], "broker_response_invalid")
        payload = stream.read(65537)
    need(len(payload) <= 65536, "broker_response_invalid")
    try:
        reply = json.loads(payload)
    except (UnicodeError, ValueError):
        raise Refusal("broker_response_invalid") from None
    need(isinstance(reply, dict), "broker_response_invalid")
    if reply.get("status") == "refused":
        code = reply.get("code")
        need(set(reply) == {"status", "code"} and isinstance(code, str) and code in CODES, "broker_response_invalid")
        raise Refusal(code)
    if args.command == "check":
        need(set(reply) == {"status", "user_enabled"} and reply["status"] == "ready"
             and type(reply["user_enabled"]) is bool, "broker_response_invalid")
        return reply
    if args.command == "revoke":
        need(reply == {"status": "revoked"}, "broker_response_invalid")
        return reply
    tokens = reply.get("tokens")
    need(set(reply) == {"status", "tokens"} and reply["status"] == "issued" and isinstance(tokens, dict)
         and set(tokens) == set(TOKEN_KEYS), "broker_response_invalid")
    return save_session(args, tokens, args.broker_expected_sub, clock)


def broker_handler(event, context, *, environ=None, aws_factory=None, clock=time.time, rng=secrets):
    """Lambda handler. Package this file as issuer.py and use issuer.broker_handler."""
    source = os.environ if environ is None else environ
    try:
        with _quiet_sdk():
            need(isinstance(event, dict) and set(event) == {"version", "action", "binding_sha256"}
                 and type(event["version"]) is int and event["version"] == 1
                 and isinstance(event["action"], str) and event["action"] in BROKER_ACTIONS
                 and isinstance(event["binding_sha256"], str)
                 and re.fullmatch(r"[0-9a-f]{64}", event["binding_sha256"]) is not None, "invalid_arguments")
            target = {name: source.get("PALS_ISSUER_" + name.upper()) for name in BROKER_BINDING}
            args = argparse.Namespace(**target, command=event["action"], aws_profile=PROFILE, expected_caller_arn=None,
                                      broker_function_arn=context.invoked_function_arn, apply=False)
            validate(args)
            need(args.broker_function_arn.rsplit(":", 1)[1] == context.function_version
                 and secrets.compare_digest(binding_sha256(args), event["binding_sha256"]), "broker_binding_mismatch")
            aws = aws_factory() if aws_factory is not None else Aws(profile_name=None)
            verify_caller_identity(aws, args)
            verify_client(aws, args)
            with serialize_issuer(aws, context, source, clock, writes=args.command != "check"):
                sub, enabled = user_state(aws, args)
                if args.command == "check":
                    return {"status": "ready", "user_enabled": enabled}
                if args.command == "revoke":
                    return revoke_subject(args, aws, rng)
                need(not enabled, "user_already_enabled")
                try:
                    tokens = rotate_login(args, aws, enabled, rng)
                    session_document(tokens, args, sub, int(clock()))
                except Exception:  # A failed issue must leave the dedicated subject disabled if cleanup succeeds.
                    revoke_subject(args, aws, rng)
                    raise
                return {"status": "issued", "tokens": {name: tokens[name] for name in TOKEN_KEYS}}
    except Refusal as error:
        return refusal(error)
    except Exception:
        return refusal()


def provision(args, aws, *, rng=secrets):
    verify_caller_identity(aws, args)
    verify_client(aws, args)
    try:
        aws.idp.admin_get_user(UserPoolId=args.user_pool_id, Username=args.username)
    except Exception as error:  # noqa: BLE001
        need(type(error).__name__ == "UserNotFoundException", "aws_unavailable")
    else:
        raise Refusal("user_exists")
    plan = ["admin_create_user(MessageAction=SUPPRESS,email_verified=true,random_temporary_password)",
            "admin_set_user_password(random,permanent)", "admin_disable_user", "admin_get_user(disabled_readback)"]
    if not args.apply:
        return {"status": "dry_run", "would_run": plan}

    try:
        response = aws.idp.admin_create_user(
            UserPoolId=args.user_pool_id, Username=args.username, MessageAction="SUPPRESS",
            TemporaryPassword=new_password(rng), UserAttributes=[
                {"Name": "email", "Value": args.username}, {"Name": "email_verified", "Value": "true"},
            ],
        )
    except Exception:  # noqa: BLE001
        raise Refusal("provision_failed") from None

    attributes = {entry["Name"]: entry["Value"] for entry in response.get("User", {}).get("Attributes", [])}
    sub = attributes.get("sub", "")
    need(COGNITO_SUB.fullmatch(sub) is not None and attributes.get("email") == args.username,
         "provision_cleanup_unverified")
    target = {"UserPoolId": args.user_pool_id, "Username": sub}
    try:
        aws.idp.admin_set_user_password(**target, Password=new_password(rng), Permanent=True)
    except Exception:  # noqa: BLE001
        raise Refusal("provision_failed") from None
    finally:
        try:
            aws.idp.admin_disable_user(**target)
            disabled = aws.idp.admin_get_user(**target)
            confirmed_sub = any(entry == {"Name": "sub", "Value": sub} for entry in disabled["UserAttributes"])
            need(disabled.get("Enabled") is False and confirmed_sub, "provision_cleanup_unverified")
        except Exception:  # noqa: BLE001
            raise Refusal("provision_cleanup_unverified") from None
    need(disabled.get("UserStatus") == "CONFIRMED", "provision_failed")
    return {"status": "provisioned", "enabled": False, "subject": sub}


def parser():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("command", choices=["check", "issue", "revoke", "provision"])
    for name in ("account-id", "user-pool-id", "client-id", "username"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--aws-profile", default=PROFILE, help="named AWS profile (default: pals-prod-member)")
    p.add_argument("--expected-caller-arn", help="exact STS assumed-role ARN, required for a non-default profile")
    p.add_argument("--broker-function-arn", help="exact published Lambda version ARN, with a numeric qualifier")
    p.add_argument("--broker-expected-sub", help="fixed Cognito user UUID approved for this Lambda version")
    p.add_argument("--out", help="absolute path of the session file to create (issue); its directory must be 0700")
    p.add_argument("--apply", action="store_true", help="provision only: actually create the user")
    return p


def main(argv=None, stdout=None, *, aws_factory=None, broker_factory=None, clock=time.time, rng=secrets):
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
                if args.broker_function_arn is not None:
                    need(args.expected_caller_arn is not None, "invalid_arguments")
                    broker = (broker_factory or Broker)(args.aws_profile)
                    result = invoke_broker(args, broker, clock)
                else:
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
        result, status = refusal(error), 2
    out.write(json.dumps(result, separators=(",", ":")) + "\n")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
