"""The reviewed add-only plan cannot change existing Cognito or activate tools."""

import copy
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "provision-cimd-clients.py"
spec = importlib.util.spec_from_file_location("provision_cimd_clients", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Native:
    class Missing(Exception):
        pass

    def __init__(self, version=1, tier="ESSENTIALS"):
        self.version = version
        self.tier = tier
        self.resources = []
        self.clients = [{"ClientId": module.WEB_CLIENT, "ClientName": "pals-mini-web"}]
        self.branding = set()
        self.calls = []
        self.exceptions = SimpleNamespace(ResourceNotFoundException=self.Missing)

    def describe_user_pool_domain(self, **values):
        assert values == {"Domain": module.DOMAIN}
        return {
            "DomainDescription": {
                "UserPoolId": module.POOL,
                "Status": "ACTIVE",
                "ManagedLoginVersion": self.version,
            }
        }

    def describe_user_pool(self, **values):
        assert values == {"UserPoolId": module.POOL}
        return {"UserPool": {"Id": module.POOL, "UserPoolTier": self.tier}}

    def get_paginator(self, operation):
        def paginate(**values):
            expected_page_size = 60 if operation == "list_user_pool_clients" else 50
            assert values == {
                "UserPoolId": module.POOL,
                "PaginationConfig": {"PageSize": expected_page_size},
            }
            if operation == "list_user_pool_clients":
                return [{"UserPoolClients": self.clients}]
            assert operation == "list_resource_servers"
            return [{"ResourceServers": self.resources}]

        return SimpleNamespace(paginate=paginate)

    def describe_user_pool_client(self, **values):
        assert values["UserPoolId"] == module.POOL
        return {
            "UserPoolClient": next(
                x for x in self.clients if x["ClientId"] == values["ClientId"]
            )
        }

    def describe_managed_login_branding_by_client(self, **values):
        if values["ClientId"] not in self.branding:
            raise self.Missing()
        return {
            "ManagedLoginBranding": {
                "UserPoolId": module.POOL,
                "ManagedLoginBrandingId": "real-branding-id",
            }
        }

    def create_resource_server(self, **values):
        self.calls.append(("create_resource_server", values))
        self.resources.append(values)
        return {"ResourceServer": values}

    def create_user_pool_client(self, **values):
        self.calls.append(("create_user_pool_client", values))
        item = {k: v for k, v in values.items() if k != "GenerateSecret"}
        item["ClientId"] = "NativeClient" + str(len(self.clients))
        self.clients.append(item)
        return {"UserPoolClient": item}

    def create_managed_login_branding(self, **values):
        self.calls.append(("create_managed_login_branding", values))
        self.branding.add(values["ClientId"])
        return {"ManagedLoginBranding": {"ManagedLoginBrandingId": "real-branding-id"}}

    def close(self):
        pass


def requested(callback_id=None):
    return module.bindings(list(module.SCOPES), callback_id)


def test_default_plan_performs_no_mutations_and_never_fabricates_native_ids():
    native = Native()
    snapshot = module.inspect(native, requested())
    proposal = module.plan(snapshot, requested())
    assert native.calls == []
    assert [a["operation"] for a in proposal["actions"]] == [
        "create_resource_server",
        "create_user_pool_client",
    ]
    assert module.environment(snapshot, requested()) is None
    parameters = proposal["actions"][1]["parameters"]
    assert (
        parameters["UserPoolId"] == module.POOL
        and parameters["GenerateSecret"] is False
    )
    assert parameters["AllowedOAuthFlows"] == ["code"]
    assert (
        parameters["AccessTokenValidity"] == 900
        and parameters["RefreshTokenValidity"] == 86400
    )
    assert parameters["RefreshTokenRotation"] == {
        "Feature": "ENABLED",
        "RetryGracePeriodSeconds": 0,
    }
    assert parameters["CallbackURLs"] == [module.CLAUDE_CALLBACK]
    assert "ALLOW_REFRESH_TOKEN_AUTH" not in parameters["ExplicitAuthFlows"]


def test_lite_plan_reports_tier_and_apply_stops_before_first_addition():
    native = Native(tier="LITE")
    snapshot = module.inspect(native, requested())
    proposal = module.plan(snapshot, requested())
    assert proposal["pool_tier"] == "LITE" and proposal["apply_ready"] is False
    assert module.environment(snapshot, requested()) is None
    with pytest.raises(ValueError, match="ESSENTIALS or PLUS"):
        module.execute(native, proposal, requested(), create_branding=False)
    assert native.calls == [] and native.resources == [] and len(native.clients) == 1


@pytest.mark.parametrize("tier", [None, "", "UNKNOWN", "essentials", True])
def test_missing_unknown_or_defaulted_tier_is_rejected(tier):
    native = Native(tier=tier)
    with pytest.raises(ValueError, match="tier is missing or unknown"):
        module.inspect(native, requested())
    assert native.calls == []


@pytest.mark.parametrize("tier", ["LITE", None, "UNKNOWN"])
def test_apply_rechecks_live_tier_before_mutating_after_an_old_ready_plan(tier):
    native = Native()
    proposal = module.plan(module.inspect(native, requested()), requested())
    native.tier = tier
    with pytest.raises(ValueError, match="current pool tier"):
        module.execute(native, proposal, requested(), create_branding=False)
    assert native.calls == []


@pytest.mark.parametrize("tier", ["ESSENTIALS", "PLUS"])
def test_rotation_capable_tiers_remain_add_only(tier):
    native = Native(tier=tier)
    proposal = module.plan(module.inspect(native, requested()), requested())
    assert proposal["pool_tier"] == tier and proposal["apply_ready"] is True
    module.execute(native, proposal, requested(), create_branding=False)
    assert [name for name, _ in native.calls] == [
        "create_resource_server",
        "create_user_pool_client",
    ]


def patch_cli(monkeypatch, native):
    import boto3

    monkeypatch.setattr(
        module.sys, "argv", [str(SCRIPT), "--scopes", "account.read", "--apply"]
    )
    sts = SimpleNamespace(
        get_caller_identity=lambda: {"Account": module.ACCOUNT}, close=lambda: None
    )
    session = SimpleNamespace(
        client=lambda name, **kwargs: sts if name == "sts" else native
    )
    monkeypatch.setattr(boto3, "Session", lambda **kwargs: session)


def test_cli_explains_lite_limit_without_claiming_partial_success(monkeypatch, capsys):
    native = Native(tier="LITE")
    patch_cli(monkeypatch, native)
    assert module.main() == 2
    output = capsys.readouterr()
    assert output.out == ""
    error = json.loads(output.err)
    assert "ESSENTIALS or PLUS" in error["error"]
    assert error["attempted_additions"] == [] and error["completed_additions"] == []
    assert (
        error["partial_success_possible"] is False
        and error["pool_tier_changed"] is False
    )
    assert native.calls == []


def test_cli_reports_retained_resource_after_client_feature_rejection(
    monkeypatch, capsys
):
    class FeatureUnavailableInTierException(Exception):
        def __init__(self):
            super().__init__()
            self.response = {
                "Error": {
                    "Code": "FeatureUnavailableInTierException",
                    "Message": "private-response-do-not-print",
                }
            }

    class RejectedClient(Native):
        def create_user_pool_client(self, **values):
            self.calls.append(("create_user_pool_client", values))
            raise FeatureUnavailableInTierException()

    native = RejectedClient()
    patch_cli(monkeypatch, native)
    assert module.main() == 2
    output = capsys.readouterr()
    assert output.out == "" and "private-response-do-not-print" not in output.err
    error = json.loads(output.err)
    assert "ESSENTIALS or PLUS" in error["error"]
    assert error["completed_additions"] == ["create_resource_server"]
    assert error["attempted_additions"] == [
        "create_resource_server",
        "create_user_pool_client",
    ]
    assert (
        error["partial_success_possible"] is True
        and "read-only plan" in error["next_step"]
    )
    assert error["existing_resources_updated_or_deleted"] is False
    assert len(native.resources) == 1 and len(native.clients) == 1


def test_explicit_additions_are_idempotent_and_preserve_existing_web_client():
    native = Native()
    web = copy.deepcopy(native.clients[0])
    proposal = module.plan(module.inspect(native, requested()), requested())
    snapshot = module.execute(native, proposal, requested(), create_branding=False)
    assert native.clients[0] == web
    assert module.plan(snapshot, requested())["actions"] == []
    values = module.environment(snapshot, requested())
    assert (
        json.loads(values["PALS_EXTERNAL_CLIENTS"])[0]["client_id"] == "NativeClient1"
    )
    assert json.loads(values["PALS_CIMD_CLIENTS"])[0]["client_id"] == "NativeClient1"
    assert not any("ENABLED" in k or "COMPATIBILITY" in k for k in values)
    count = len(native.calls)
    module.execute(
        native, module.plan(snapshot, requested()), requested(), create_branding=False
    )
    assert len(native.calls) == count


def test_v2_branding_requires_flag_before_any_mutation_then_is_created_once():
    native = Native(version=2)
    proposal = module.plan(module.inspect(native, requested()), requested())
    with pytest.raises(ValueError, match="before any writes"):
        module.execute(native, proposal, requested(), create_branding=False)
    assert native.calls == []
    snapshot = module.execute(native, proposal, requested(), create_branding=True)
    assert [x[0] for x in native.calls] == [
        "create_resource_server",
        "create_user_pool_client",
        "create_managed_login_branding",
    ]
    assert module.environment(snapshot, requested()) is not None
    assert module.plan(snapshot, requested())["actions"] == []


@pytest.mark.parametrize(
    "field,value",
    [
        ("ClientSecret", "must-not-appear"),
        ("AllowedOAuthFlows", ["implicit"]),
        ("CallbackURLs", ["https://claude.ai/*"]),
        ("RefreshTokenRotation", None),
        ("AccessTokenValidity", 901),
        ("RefreshTokenValidity", 86401),
    ],
)
def test_conflicting_existing_client_aborts_instead_of_updating(field, value):
    native = Native()
    actual = module.client_parameters(requested()[0])
    actual.pop("GenerateSecret")
    actual.update(ClientId="ExistingNativeClient")
    actual[field] = value
    native.clients.append(actual)
    with pytest.raises(ValueError):
        module.inspect(native, requested())
    assert native.calls == []


def test_resource_scope_conflicts_duplicates_and_unknown_operations_are_rejected():
    native = Native()
    native.resources = [
        {"Identifier": module.RESOURCE, "Scopes": [{"ScopeName": "other"}]}
    ]
    with pytest.raises(ValueError, match="no update"):
        module.inspect(native, requested())
    native = Native()
    native.clients.extend(
        [
            {"ClientName": requested()[0]["name"], "ClientId": "One"},
            {"ClientName": requested()[0]["name"], "ClientId": "Two"},
        ]
    )
    with pytest.raises(ValueError, match="Duplicate"):
        module.inspect(native, requested())
    with pytest.raises(ValueError, match="add-only"):
        module.execute(
            native,
            {"actions": [{"operation": "update_user_pool_client"}]},
            requested(),
            create_branding=False,
        )
    assert native.calls == []


@pytest.mark.parametrize(
    "scopes,callback_id",
    [
        ([], None),
        (["unknown"], None),
        (["account.read", "account.read"], None),
        (["account.read"], ""),
        (["account.read"], "https://chatgpt.com/oauth/client.json"),
        (["account.read"], "../escape"),
    ],
)
def test_permissions_and_chatgpt_callback_id_are_never_guessed(scopes, callback_id):
    with pytest.raises(ValueError):
        module.bindings(scopes, callback_id)


def test_chatgpt_callback_is_added_only_for_supplied_exact_id_and_iam_is_readonly():
    assert len(requested()) == 1
    chatgpt = requested("ActualCallback_1")[1]
    assert chatgpt["callback"] == "https://chatgpt.com/connector/oauth/ActualCallback_1"
    assert (
        chatgpt["cimd_url"] == "https://chatgpt.com/oauth/ActualCallback_1/client.json"
    )
    statements = module.iam_policy()["Statement"]
    assert set(statements[0]["Action"]) == {
        "cognito-idp:DescribeUserPoolClient",
        "cognito-idp:DescribeManagedLoginBrandingByClient",
    }
    assert statements[0]["Resource"].endswith(":userpool/" + module.POOL)
    assert statements[1]["Resource"] == "*" and statements[1]["Action"] == [
        "cognito-idp:DescribeUserPoolDomain"
    ]
    assert all(
        s["Condition"]["StringEquals"]["aws:RequestedRegion"] == module.REGION
        for s in statements
    )


def test_generated_configuration_and_native_client_satisfy_actual_api_contracts():
    native = Native()
    bindings = requested()
    snapshot = module.execute(
        native,
        module.plan(module.inspect(native, bindings), bindings),
        bindings,
        create_branding=False,
    )
    api = SCRIPT.parents[1] / "pals-api"
    code = """
import json,sys
from app.core.external_tools_config import ExternalToolsSettings
from app.core.cimd_oauth_config import CimdOAuthSettings
from app.infrastructure.cimd_oauth_bootstrap import validate_native_client
external=ExternalToolsSettings(_env_file=None)
cimd=CimdOAuthSettings(_env_file=None)
assert not external.enabled and not external.host_compatibility_verified and not cimd.enabled
assert external.clients[0].client_id == cimd.clients[0].client_id
validate_native_client(json.load(sys.stdin),pool_id='ap-northeast-1_CnwrhavzI',
client_id=external.clients[0].client_id,callbacks=cimd.clients[0].redirect_uris,
scopes=[external.resource_url+'/'+s for s in cimd.clients[0].scopes],refresh_seconds=86400)
"""
    result = subprocess.run(
        [str(api / ".venv/bin/python"), "-c", code],
        input=json.dumps(native.clients[-1]),
        env={"PATH": os.defpath, **module.environment(snapshot, bindings)},
        cwd=api,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
