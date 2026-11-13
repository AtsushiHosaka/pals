#!/usr/bin/env python3
"""Plan add-only hosted CIMD clients in the verified existing PALS Cognito pool.

Run with pals-api/.venv/bin/python. Default mode performs only AWS reads.
--apply creates only missing resource servers, dedicated clients and explicitly
requested v2 branding. It never changes IAM, pools, domains or existing clients.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ACCOUNT = "828786775577"
POOL = "ap-northeast-1_CnwrhavzI"
WEB_CLIENT = "4u13065h7ai6d7f6j8km19k7uc"
REGION = "ap-northeast-1"
DOMAIN = "pals-mini-828786775577"
RESOURCE = "https://api.palschat.site/mcp"
BASE = "https://api.palschat.site"
SCOPES = (
    "account.read",
    "environment.read",
    "generation.write",
    "verification.write",
    "explanation.write",
    "operation.read",
    "artifact.read",
)
CLAUDE_URL = "https://claude.ai/oauth/mcp-oauth-client-metadata"
CLAUDE_CALLBACK = "https://claude.ai/api/mcp/auth_callback"


class ConfigurationError(ValueError):
    """A local, non-sensitive prerequisite failure safe to explain to operators."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ConfigurationError(message)


def iam_policy() -> dict:
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    "cognito-idp:DescribeUserPoolClient",
                    "cognito-idp:DescribeManagedLoginBrandingByClient",
                ],
                "Resource": f"arn:aws:cognito-idp:{REGION}:{ACCOUNT}:userpool/{POOL}",
                "Condition": {"StringEquals": {"aws:RequestedRegion": REGION}},
            },
            {
                "Effect": "Allow",
                "Action": ["cognito-idp:DescribeUserPoolDomain"],
                "Resource": "*",
                "Condition": {"StringEquals": {"aws:RequestedRegion": REGION}},
            },
        ],
    }


def bindings(scopes: list[str], callback_id: str | None) -> list[dict]:
    require(
        bool(scopes) and len(set(scopes)) == len(scopes) and set(scopes) <= set(SCOPES),
        "Provide explicit distinct supported scopes",
    )
    result = [
        {
            "name": "pals-mini-cimd-claude",
            "cimd_url": CLAUDE_URL,
            "callback": CLAUDE_CALLBACK,
            "scopes": sorted(scopes),
        }
    ]
    if callback_id is not None:
        require(
            re.fullmatch(r"[A-Za-z0-9_-]{1,128}", callback_id) is not None,
            "Use the actual ChatGPT callback ID from its connection UI",
        )
        result.append(
            {
                "name": "pals-mini-cimd-chatgpt-" + callback_id,
                "cimd_url": "https://chatgpt.com/oauth/" + callback_id + "/client.json",
                "callback": "https://chatgpt.com/connector/oauth/" + callback_id,
                "scopes": sorted(scopes),
            }
        )
    return result


def client_parameters(binding: dict) -> dict:
    return {
        "UserPoolId": POOL,
        "ClientName": binding["name"],
        "GenerateSecret": False,
        "AllowedOAuthFlows": ["code"],
        "AllowedOAuthFlowsUserPoolClient": True,
        "AllowedOAuthScopes": [
            "openid",
            *[RESOURCE + "/" + s for s in binding["scopes"]],
        ],
        "CallbackURLs": [binding["callback"]],
        "SupportedIdentityProviders": ["COGNITO"],
        "ExplicitAuthFlows": ["ALLOW_USER_SRP_AUTH"],
        "EnableTokenRevocation": True,
        "PreventUserExistenceErrors": "ENABLED",
        "AccessTokenValidity": 900,
        "IdTokenValidity": 900,
        "RefreshTokenValidity": 86400,
        "TokenValidityUnits": {
            "AccessToken": "seconds",
            "IdToken": "seconds",
            "RefreshToken": "seconds",
        },
        "RefreshTokenRotation": {"Feature": "ENABLED", "RetryGracePeriodSeconds": 0},
    }


def check_existing(actual: dict, binding: dict) -> None:
    expected = client_parameters(binding)
    for field in (
        "UserPoolId",
        "ClientName",
        "AllowedOAuthFlowsUserPoolClient",
        "EnableTokenRevocation",
        "RefreshTokenRotation",
    ):
        require(
            actual.get(field) == expected[field],
            "Existing dedicated client has incompatible " + field,
        )
    require(
        not actual.get("ClientSecret") and actual.get("ClientId") != WEB_CLIENT,
        "Existing client is not a dedicated public client",
    )
    for field in (
        "AllowedOAuthFlows",
        "AllowedOAuthScopes",
        "CallbackURLs",
        "SupportedIdentityProviders",
        "ExplicitAuthFlows",
    ):
        require(
            set(actual.get(field, [])) == set(expected[field]),
            "Existing dedicated client has incompatible " + field,
        )
    scale = {"seconds": 1, "minutes": 60, "hours": 3600, "days": 86400}
    units = actual.get("TokenValidityUnits") or {}
    for kind, maximum in (
        ("AccessToken", 900),
        ("IdToken", 900),
        ("RefreshToken", 86400),
    ):
        default = "days" if kind == "RefreshToken" else "hours"
        require(
            actual.get(kind + "Validity", 0) * scale.get(units.get(kind, default), 0)
            == maximum,
            "Existing dedicated client has incompatible token validity",
        )


def inspect(cognito, requested: list[dict]) -> dict:
    native = cognito.describe_user_pool_domain(Domain=DOMAIN)["DomainDescription"]
    version = native.get("ManagedLoginVersion", 1)
    require(
        native.get("UserPoolId") == POOL
        and native.get("Status") == "ACTIVE"
        and version in {1, 2},
        "Existing Cognito login domain is not ready in the pinned pool",
    )
    pool = cognito.describe_user_pool(UserPoolId=POOL)["UserPool"]
    require(pool.get("Id") == POOL, "Existing pool identity does not match")
    tier = pool.get("UserPoolTier")
    require(
        isinstance(tier, str) and tier in {"LITE", "ESSENTIALS", "PLUS"},
        "Existing pool tier is missing or unknown; refresh rotation support cannot be verified",
    )
    clients = []
    for page in cognito.get_paginator("list_user_pool_clients").paginate(
        UserPoolId=POOL, PaginationConfig={"PageSize": 60}
    ):
        clients.extend(page["UserPoolClients"])
    resources = []
    for page in cognito.get_paginator("list_resource_servers").paginate(
        UserPoolId=POOL, PaginationConfig={"PageSize": 50}
    ):
        resources.extend(page["ResourceServers"])
    same = [x for x in resources if x["Identifier"] == RESOURCE]
    require(len(same) <= 1, "Duplicate resource identifier")
    if same:
        actual_scopes = [x["ScopeName"] for x in same[0].get("Scopes", [])]
        require(
            len(actual_scopes) == len(SCOPES) and set(actual_scopes) == set(SCOPES),
            "Existing resource scopes conflict; no update is permitted",
        )
    found, branding = {}, set()
    for binding in requested:
        same_name = [x for x in clients if x["ClientName"] == binding["name"]]
        require(
            len(same_name) <= 1,
            "Duplicate dedicated client names require manual review",
        )
        if same_name:
            identifier = same_name[0]["ClientId"]
            actual = cognito.describe_user_pool_client(
                UserPoolId=POOL, ClientId=identifier
            )["UserPoolClient"]
            check_existing(actual, binding)
            found[binding["name"]] = identifier
            if version == 2:
                try:
                    item = cognito.describe_managed_login_branding_by_client(
                        UserPoolId=POOL,
                        ClientId=identifier,
                        ReturnMergedResources=False,
                    )["ManagedLoginBranding"]
                    require(
                        item.get("UserPoolId") == POOL
                        and bool(item.get("ManagedLoginBrandingId")),
                        "Existing branding identity is invalid",
                    )
                    branding.add(identifier)
                except cognito.exceptions.ResourceNotFoundException:
                    pass
    return {
        "pool_tier": tier,
        "version": version,
        "resource_exists": bool(same),
        "clients": found,
        "branding": branding,
    }


def plan(snapshot: dict, requested: list[dict]) -> dict:
    actions = []
    if not snapshot["resource_exists"]:
        actions.append(
            {
                "operation": "create_resource_server",
                "parameters": {
                    "UserPoolId": POOL,
                    "Identifier": RESOURCE,
                    "Name": "pals-mini-mcp",
                    "Scopes": [
                        {"ScopeName": s, "ScopeDescription": "PALS " + s}
                        for s in SCOPES
                    ],
                },
            }
        )
    for binding in requested:
        identifier = snapshot["clients"].get(binding["name"])
        if identifier is None:
            actions.append(
                {
                    "operation": "create_user_pool_client",
                    "parameters": client_parameters(binding),
                }
            )
        if snapshot["version"] == 2 and identifier not in snapshot["branding"]:
            actions.append(
                {
                    "operation": "create_managed_login_branding",
                    "client_name": binding["name"],
                    "requires_flag": "--create-managed-login-branding",
                }
            )
    return {
        "account_id": ACCOUNT,
        "user_pool_id": POOL,
        "resource_url": RESOURCE,
        "authorization_server_url": BASE,
        "managed_login_version": snapshot["version"],
        "pool_tier": snapshot["pool_tier"],
        "apply_ready": snapshot["pool_tier"] in {"ESSENTIALS", "PLUS"},
        "actions": actions,
        "iam_role_proposal": "pals-mini-prod-api",
        "iam_policy": iam_policy(),
    }


def environment(snapshot: dict, requested: list[dict]) -> dict | None:
    if snapshot.get("pool_tier") not in {"ESSENTIALS", "PLUS"}:
        return None
    if not snapshot["resource_exists"] or any(
        b["name"] not in snapshot["clients"] for b in requested
    ):
        return None
    if snapshot["version"] == 2 and any(
        snapshot["clients"][b["name"]] not in snapshot["branding"] for b in requested
    ):
        return None
    external, cimd = [], []
    for binding in requested:
        identifier = snapshot["clients"][binding["name"]]
        external.append(
            {
                "client_id": identifier,
                "name": binding["name"],
                "auth_method": "cimd",
                "scopes": binding["scopes"],
            }
        )
        cimd.append(
            {
                "client_id": identifier,
                "cimd_url": binding["cimd_url"],
                "redirect_uris": [binding["callback"]],
                "scopes": binding["scopes"],
            }
        )
    issuer = f"https://cognito-idp.{REGION}.amazonaws.com/{POOL}"
    compact = lambda value: json.dumps(value, separators=(",", ":"))
    return {
        "PALS_EXTERNAL_RESOURCE_URL": RESOURCE,
        "PALS_EXTERNAL_AUTHORIZATION_SERVER_URL": BASE,
        "PALS_EXTERNAL_CLIENTS": compact(external),
        "PALS_CIMD_CLIENTS": compact(cimd),
        "PALS_CIMD_PUBLIC_BASE_URL": BASE,
        "PALS_CIMD_COGNITO_LOGIN_BASE_URL": f"https://{DOMAIN}.auth.{REGION}.amazoncognito.com",
        "PALS_COGNITO_ISSUER": issuer,
        "PALS_COGNITO_JWKS_URL": issuer + "/.well-known/jwks.json",
    }


def execute(
    cognito,
    proposal: dict,
    requested: list[dict],
    *,
    create_branding: bool,
    progress: dict | None = None,
) -> dict:
    require(
        all(
            a["operation"]
            in {
                "create_resource_server",
                "create_user_pool_client",
                "create_managed_login_branding",
            }
            for a in proposal["actions"]
        ),
        "Only add-only Cognito operations are permitted",
    )
    require(
        create_branding
        or not any(
            a["operation"] == "create_managed_login_branding"
            for a in proposal["actions"]
        ),
        "Managed-login v2 branding requires explicit --create-managed-login-branding before any writes",
    )
    require(
        proposal.get("pool_tier") in {"ESSENTIALS", "PLUS"},
        "Refresh token rotation requires ESSENTIALS or PLUS; the planned pool tier is LITE, missing, or unsupported. No tier change is performed",
    )
    # Recheck immediately before writes; a plan is not evidence of the current tier.
    native_pool = cognito.describe_user_pool(UserPoolId=POOL)["UserPool"]
    require(native_pool.get("Id") == POOL, "Existing pool identity does not match")
    require(
        native_pool.get("UserPoolTier") in {"ESSENTIALS", "PLUS"},
        "Refresh token rotation requires ESSENTIALS or PLUS; the current pool tier is LITE, missing, or unsupported. No tier change is performed",
    )
    for action in proposal["actions"]:
        operation = action["operation"]
        require(
            operation
            in {
                "create_resource_server",
                "create_user_pool_client",
                "create_managed_login_branding",
            },
            "Only add-only Cognito operations are permitted",
        )
        if operation != "create_managed_login_branding":
            if progress is not None:
                progress["attempted"].append(operation)
            getattr(cognito, operation)(**action["parameters"])
        else:
            fresh = inspect(cognito, requested)
            identifier = fresh["clients"][action["client_name"]]
            if progress is not None:
                progress["attempted"].append(operation)
            cognito.create_managed_login_branding(
                UserPoolId=POOL, ClientId=identifier, UseCognitoProvidedValues=True
            )
        if progress is not None:
            progress["completed"].append(operation)
    return inspect(cognito, requested)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="pals-prod-member")
    parser.add_argument("--scopes", nargs="+", required=True, choices=SCOPES)
    parser.add_argument(
        "--chatgpt-callback-id",
        help="Exact ID supplied by ChatGPT connection UI; no default",
    )
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--create-managed-login-branding", action="store_true")
    parser.add_argument(
        "--iam-policy-file",
        type=Path,
        help="Create a new proposal file only; IAM is never changed",
    )
    args = parser.parse_args()
    cognito = sts = None
    progress = {"attempted": [], "completed": []}
    try:
        import boto3
        from botocore.config import Config

        config = Config(
            connect_timeout=3, read_timeout=5, retries={"total_max_attempts": 1}
        )
        require(
            args.iam_policy_file is None or not args.iam_policy_file.exists(),
            "IAM proposal file already exists; no file is overwritten",
        )
        session = boto3.Session(profile_name=args.profile, region_name=REGION)
        sts = session.client(
            "sts", endpoint_url=f"https://sts.{REGION}.amazonaws.com", config=config
        )
        require(
            sts.get_caller_identity()["Account"] == ACCOUNT,
            "AWS account does not match pinned PALS member account",
        )
        requested = bindings(args.scopes, args.chatgpt_callback_id)
        cognito = session.client(
            "cognito-idp",
            endpoint_url=f"https://cognito-idp.{REGION}.amazonaws.com",
            config=config,
        )
        snapshot = inspect(cognito, requested)
        proposal = plan(snapshot, requested)
        if args.apply:
            snapshot = execute(
                cognito,
                proposal,
                requested,
                create_branding=args.create_managed_login_branding,
                progress=progress,
            )
        if args.iam_policy_file is not None:
            with args.iam_policy_file.open("x") as output:
                output.write(json.dumps(iam_policy(), indent=2) + "\n")
        print(
            json.dumps(
                {
                    "mode": "apply" if args.apply else "plan",
                    "proposal": proposal,
                    "environment": environment(snapshot, requested),
                    "host_compatibility_verified": False,
                },
                indent=2,
            )
        )
        return 0
    except Exception as exc:  # noqa: BLE001 -- CLI boundary never prints native request/response material.
        # Local prerequisites contain no secret values. Never echo native error messages.
        reason = str(exc) if isinstance(exc, ConfigurationError) else type(exc).__name__
        response = getattr(exc, "response", {})
        if (
            isinstance(response, dict)
            and response.get("Error", {}).get("Code")
            == "FeatureUnavailableInTierException"
        ):
            reason = "Native Cognito rejected a feature for the current tier. Refresh token rotation requires ESSENTIALS or PLUS; no tier change is performed"
        print(
            json.dumps(
                {
                    "error": reason,
                    "completed_additions": progress["completed"],
                    "attempted_additions": progress["attempted"],
                    "partial_success_possible": bool(progress["attempted"]),
                    "next_step": "Rerun the read-only plan to inspect retained additions before retrying"
                    if progress["attempted"]
                    else "Resolve the stated prerequisite before applying",
                    "existing_resources_updated_or_deleted": False,
                    "pool_tier_changed": False,
                }
            ),
            file=sys.stderr,
        )
        return 2
    finally:
        if cognito is not None:
            cognito.close()
        if sts is not None:
            sts.close()


if __name__ == "__main__":
    raise SystemExit(main())
