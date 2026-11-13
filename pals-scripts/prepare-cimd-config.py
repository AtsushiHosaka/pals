#!/usr/bin/env python3
"""Project non-secret Terraform OAuth outputs into API environment values.

Input is the full object from `terraform output -json`, via a file or stdin.
This helper does not activate OAuth, assert host compatibility, or contact AWS.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import shlex
import sys
from pathlib import Path
from urllib.parse import urlsplit

OUTPUT = "external_mcp_oauth_candidates"
SCOPES = frozenset(
    {
        "account.read",
        "environment.read",
        "generation.write",
        "verification.write",
        "explanation.write",
        "operation.read",
        "artifact.read",
    }
)
CLIENT_FIELDS = {
    "client_id",
    "auth_method",
    "name",
    "scopes",
    "oauth_scopes",
    "callback_urls",
    "cimd_url",
    "managed_login_branding_verified",
}
MAX_BYTES = 1_048_576


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        require(key not in result, "Input contains duplicate JSON keys")
        result[key] = value
    return result


def origin(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlsplit(value)
    hostname = parsed.hostname or ""
    if (
        not re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)+", hostname)
        or len(hostname) > 253
    ):
        return False
    try:
        ipaddress.ip_address(hostname)
        return False
    except ValueError:
        return value == "https://" + hostname


def compact(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def prepare_config(document: object) -> dict[str, str]:
    require(
        isinstance(document, dict), "Expected the full Terraform output JSON object"
    )
    wrapper = document.get(OUTPUT)
    require(
        isinstance(wrapper, dict) and wrapper.get("sensitive") is False,
        "Required non-sensitive Terraform output is missing or marked sensitive",
    )
    data = wrapper.get("value")
    require(isinstance(data, dict), "OAuth output value is missing")
    for flag in (
        "managed_login_ready",
        "pkce_required_by_facade",
        "native_configuration_inspection_required",
    ):
        require(data.get(flag) is True, "OAuth output is not ready: " + flag)
    require(
        type(data.get("ready_for_enable")) is bool,
        "Host readiness must be explicit; configuration is not compatibility evidence",
    )
    require(
        data.get("authorization_response_iss_parameter_supported") is False
        and data.get("token_endpoint_auth_methods_supported") == ["none"],
        "Unsupported OAuth facade contract",
    )
    require(
        type(data.get("managed_login_version")) is int
        and data["managed_login_version"] in {1, 2},
        "Managed login version is missing",
    )
    base, login = (
        data.get("authorization_server_url"),
        data.get("cognito_login_base_url"),
    )
    require(
        origin(base) and origin(login),
        "Facade and Cognito login origins must be exact HTTPS origins",
    )
    resource = data.get("resource_url")
    require(
        isinstance(resource, str)
        and resource.endswith("/mcp")
        and origin(resource[:-4]),
        "Resource must identify the canonical HTTPS /mcp endpoint",
    )
    issuer = data.get("issuer_url")
    require(
        isinstance(issuer, str)
        and re.fullmatch(
            r"https://cognito-idp\.([a-z]{2}-[a-z]+-\d)\.amazonaws\.com/\1_[A-Za-z0-9]+",
            issuer,
        )
        is not None,
        "Native Cognito issuer is missing or invalid",
    )
    require(
        data.get("jwks_url") == issuer + "/.well-known/jwks.json",
        "Native JWKS must match the Cognito issuer",
    )
    clients = data.get("clients")
    require(
        isinstance(clients, list) and bool(clients), "Provisioned clients are missing"
    )
    external, cimd, ids, urls = [], [], set(), set()
    for client in clients:
        require(
            isinstance(client, dict) and set(client) == CLIENT_FIELDS,
            "Client output has an incomplete or unsupported field set",
        )
        identifier, name, scopes = client["client_id"], client["name"], client["scopes"]
        require(
            isinstance(identifier, str)
            and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", identifier) is not None
            and identifier not in ids,
            "Client IDs must be valid and distinct",
        )
        ids.add(identifier)
        require(
            isinstance(name, str)
            and 1 <= len(name) <= 128
            and not any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in name),
            "Client name is invalid",
        )
        require(
            isinstance(scopes, list)
            and 1 <= len(scopes) <= 7
            and all(isinstance(s, str) and s in SCOPES for s in scopes)
            and len(set(scopes)) == len(scopes),
            "Client permissions must be explicit and distinct",
        )
        require(
            isinstance(client["oauth_scopes"], list)
            and all(isinstance(s, str) for s in client["oauth_scopes"])
            and len(set(client["oauth_scopes"])) == len(client["oauth_scopes"])
            and set(client["oauth_scopes"])
            == {"openid", *(resource + "/" + s for s in scopes)},
            "Native OAuth permissions must match the resource and short scopes",
        )
        callbacks, url, method = (
            client["callback_urls"],
            client["cimd_url"],
            client["auth_method"],
        )
        require(
            isinstance(callbacks, list)
            and bool(callbacks)
            and all(isinstance(c, str) for c in callbacks),
            "Explicit callbacks are missing",
        )
        require(
            type(client["managed_login_branding_verified"]) is bool,
            "Managed login branding readiness is missing",
        )
        if data["managed_login_version"] == 2:
            require(
                client["managed_login_branding_verified"] is True,
                "Each managed login v2 client requires verified branding",
            )
        if url is None:
            require(
                method == "registered_cognito",
                "Registered client classification is invalid",
            )
        else:
            require(
                method == "cimd" and isinstance(url, str) and url not in urls,
                "CIMD clients must have distinct explicit mappings",
            )
            urls.add(url)
            if url == "https://claude.ai/oauth/mcp-oauth-client-metadata":
                expected = "https://claude.ai/api/mcp/auth_callback"
            else:
                match = re.fullmatch(
                    r"https://chatgpt\.com/oauth/([A-Za-z0-9_-]{1,128})/client\.json",
                    url,
                )
                require(match is not None, "Unsupported hosted-client CIMD URL")
                expected = "https://chatgpt.com/connector/oauth/" + match.group(1)
            require(
                callbacks == [expected],
                "CIMD callback must exactly match its hosted client",
            )
            cimd.append(
                {
                    "cimd_url": url,
                    "client_id": identifier,
                    "redirect_uris": callbacks,
                    "scopes": scopes,
                }
            )
        external.append(
            {
                "client_id": identifier,
                "name": name,
                "auth_method": method,
                "scopes": scopes,
            }
        )
    require(1 <= len(cimd) <= 10, "One to ten provisioned CIMD bindings are required")
    return {
        "PALS_EXTERNAL_RESOURCE_URL": resource,
        "PALS_EXTERNAL_AUTHORIZATION_SERVER_URL": base,
        "PALS_EXTERNAL_CLIENTS": compact(external),
        "PALS_CIMD_PUBLIC_BASE_URL": base,
        "PALS_CIMD_COGNITO_LOGIN_BASE_URL": login,
        "PALS_CIMD_CLIENTS": compact(cimd),
        "PALS_COGNITO_ISSUER": issuer,
        "PALS_COGNITO_JWKS_URL": data["jwks_url"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input",
        nargs="?",
        default="-",
        help="Terraform output JSON file, or - for stdin",
    )
    parser.add_argument("--format", choices=("shell", "json"), default="shell")
    args = parser.parse_args()
    try:
        if args.input == "-":
            raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        else:
            with Path(args.input).open("rb") as source:
                raw = source.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "Terraform output exceeds the input size limit")
        values = prepare_config(json.loads(raw, object_pairs_hook=unique_object))
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError):
        print(
            "CIMD configuration refused: input is invalid, incomplete, sensitive, or not ready.",
            file=sys.stderr,
        )
        return 2
    if args.format == "json":
        print(json.dumps(values, ensure_ascii=False, indent=2))
    else:
        print(
            "# Prepared values only. Activation, compatibility approval and billing policy are not set."
        )
        for key, value in values.items():
            print("export " + key + "=" + shlex.quote(value))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
