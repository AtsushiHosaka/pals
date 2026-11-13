"""Provisioned OAuth data is projected without activation or secret fields."""

import copy
import importlib.util
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "prepare-cimd-config.py"
spec = importlib.util.spec_from_file_location("prepare_cimd_config", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def ready():
    resource = "https://pals.example/mcp"
    issuer = "https://cognito-idp.ap-northeast-1.amazonaws.com/ap-northeast-1_Testpool"
    return {
        module.OUTPUT: {
            "sensitive": False,
            "value": {
                "resource_url": resource,
                "issuer_url": issuer,
                "jwks_url": issuer + "/.well-known/jwks.json",
                "authorization_server_url": "https://auth.pals.example",
                "cognito_login_base_url": "https://pals-domain.auth.ap-northeast-1.amazoncognito.com",
                "managed_login_version": 1,
                "managed_login_ready": True,
                "ready_for_enable": True,
                "authorization_response_iss_parameter_supported": False,
                "pkce_required_by_facade": True,
                "token_endpoint_auth_methods_supported": ["none"],
                "native_configuration_inspection_required": True,
                "clients": [
                    {
                        "client_id": "ClaudeNativeClient",
                        "auth_method": "cimd",
                        "name": "Claude",
                        "scopes": ["operation.read", "verification.write"],
                        "oauth_scopes": [
                            "openid",
                            resource + "/operation.read",
                            resource + "/verification.write",
                        ],
                        "callback_urls": ["https://claude.ai/api/mcp/auth_callback"],
                        "cimd_url": "https://claude.ai/oauth/mcp-oauth-client-metadata",
                        "managed_login_branding_verified": False,
                    }
                ],
            },
        }
    }


def data(document):
    return document[module.OUTPUT]["value"]


def test_mixed_clients_keep_native_ids_and_only_cimd_bindings():
    document = ready()
    manual = copy.deepcopy(data(document)["clients"][0])
    manual.update(
        client_id="ManualNativeClient",
        auth_method="registered_cognito",
        cimd_url=None,
        callback_urls=["https://client.example/callback"],
    )
    data(document)["clients"].append(manual)
    values = module.prepare_config(document)
    external = json.loads(values["PALS_EXTERNAL_CLIENTS"])
    cimd = json.loads(values["PALS_CIMD_CLIENTS"])
    assert [c["client_id"] for c in external] == [
        "ClaudeNativeClient",
        "ManualNativeClient",
    ]
    assert len(cimd) == 1 and cimd[0]["client_id"] == "ClaudeNativeClient"
    assert cimd[0]["redirect_uris"] == ["https://claude.ai/api/mcp/auth_callback"]
    assert (
        values["PALS_COGNITO_ISSUER"]
        != values["PALS_EXTERNAL_AUTHORIZATION_SERVER_URL"]
    )
    assert not any(
        "ENABLED" in key or "COMPATIBILITY" in key or "POLICY" in key for key in values
    )
    assert set(external[0]) == {"client_id", "name", "auth_method", "scopes"}


@pytest.mark.parametrize(
    "field,value",
    [
        ("ready_for_enable", None),
        ("managed_login_ready", None),
        ("native_configuration_inspection_required", False),
        ("pkce_required_by_facade", "true"),
        ("authorization_response_iss_parameter_supported", True),
        ("token_endpoint_auth_methods_supported", ["client_secret_basic"]),
        ("authorization_server_url", "https://auth.pals.example/path"),
        ("authorization_server_url", "https://auth.pals.example:443"),
        ("resource_url", "https://pals.example/other"),
        ("cognito_login_base_url", None),
        ("jwks_url", "https://other.example/jwks"),
        (
            "issuer_url",
            "https://cognito-idp.us-east-1.amazonaws.com/ap-northeast-1_Testpool",
        ),
        ("clients", []),
    ],
)
def test_missing_or_inconsistent_readiness_is_rejected(field, value):
    document = ready()
    data(document)[field] = value
    with pytest.raises(ValueError):
        module.prepare_config(document)


def test_unverified_host_can_prepare_auth_configuration_without_activation():
    document = ready()
    data(document)["ready_for_enable"] = False
    values = module.prepare_config(document)
    assert values["PALS_CIMD_PUBLIC_BASE_URL"] == "https://auth.pals.example"
    assert {
        "PALS_EXTERNAL_ENABLED",
        "PALS_EXTERNAL_HOST_COMPATIBILITY_VERIFIED",
        "PALS_CIMD_ENABLED",
    }.isdisjoint(values)


@pytest.mark.parametrize(
    "field,value",
    [
        ("client_id", ""),
        ("scopes", []),
        ("scopes", ["admin.write"]),
        ("name", "\ud800"),
        ("scopes", ["operation.read", "operation.read"]),
        ("oauth_scopes", ["openid"]),
        ("auth_method", "registered_cognito"),
        ("callback_urls", ["https://claude.ai/*"]),
        ("cimd_url", "https://chatgpt.com/oauth/client.json"),
    ],
)
def test_invalid_client_or_permission_mapping_is_rejected(field, value):
    document = ready()
    data(document)["clients"][0][field] = value
    with pytest.raises(ValueError):
        module.prepare_config(document)


def test_duplicate_ids_cimd_urls_sensitive_and_unbranded_v2_are_rejected():
    for mutate in (
        lambda d: d[module.OUTPUT].update(sensitive=True),
        lambda d: data(d).update(managed_login_version=2),
        lambda d: data(d)["clients"].append(copy.deepcopy(data(d)["clients"][0])),
        lambda d: data(d)["clients"][0].update(client_secret="do-not-emit"),
    ):
        document = ready()
        mutate(document)
        with pytest.raises(ValueError):
            module.prepare_config(document)
    document = ready()
    data(document).update(managed_login_version=2)
    data(document)["clients"][0]["managed_login_branding_verified"] = True
    assert module.prepare_config(document)


def test_chatgpt_uses_exact_callback_id_and_native_client_id():
    document = ready()
    data(document)["clients"][0].update(
        cimd_url="https://chatgpt.com/oauth/CallbackId_1/client.json",
        callback_urls=["https://chatgpt.com/connector/oauth/CallbackId_1"],
    )
    values = module.prepare_config(document)
    assert (
        json.loads(values["PALS_CIMD_CLIENTS"])[0]["client_id"] == "ClaudeNativeClient"
    )
    data(document)["clients"][0]["callback_urls"] = [
        "https://chatgpt.com/connector/oauth/other"
    ]
    with pytest.raises(ValueError):
        module.prepare_config(document)


def test_cli_file_stdin_shell_quoting_and_no_partial_or_sensitive_output(tmp_path):
    document = ready()
    data(document)["clients"][0]["name"] = "Claude ' $(printf unsafe) `printf unsafe`"
    document["unrelated_sensitive_output"] = {
        "sensitive": True,
        "value": "never-echo-this",
    }
    source = tmp_path / "terraform.json"
    source.write_text(json.dumps(document))
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(source), "--format", "json"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0 and "never-echo-this" not in result.stdout
    expected = json.loads(result.stdout)
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        check=False,
        input=source.read_text(),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    projected = {}
    for line in result.stdout.splitlines():
        if line.startswith("export "):
            key, value = shlex.split(line)[1].split("=", 1)
            projected[key] = value
    assert projected == expected
    for invalid in ('{"secret": "never-echo-this"}', '{"x":1,"x":2}', "{"):
        failed = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=invalid,
            capture_output=True,
            text=True,
            check=False,
        )
        assert failed.returncode == 2 and failed.stdout == ""
        assert (
            "never-echo-this" not in failed.stderr and "Traceback" not in failed.stderr
        )


def test_projection_is_accepted_by_actual_api_settings():
    api = SCRIPT.parents[1] / "pals-api"
    code = """
from app.core.external_tools_config import ExternalToolsSettings
from app.core.cimd_oauth_config import CimdOAuthSettings
from app.core.config import Settings
external = ExternalToolsSettings(_env_file=None)
cimd = CimdOAuthSettings(_env_file=None)
settings = Settings(_env_file=None)
assert not external.enabled and not external.host_compatibility_verified and not cimd.enabled
assert external.clients[0].client_id == cimd.clients[0].client_id
assert external.clients[0].auth_method == 'cimd'
assert external.authorization_server_url == cimd.public_base_url
assert settings.cognito_jwks_url == settings.cognito_issuer + '/.well-known/jwks.json'
"""
    result = subprocess.run(
        [str(api / ".venv/bin/python"), "-c", code],
        check=False,
        cwd=api,
        env={"PATH": os.defpath, **module.prepare_config(ready())},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
