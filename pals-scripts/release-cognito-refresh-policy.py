#!/usr/bin/env python3
"""Read-only AWS guard for a public Cognito client's nonrotating refresh policy.

Input is a bounded public descriptor, never session contents or tokens. Success
authorizes no AWS mutation and does not itself refresh a token. The caller must
enforce its own 20-second process deadline. Tests of this SDK boundary are not
live AWS acceptance.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import os
import re
import sys

REGION = "ap-northeast-1"
PROFILE = "pals-prod-member"
MAX_INPUT_BYTES = 4096
FIELDS = frozenset({"region", "account_id", "user_pool_id", "client_id"})
WORKLOAD_FIELDS = FIELDS | {"profile", "expected_caller_arn", "refresh_broker_arn"}
BROKER_SCHEMA = "pals.release-cognito-refresh-policy.v1"
BROKER_ARN = re.compile(rf"arn:aws:lambda:{REGION}:(?P<account>[0-9]{{12}}):function:pals-release-cognito-refresh-policy:(?P<version>[1-9][0-9]{{0,18}})")
AWS_PROFILE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
STS_CALLER = re.compile(r"arn:aws:sts::(?P<account>[0-9]{12}):assumed-role/[\w+=,.@-]{1,64}/[\w+=,.@-]{2,64}", re.ASCII)
CODES = frozenset({
    "invalid_descriptor", "aws_unavailable", "caller_account_mismatch", "caller_arn_mismatch",
    "client_response_invalid", "client_identity_mismatch", "client_secret_present",
    "refresh_rotation_not_disabled", "refresh_auth_flow_unavailable",
    "broker_binding_mismatch", "broker_response_invalid",
})


class Refusal(Exception):
    """Only fixed, non-sensitive codes may cross the CLI boundary."""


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


def validate_descriptor(value):
    if (type(value) is not dict or set(value) not in (FIELDS, WORKLOAD_FIELDS)
            or any(type(item) is not str for item in value.values())
            or value["region"] != REGION
            or re.fullmatch(r"[0-9]{12}", value["account_id"]) is None
            or re.fullmatch(re.escape(REGION) + r"_[A-Za-z0-9]{1,64}", value["user_pool_id"]) is None
            or re.fullmatch(r"[A-Za-z0-9]{1,128}", value["client_id"]) is None):
        raise Refusal("invalid_descriptor")
    if "profile" in value:
        caller = STS_CALLER.fullmatch(value["expected_caller_arn"])
        broker = BROKER_ARN.fullmatch(value["refresh_broker_arn"])
        if (not AWS_PROFILE.fullmatch(value["profile"]) or not caller or caller["account"] != value["account_id"]
                or not broker or broker["account"] != value["account_id"]):
            raise Refusal("invalid_descriptor")
    return value


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Refusal("invalid_descriptor")
        result[key] = value
    return result


def parse_descriptor(raw):
    if not isinstance(raw, (str, bytes)) or not 0 < len(raw) <= MAX_INPUT_BYTES:
        raise Refusal("invalid_descriptor")
    try:
        return validate_descriptor(json.loads(raw, object_pairs_hook=_unique_object))
    except (ValueError, UnicodeError):
        raise Refusal("invalid_descriptor") from None


def binding_sha256(descriptor):
    target = {field: descriptor[field] for field in FIELDS}
    return hashlib.sha256(json.dumps(target, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sdk_session(profile, session_factory, config_factory):
    if session_factory is None:
        import boto3
        session_factory = boto3.Session
    if config_factory is None:
        from botocore.config import Config
        config_factory = Config
    config = config_factory(connect_timeout=5, read_timeout=10,
                            retries={"total_max_attempts": 1, "mode": "standard"},
                            ignore_configured_endpoint_urls=True)
    return session_factory(profile_name=profile, region_name=REGION), config


def require_identity(session, config, descriptor):
    identity = session.client("sts", config=config).get_caller_identity()
    if type(identity) is not dict or identity.get("Account") != descriptor["account_id"]:
        raise Refusal("caller_account_mismatch")
    if "expected_caller_arn" in descriptor and identity.get("Arn") != descriptor["expected_caller_arn"]:
        raise Refusal("caller_arn_mismatch")


def require_client_policy(session, config, descriptor):
    response = session.client("cognito-idp", config=config).describe_user_pool_client(
        UserPoolId=descriptor["user_pool_id"], ClientId=descriptor["client_id"],
    )
    client = response.get("UserPoolClient") if type(response) is dict else None
    if type(client) is not dict:
        raise Refusal("client_response_invalid")
    if client.get("UserPoolId") != descriptor["user_pool_id"] or client.get("ClientId") != descriptor["client_id"]:
        raise Refusal("client_identity_mismatch")
    if "ClientSecret" in client or "ClientSecretArn" in client:
        raise Refusal("client_secret_present")
    if "RefreshTokenRotation" in client:
        rotation = client["RefreshTokenRotation"]
        if type(rotation) is not dict or ("Feature" in rotation and rotation["Feature"] != "DISABLED"):
            raise Refusal("refresh_rotation_not_disabled")
    flows = client.get("ExplicitAuthFlows")
    if (type(flows) is not list or any(type(flow) is not str for flow in flows)
            or "ALLOW_REFRESH_TOKEN_AUTH" not in flows):
        raise Refusal("refresh_auth_flow_unavailable")


def require_broker_policy(session, config, descriptor):
    arn = descriptor["refresh_broker_arn"]
    request = {"schema_version": BROKER_SCHEMA, "binding_sha256": binding_sha256(descriptor)}
    response = session.client("lambda", config=config).invoke(
        FunctionName=arn, InvocationType="RequestResponse", Payload=json.dumps(request, separators=(",", ":")).encode(),
    )
    with contextlib.closing(response["Payload"]) as stream:
        if (response.get("StatusCode") != 200 or "FunctionError" in response
                or response.get("ExecutedVersion") != arn.rsplit(":", 1)[1]):
            raise Refusal("broker_response_invalid")
        payload = stream.read(MAX_INPUT_BYTES + 1)
    try:
        if len(payload) > MAX_INPUT_BYTES:
            raise ValueError
        reply = json.loads(payload, object_pairs_hook=_unique_object)
    except (Refusal, ValueError, UnicodeError):
        raise Refusal("broker_response_invalid") from None
    if type(reply) is dict and set(reply) == {"allowed"} and reply["allowed"] is True:
        return
    if type(reply) is dict and set(reply) == {"allowed", "code"} and reply["allowed"] is False:
        code = reply["code"]
        if type(code) is str and code in CODES:
            raise Refusal(code)
    raise Refusal("broker_response_invalid")


def require_policy(descriptor, *, session_factory=None, config_factory=None):
    descriptor = validate_descriptor(descriptor)
    # Silence SDK debug output and credential-provider diagnostics. Exceptions are
    # converted to a fixed code without serializing their message or response.
    with _quiet_sdk():
        try:
            session, config = sdk_session(descriptor.get("profile", PROFILE), session_factory, config_factory)
            require_identity(session, config, descriptor)
            if "refresh_broker_arn" in descriptor:
                require_broker_policy(session, config, descriptor)
            else:
                require_client_policy(session, config, descriptor)
        except Refusal:
            raise
        except Exception:
            raise Refusal("aws_unavailable") from None


def refusal(error=None):
    code = str(error) if isinstance(error, Refusal) else None
    return {"allowed": False, "code": code if code in CODES else "aws_unavailable"}


def broker_handler(event, context, *, environ=None, session_factory=None, config_factory=None):
    """Lambda uses this same policy check and returns only a Boolean or closed refusal."""
    source = os.environ if environ is None else environ
    try:
        with _quiet_sdk():
            descriptor = validate_descriptor({"region": REGION, "account_id": source.get("PALS_REFRESH_ACCOUNT_ID"),
                                              "user_pool_id": source.get("PALS_REFRESH_USER_POOL_ID"),
                                              "client_id": source.get("PALS_REFRESH_CLIENT_ID")})
            arn = BROKER_ARN.fullmatch(context.invoked_function_arn)
            if (not arn or arn["account"] != descriptor["account_id"] or arn["version"] != context.function_version
                    or type(event) is not dict or event != {"schema_version": BROKER_SCHEMA,
                                                            "binding_sha256": binding_sha256(descriptor)}):
                raise Refusal("broker_binding_mismatch")
            session, config = sdk_session(None, session_factory, config_factory)
            require_identity(session, config, descriptor)
            require_client_policy(session, config, descriptor)
            return {"allowed": True}
    except Exception as error:
        return refusal(error)


def main(stdin=None, stdout=None, *, session_factory=None, config_factory=None):
    source = stdin if stdin is not None else sys.stdin.buffer
    output = stdout if stdout is not None else sys.stdout
    try:
        descriptor = parse_descriptor(source.read(MAX_INPUT_BYTES + 1))
        require_policy(descriptor, session_factory=session_factory, config_factory=config_factory)
        result, status = {"allowed": True}, 0
    except Exception as error:
        result, status = refusal(error), 2
    output.write(json.dumps(result, separators=(",", ":")) + "\n")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
