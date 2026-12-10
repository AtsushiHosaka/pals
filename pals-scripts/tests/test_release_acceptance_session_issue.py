"""Deterministic tests of the acceptance-session issuer with fake SDK clients.

No AWS, Cognito, network or real credential is used. These tests are NOT evidence about live Cognito.
"""
import base64
import contextlib
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("issuer", HERE / "release-acceptance-session-issue.py")
I = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(I)

ACCOUNT, POOL, CLIENT = "123456789012", "ap-northeast-1_Fixture", "fixtureclient1"
USER = "acceptance-bot@example.invalid"
SUB = "11111111-2222-3333-4444-555555555555"
ISSUER = f"https://cognito-idp.ap-northeast-1.amazonaws.com/{POOL}"
WORKLOAD_PROFILE = "fixture-acceptance-workload"
WORKLOAD_ARN = f"arn:aws:sts::{ACCOUNT}:assumed-role/FixtureAcceptanceIssuer/fixture-release"
WORKLOAD_ARGS = ["--aws-profile", WORKLOAD_PROFILE, "--expected-caller-arn", WORKLOAD_ARN]


def jwt(payload):
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    return "e30." + body + ".c2ln"


class UserNotFoundException(Exception):
    pass


class Idp:
    def __init__(self):
        self.calls, self.passwords = [], []
        self.client = {"UserPoolId": POOL, "ClientId": CLIENT,
                       "ExplicitAuthFlows": ["ALLOW_USER_PASSWORD_AUTH", "ALLOW_USER_SRP_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"]}
        self.user = {"UserStatus": "CONFIRMED", "Enabled": False, "UserAttributes": [
            {"Name": "email", "Value": USER}, {"Name": "sub", "Value": SUB}]}
        self.groups, self.fail = [], set()

    def describe_user_pool_client(self, **kw):
        return {"UserPoolClient": self.client}

    def admin_get_user(self, **kw):
        self.calls.append("get")
        if self.user is None:
            raise UserNotFoundException()
        return self.user

    def admin_list_groups_for_user(self, **kw):
        return {"Groups": self.groups}

    def admin_enable_user(self, **kw):
        self.calls.append("enable")

    def admin_disable_user(self, **kw):
        self.calls.append("disable")
        if "disable" in self.fail:
            raise RuntimeError("x")
        self.user["Enabled"] = False

    def admin_set_user_password(self, **kw):
        assert kw["Permanent"] is True
        self.calls.append("set_password")
        self.passwords.append(kw["Password"])
        if "set_password" in self.fail or ("rotate" in self.fail and len(self.passwords) > 1):
            raise RuntimeError("x")
        self.user["UserStatus"] = "CONFIRMED"

    def admin_user_global_sign_out(self, **kw):
        self.calls.append("sign_out")

    def admin_create_user(self, **kw):
        self.calls.append("create")
        self.created = kw
        attributes = [*kw["UserAttributes"], {"Name": "sub", "Value": SUB}]
        self.user = {"UserStatus": "FORCE_CHANGE_PASSWORD", "Enabled": True, "UserAttributes": attributes}
        return {"User": {"Attributes": attributes}}


class Public:
    def __init__(self, idp, **over):
        self.idp, self.over, self.logins = idp, over, []

    def initiate_auth(self, **kw):
        assert kw["AuthFlow"] == "USER_PASSWORD_AUTH"
        self.logins.append(kw["AuthParameters"]["PASSWORD"])
        if self.over.get("fail"):
            raise RuntimeError("secret " + kw["AuthParameters"]["PASSWORD"])
        if self.over.get("challenge"):
            return {"ChallengeName": "SMS_MFA"}
        now = int(time.time())
        claims = {"iss": ISSUER, "sub": self.over.get("sub", SUB), "exp": now + self.over.get("ttl", 3600)}
        return {"AuthenticationResult": {
            "AccessToken": jwt({**claims, "token_use": "access", "client_id": CLIENT, **self.over.get("access", {})}),
            "IdToken": jwt({**claims, "token_use": "id", "aud": CLIENT}),
            "RefreshToken": "REFRESH-FIXTURE-NOT-A-CREDENTIAL-0123456789"}}


class Aws:
    def __init__(self, idp=None, **over):
        self.idp = idp or Idp()
        self.public = Public(self.idp, **over)
        self.account = ACCOUNT
        self.arn = None

        class Sts:
            def get_caller_identity(s):
                return {"Account": self.account, "Arn": self.arn}
        self.sts = Sts()


ARGS = ["--account-id", ACCOUNT, "--user-pool-id", POOL, "--client-id", CLIENT, "--username", USER]


class IssuerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.chmod(self.tmp, 0o700)
        self.out = os.path.join(self.tmp, "acceptance-session.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cli(self, command, aws, extra=()):
        out = io.StringIO()
        status = I.main([command, *ARGS, *extra], out, aws_factory=lambda: aws)
        return status, out.getvalue()

    def test_issue_writes_the_gate_format_and_rotates_the_password(self):
        aws = Aws()
        status, printed = self.run_cli("issue", aws, ["--out", self.out])
        self.assertEqual(status, 0, printed)
        self.assertEqual(json.loads(printed)["refresh_tokens"], 1)
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)
        doc = json.loads(Path(self.out).read_bytes())
        self.assertEqual(doc["schema_version"], "pals.acceptance-session.v1")
        self.assertEqual(doc["origin"], "https://palschat.site")
        prefix = f"CognitoIdentityServiceProvider.{CLIENT}"
        self.assertEqual(sorted(doc["session_storage"]), sorted(
            f"{prefix}.{k}" for k in ("LastAuthUser", f"{USER}.idToken", f"{USER}.accessToken", f"{USER}.refreshToken", f"{USER}.clockDrift")))
        # enable -> set -> (login) -> set again; the login password is no longer the current one
        self.assertEqual(aws.idp.calls, ["get", "enable", "set_password", "set_password"])
        self.assertEqual(len(aws.idp.passwords), 2)
        self.assertNotEqual(aws.idp.passwords[0], aws.idp.passwords[1])
        self.assertEqual(aws.public.logins, [aws.idp.passwords[0]])
        # nothing secret is printed
        raw = Path(self.out).read_text()
        for secret in (*aws.idp.passwords, *[v for v in doc["session_storage"].values() if len(v) > 20]):
            self.assertNotIn(secret, printed)
        self.assertNotIn(aws.idp.passwords[0], raw)

    def test_the_file_satisfies_the_real_consumers(self):
        aws = Aws()
        aws.arn = WORKLOAD_ARN
        status, printed = self.run_cli("issue", aws, [*WORKLOAD_ARGS, "--out", self.out])
        self.assertEqual(status, 0, printed)
        # (1) the gate's session_facts rules (pals-infra release_gate_collect.py)
        storage = json.loads(Path(self.out).read_bytes())["session_storage"]
        refresh = [k for k in storage if k.endswith(".refreshToken")]
        self.assertTrue(len(refresh) == 1 and storage[refresh[0]])
        self.assertEqual(refresh[0].split(".")[1], CLIENT)
        self.assertEqual(sum(k.endswith((".accessToken", ".idToken")) for k in storage), 2)
        # (2) the acceptance browser's seed descriptor (pals-scripts release-post-request-browser.cjs)
        node = shutil.which("node")
        self.assertIsNotNone(node, "node is required: a skipped consumer check is not evidence")
        authority = {"region": I.REGION, "account_id": ACCOUNT}
        workload = {**authority, "profile": WORKLOAD_PROFILE, "expected_caller_arn": WORKLOAD_ARN,
                    "refresh_broker_arn": f"arn:aws:lambda:ap-northeast-1:{ACCOUNT}:function:pals-release-cognito-refresh-policy:2"}
        script = """
const assert = require("node:assert/strict");
const { refreshDescriptor } = require(process.argv[1]);
const session = JSON.parse(require("node:fs").readFileSync(process.argv[2], "utf8"));
const [legacy, workload, client_id, user_pool_id] = JSON.parse(process.argv[3]);
for (const refresh_policy of [legacy, workload]) {
  const descriptor = refreshDescriptor({
    auth_origin: "https://cognito-idp.ap-northeast-1.amazonaws.com",
    refresh_policy,
  }, session);
  assert.deepEqual(descriptor.public, { ...refresh_policy, client_id, user_pool_id });
  assert.ok(descriptor.refresh);
}
"""
        result = subprocess.run(
            [node, "-e", script, str(HERE / "release-post-request-browser.cjs"), self.out,
             json.dumps([authority, workload, CLIENT, POOL])],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_refusals_write_nothing(self):
        def refused(mutate, code, **over):
            aws = Aws(**over)
            mutate(aws)
            status, printed = self.run_cli("issue", aws, ["--out", self.out])
            self.assertEqual((status, json.loads(printed).get("code")), (2, code), printed)
            self.assertFalse(os.path.lexists(self.out))
            return aws
        refused(lambda a: setattr(a, "account", "999999999999"), "caller_account_mismatch")
        refused(lambda a: a.idp.client.update(ClientSecret="x"), "client_secret_present")
        refused(lambda a: a.idp.client.update(RefreshTokenRotation={"Feature": "ENABLED"}), "refresh_rotation_not_disabled")
        refused(lambda a: a.idp.client.update(ExplicitAuthFlows=["ALLOW_REFRESH_TOKEN_AUTH"]), "password_auth_flow_unavailable")
        refused(lambda a: a.idp.client.update(ExplicitAuthFlows=["ALLOW_USER_PASSWORD_AUTH"]), "refresh_auth_flow_unavailable")
        refused(lambda a: setattr(a.idp, "user", None), "user_missing")
        refused(lambda a: a.idp.user.update(UserStatus="FORCE_CHANGE_PASSWORD"), "user_not_confirmed")
        refused(lambda a: a.idp.user.update(UserMFASettingList=["SMS_MFA"]), "user_has_mfa")
        refused(lambda a: setattr(a.idp, "groups", [{"GroupName": "admin"}]), "user_is_grouped")
        refused(lambda a: a.idp.user.update(UserAttributes=[{"Name": "email", "Value": "other@example.invalid"}, {"Name": "sub", "Value": SUB}]),
                "user_email_mismatch")
        refused(lambda a: None, "login_challenge", challenge=True)
        refused(lambda a: None, "token_claims_mismatch", sub="other-sub")
        refused(lambda a: None, "token_claims_mismatch", access={"cognito:groups": ["admin"]})
        refused(lambda a: None, "token_too_short_lived", ttl=60)

    def test_a_failed_login_still_invalidates_the_password_and_does_not_leak_it(self):
        aws = Aws(fail=True)
        status, printed = self.run_cli("issue", aws, ["--out", self.out])
        self.assertEqual((status, json.loads(printed)["code"]), (2, "login_failed"))
        self.assertEqual(len(aws.idp.passwords), 2)
        self.assertNotIn(aws.idp.passwords[0], printed)
        self.assertFalse(os.path.lexists(self.out))

    def test_a_failed_rotation_fails_closed_without_a_file(self):
        idp = Idp()
        idp.fail = {"rotate"}
        status, printed = self.run_cli("issue", Aws(idp), ["--out", self.out])
        self.assertEqual((status, json.loads(printed)["code"]), (2, "password_rotation_failed"))
        self.assertFalse(os.path.lexists(self.out))

    def test_output_location_is_checked(self):
        os.chmod(self.tmp, 0o755)
        self.assertEqual(json.loads(self.run_cli("issue", Aws(), ["--out", self.out])[1])["code"], "output_directory_unsafe")
        os.chmod(self.tmp, 0o700)
        Path(self.out).write_text("x")
        self.assertEqual(json.loads(self.run_cli("issue", Aws(), ["--out", self.out])[1])["code"], "output_exists")
        self.assertEqual(json.loads(self.run_cli("issue", Aws(), ["--out", "relative.json"])[1])["code"], "output_directory_unsafe")

    def test_check_is_read_only(self):
        aws = Aws()
        status, printed = self.run_cli("check", aws)
        self.assertEqual(status, 0)
        self.assertEqual(aws.idp.calls, ["get"])
        self.assertEqual(aws.idp.passwords, [])

    def test_sdk_uses_the_selected_named_profile(self):
        for kwargs, expected in (({}, I.PROFILE), ({"profile_name": WORKLOAD_PROFILE}, WORKLOAD_PROFILE)):
            with self.subTest(profile=expected):
                session_factory = Mock()
                I.Aws(session_factory, Mock(), object(), **kwargs)
                session_factory.assert_called_once_with(profile_name=expected, region_name=I.REGION)

    def test_workload_can_issue_only_on_the_selected_profile_and_role(self):
        aws = Aws()
        aws.arn = WORKLOAD_ARN
        out = io.StringIO()
        with patch.object(I, "Aws", return_value=aws) as adapter:
            status = I.main(["issue", *ARGS, *WORKLOAD_ARGS, "--out", self.out], out)
        adapter.assert_called_once_with(profile_name=WORKLOAD_PROFILE)
        self.assertEqual((status, json.loads(out.getvalue())["status"]), (0, "issued"))
        self.assertNotIn(WORKLOAD_ARN, out.getvalue())
        self.assertNotIn(WORKLOAD_PROFILE, out.getvalue())

    def test_workload_refuses_missing_or_invalid_expected_role_before_aws(self):
        for extra in (
            ["--aws-profile", WORKLOAD_PROFILE],
            ["--aws-profile", "invalid profile", "--expected-caller-arn", WORKLOAD_ARN],
            ["--aws-profile", WORKLOAD_PROFILE, "--expected-caller-arn", f"arn:aws:iam::{ACCOUNT}:role/Fixture"],
            ["--aws-profile", WORKLOAD_PROFILE, "--expected-caller-arn", WORKLOAD_ARN.replace(ACCOUNT, "999999999999")],
            ["--aws-profile", WORKLOAD_PROFILE, "--expected-caller-arn", WORKLOAD_ARN.rsplit("/", 1)[0] + "/*"],
        ):
            with self.subTest(extra=extra), patch.object(I, "Aws") as adapter:
                out = io.StringIO()
                self.assertEqual(I.main(["check", *ARGS, *extra], out), 2)
                self.assertEqual(json.loads(out.getvalue())["code"], "invalid_arguments")
                adapter.assert_not_called()

    def test_every_workload_command_refuses_identity_mismatch_before_cognito(self):
        identities = (
            ("999999999999", WORKLOAD_ARN, "caller_account_mismatch"),
            (ACCOUNT, None, "caller_arn_mismatch"),
            (ACCOUNT, WORKLOAD_ARN.replace("FixtureAcceptanceIssuer", "OtherRole"), "caller_arn_mismatch"),
            (ACCOUNT, WORKLOAD_ARN.replace("/fixture-release", "/other-session"), "caller_arn_mismatch"),
        )
        for command in ("check", "issue", "revoke", "provision"):
            for account, arn, code in identities:
                with self.subTest(command=command, code=code, arn=arn):
                    aws = Aws()
                    aws.account, aws.arn = account, arn
                    aws.idp = Mock(spec=Idp)
                    extra = {"issue": ["--out", self.out], "provision": ["--apply"]}.get(command, [])
                    status, printed = self.run_cli(command, aws, [*WORKLOAD_ARGS, *extra])
                    self.assertEqual((status, json.loads(printed)["code"]), (2, code))
                    self.assertNotIn(WORKLOAD_ARN, printed)
                    self.assertEqual(aws.idp.mock_calls, [])
                    self.assertFalse(os.path.lexists(self.out))

    def test_revoke_signs_out_rotates_and_disables_even_if_a_step_fails(self):
        aws = Aws()
        status, _ = self.run_cli("revoke", aws)
        self.assertEqual((status, aws.idp.calls), (0, ["sign_out", "set_password", "disable"]))
        idp = Idp()
        idp.fail = {"disable"}
        status, printed = self.run_cli("revoke", Aws(idp))
        self.assertEqual((status, json.loads(printed)["code"]), (2, "revoke_incomplete"))
        self.assertEqual(idp.calls, ["sign_out", "set_password", "disable"])

    def test_provision_is_a_dry_run_unless_applied_and_never_emails(self):
        idp = Idp()
        idp.user = None
        status, printed = self.run_cli("provision", Aws(idp))
        self.assertEqual((status, json.loads(printed)["status"], idp.calls), (0, "dry_run", ["get"]))
        status, printed = self.run_cli("provision", Aws(idp), ["--apply"])
        self.assertEqual((status, idp.calls[2:]), (0, ["create", "set_password", "disable", "get"]))
        self.assertEqual(json.loads(printed), {"status": "provisioned", "enabled": False, "subject": SUB})
        self.assertEqual(idp.created["MessageAction"], "SUPPRESS")
        self.assertNotEqual(idp.created["TemporaryPassword"], idp.passwords[0])
        self.assertIn({"Name": "email_verified", "Value": "true"}, idp.created["UserAttributes"])
        self.assertNotIn(idp.created["TemporaryPassword"], printed)
        self.assertEqual(self.run_cli("provision", Aws(Idp()), ["--apply"])[1].count("user_exists"), 1)

    def test_provision_leaves_an_existing_unconfirmed_user_untouched(self):
        idp = Idp()
        idp.user["UserStatus"] = "FORCE_CHANGE_PASSWORD"
        status, printed = self.run_cli("provision", Aws(idp), ["--apply"])
        self.assertEqual((status, json.loads(printed)["code"], idp.calls), (2, "user_exists", ["get"]))

    def test_provision_disables_its_new_subject_even_if_setting_the_password_fails(self):
        idp = Idp()
        idp.user = None
        idp.fail = {"set_password"}
        status, printed = self.run_cli("provision", Aws(idp), ["--apply"])
        self.assertEqual((status, json.loads(printed)["code"]), (2, "provision_failed"))
        self.assertEqual(idp.calls[-2:], ["disable", "get"])
        self.assertIs(idp.user["Enabled"], False)

    def test_provision_surfaces_unverified_cleanup(self):
        idp = Idp()
        idp.user = None
        idp.fail = {"disable"}
        status, printed = self.run_cli("provision", Aws(idp), ["--apply"])
        self.assertEqual((status, json.loads(printed)["code"]), (2, "provision_cleanup_unverified"))

    def test_bad_arguments_and_unexpected_errors_are_fixed_codes(self):
        out = io.StringIO()
        self.assertEqual(I.main(["issue", "--account-id", "1"], out, aws_factory=lambda: Aws()), 2)
        self.assertEqual(json.loads(out.getvalue())["code"], "invalid_arguments")

        out, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(errors):
            self.assertEqual(I.main(["check", *ARGS, "unexpected-sensitive-input"], out), 2)
        self.assertEqual(json.loads(out.getvalue()), {"status": "refused", "code": "invalid_arguments"})
        self.assertEqual(errors.getvalue(), "")

        def boom():
            raise RuntimeError("secret detail")
        out = io.StringIO()
        self.assertEqual(I.main(["check", *ARGS], out, aws_factory=boom), 2)
        self.assertNotIn("secret", out.getvalue())

    def test_password_shape(self):
        for _ in range(50):
            p = I.new_password()
            self.assertTrue(len(p) == 48 and any(c.islower() for c in p) and any(c.isupper() for c in p) and any(c.isdigit() for c in p) and any(c in I.SYMBOLS for c in p))


class BrokerTests(unittest.TestCase):
    ARN = f"arn:aws:lambda:ap-northeast-1:{ACCOUNT}:function:fixture-issuer:3"
    BINDING = dict(account_id=ACCOUNT, user_pool_id=POOL, client_id=CLIENT, username=USER, broker_expected_sub=SUB)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "session.json"
        self.environs = {"PALS_ISSUER_" + key.upper(): value for key, value in self.BINDING.items()}
        self.environs["PALS_ISSUER_SERIALIZATION_MODE"] = "reserved"
        self.context = SimpleNamespace(invoked_function_arn=self.ARN, function_version="3")
        self.handler_aws = Aws()
        self.handler_aws.idp = Mock(wraps=self.handler_aws.idp, spec=Idp)
        self.handler_factory = Mock(return_value=self.handler_aws)
        self.client = Mock()
        self.client.sts.get_caller_identity.return_value = {"Account": ACCOUNT, "Arn": WORKLOAD_ARN}
        self.client.function.invoke.side_effect = self.invoke
        self.direct_factory = Mock(side_effect=AssertionError("Cognito client on invoking caller"))

    def use_lease(self):
        self.environs.update(PALS_ISSUER_SERIALIZATION_MODE="lease", PALS_ISSUER_LEASE_TABLE=I.LEASE_TABLE)
        self.context.aws_request_id = "12345678-1234-1234-1234-123456789012"
        self.context.get_remaining_time_in_millis = lambda: 89_501
        self.handler_aws.lease_store = Mock()
        return self.handler_aws.lease_store

    def event(self, action):
        return {"version": 1, "action": action, "binding_sha256": I.binding_sha256(SimpleNamespace(**self.BINDING))}

    def run_handler(self, event):
        return I.broker_handler(event, self.context, environ=self.environs, aws_factory=self.handler_factory)

    def invoke(self, **kwargs):
        self.assertEqual(set(kwargs), {"FunctionName", "InvocationType", "Payload"})
        self.assertEqual((kwargs["FunctionName"], kwargs["InvocationType"]), (self.ARN, "RequestResponse"))
        request = json.loads(kwargs["Payload"])
        self.assertEqual(request, self.event(request["action"]))
        reply = self.run_handler(request)
        return {"StatusCode": 200, "ExecutedVersion": "3", "Payload": io.BytesIO(json.dumps(reply).encode())}

    def run_cli(self, command, *, arn=None, sub=SUB, caller=WORKLOAD_ARGS):
        args = [command, *ARGS, *caller, "--broker-function-arn", arn or self.ARN, "--broker-expected-sub", sub]
        if command == "issue":
            args.extend(["--out", str(self.path)])
        out = io.StringIO()
        status = I.main(args, out, aws_factory=self.direct_factory, broker_factory=lambda profile: self.client)
        self.direct_factory.assert_not_called()
        return status, json.loads(out.getvalue())

    def test_round_trip_uses_only_fixed_subject_and_private_output(self):
        self.assertEqual(self.run_cli("check"), (0, {"status": "ready", "user_enabled": False}))
        status, reply = self.run_cli("issue")
        self.assertEqual((status, reply.get("status")), (0, "issued"))
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(reply["sha256"], I.hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertNotIn("REFRESH-FIXTURE", json.dumps(reply))
        self.assertEqual(self.run_cli("revoke"), (0, {"status": "revoked"}))
        calls = [call for call in self.handler_aws.idp.mock_calls if call.kwargs.get("Username")]
        self.assertEqual({call.kwargs['Username'] for call in calls}, {SUB})
        self.handler_aws.idp.admin_enable_user.assert_called_once_with(UserPoolId=POOL, Username=SUB)
        self.handler_aws.idp.admin_disable_user.assert_called_once_with(UserPoolId=POOL, Username=SUB)

    def test_lease_wraps_mutations_with_fixed_deadline_and_owner_bound_release(self):
        store = self.use_lease()
        self.assertEqual(self.run_handler(self.event("check"))["status"], "ready")
        self.assertEqual(store.mock_calls, [])
        ordered = Mock()
        with patch.object(I, "user_state", wraps=I.user_state) as state:
            ordered.attach_mock(store.put_item, "acquire")
            ordered.attach_mock(state, "subject_read")
            ordered.attach_mock(self.handler_aws.idp.admin_disable_user, "disable")
            ordered.attach_mock(store.delete_item, "release")
            result = I.broker_handler(self.event("revoke"), self.context, environ=self.environs,
                                      aws_factory=self.handler_factory, clock=lambda: 1234)
        self.assertEqual(result, {"status": "revoked"})
        self.assertEqual([call[0] for call in ordered.mock_calls], ["acquire", "subject_read", "disable", "release"])
        condition = store.put_item.call_args.kwargs
        self.assertEqual(condition["ConditionExpression"], "attribute_not_exists(lock_id) OR expires_at <= :now")
        self.assertEqual(condition["Item"], {"lock_id": {"S": I.LEASE_ID}, "owner": {"S": self.context.aws_request_id},
                                              "expires_at": {"N": "1354"}})
        store.delete_item.assert_called_once_with(
            TableName=I.LEASE_TABLE, Key={"lock_id": {"S": I.LEASE_ID}}, ConditionExpression="#owner = :owner",
            ExpressionAttributeNames={"#owner": "owner"}, ExpressionAttributeValues={":owner": {"S": self.context.aws_request_id}},
        )

    def test_busy_or_unreachable_lease_never_reaches_cognito_mutation(self):
        store = self.use_lease()
        conflict = RuntimeError("sensitive detail")
        conflict.response = {"Error": {"Code": "ConditionalCheckFailedException"}}
        for error, code in ((conflict, "issuer_busy"), (TimeoutError(), "issuer_lease_unavailable")):
            with self.subTest(code=code):
                store.put_item.side_effect = error
                self.assertEqual(self.run_handler(self.event("issue")), {"status": "refused", "code": code})
        self.handler_aws.idp.admin_get_user.assert_not_called()
        self.handler_aws.idp.admin_enable_user.assert_not_called()
        store.delete_item.assert_not_called()

    def test_failed_cognito_mutation_still_releases_the_lease(self):
        store = self.use_lease()
        self.handler_aws.public.over["fail"] = True
        self.assertEqual(self.run_handler(self.event("issue"))["code"], "login_failed")
        store.delete_item.assert_called_once()

    def test_missing_or_unapproved_serialization_refuses_the_version(self):
        self.use_lease()
        for mode, table in ((None, None), ("lease", "unapproved-table"), ("reserved", I.LEASE_TABLE)):
            with self.subTest(mode=mode, table=table):
                self.environs.update(PALS_ISSUER_SERIALIZATION_MODE=mode, PALS_ISSUER_LEASE_TABLE=table)
                self.assertEqual(self.run_handler(self.event("revoke"))["code"], "issuer_serialization_invalid")
        self.handler_aws.idp.admin_disable_user.assert_not_called()

    def test_wrong_target_version_or_action_is_refused_before_aws(self):
        for payload in ({**self.event("issue"), "username": "other@example.invalid"}, self.event("provision")):
            self.assertEqual(self.run_handler(payload), {"status": "refused", "code": "invalid_arguments"})
        self.assertEqual(self.run_handler({**self.event("revoke"), "binding_sha256": "1" * 64})["code"],
                         "broker_binding_mismatch")
        self.context.function_version = "2"
        self.assertEqual(self.run_handler(self.event("revoke"))["code"], "broker_binding_mismatch")
        self.handler_factory.assert_not_called()

    def test_group_mfa_and_changed_subject_block_all_mutation(self):
        idp = self.handler_aws.idp
        user = idp.admin_get_user.return_value = Idp().user
        user["UserAttributes"][1]["Value"] = "another-subject"
        self.assertEqual(self.run_handler(self.event("issue"))["code"], "user_subject_mismatch")
        user["UserAttributes"][1]["Value"] = SUB
        user["PreferredMfaSetting"] = "SMS_MFA"
        self.assertEqual(self.run_handler(self.event("revoke"))["code"], "user_has_mfa")
        del user["PreferredMfaSetting"]
        idp.admin_list_groups_for_user.return_value = {"Groups": [{"GroupName": "admin"}]}
        self.assertEqual(self.run_handler(self.event("issue"))["code"], "user_is_grouped")
        idp.admin_enable_user.assert_not_called()
        idp.admin_set_user_password.assert_not_called()
        idp.admin_disable_user.assert_not_called()

    def test_failed_issue_revokes_and_active_subject_is_not_reissued(self):
        self.handler_aws.public.over["fail"] = True
        self.assertEqual(self.run_cli("issue"), (2, {"status": "refused", "code": "login_failed"}))
        idp = self.handler_aws.idp
        idp.admin_user_global_sign_out.assert_called_once_with(UserPoolId=POOL, Username=SUB)
        idp.admin_disable_user.assert_called_once_with(UserPoolId=POOL, Username=SUB)
        idp.admin_get_user.return_value = {**Idp().user, "Enabled": True}
        self.assertEqual(self.run_cli("issue"), (2, {"status": "refused", "code": "user_already_enabled"}))
        idp.admin_enable_user.assert_called_once()
        self.assertFalse(self.path.exists())

    def test_caller_alias_and_wrong_executed_version_fail_closed(self):
        self.assertEqual(self.run_cli("check", arn=self.ARN.rsplit(":", 1)[0])[1]["code"], "invalid_arguments")
        self.assertEqual(self.run_cli("check", arn=self.ARN[:-1] + "$LATEST")[1]["code"], "invalid_arguments")
        self.assertEqual(self.run_cli("check", caller=[])[1]["code"], "invalid_arguments")
        self.client.sts.get_caller_identity.return_value["Arn"] = WORKLOAD_ARN + "-wrong"
        self.assertEqual(self.run_cli("issue")[1]["code"], "caller_arn_mismatch")
        self.client.function.invoke.assert_not_called()
        self.client.sts.get_caller_identity.return_value["Arn"] = WORKLOAD_ARN
        self.client.function.invoke.side_effect = None
        self.client.function.invoke.return_value = {"StatusCode": 200, "ExecutedVersion": "4", "Payload": io.BytesIO(b"{}")}
        self.assertEqual(self.run_cli("issue")[1]["code"], "broker_response_invalid")
        self.client.function.invoke.assert_called_once()
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
