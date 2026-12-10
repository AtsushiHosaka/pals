"use strict";
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { Readable } = require("node:stream");
const { test } = require("node:test");
const probe = require("../release-billing-preflight-browser.cjs");

const WEB = "https://palschat.site", PAGE = WEB + "/projects", API = "https://api.palschat.site";
const BILLING = API + "/v1/billing/summary";
const sub = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";
const fixture = {
  schema_version: "pals.release-billing-browser-preflight.v1",
  client_id: "fixtureClient", user_pool_id: "ap-northeast-1_fixture", web_root: "/fixture/root",
  session_path: "/fixture/session.json", timeout_ms: 5000,
  expected_subject_sha256: crypto.createHash("sha256").update(sub).digest("hex"),
  expected_manifest_sha256: "a".repeat(64),
};
const iss = `https://cognito-idp.ap-northeast-1.amazonaws.com/${fixture.user_pool_id}`;
const first = `CognitoIdentityServiceProvider.${fixture.client_id}.`;
const second = first + "test@example.test.";
const now = Math.floor(Date.now() / 1000);
const jwt = claims => "aaaa." + Buffer.from(JSON.stringify(claims)).toString("base64url") + ".cccc";
const access = { sub, iss, token_use: "access", client_id: fixture.client_id, exp: now + 400 };
const seed = {
  origin: WEB,
  schema_version: "pals.acceptance-session.v1",
  session_storage: {
    [first + "LastAuthUser"]: "test@example.test",
    [second + "accessToken"]: jwt(access),
    [second + "idToken"]: jwt({ sub, iss, token_use: "id", aud: fixture.client_id, exp: now + 400 }),
    [second + "refreshToken"]: "not-for-browser-storage",
    [second + "clockDrift"]: "0",
  },
};
const bearer = "Bearer " + seed.session_storage[second + "accessToken"];
const summary = {
  schema_version: "pals.billing-summary.v2", billing_product_id: "free", billing_source: "free",
  entitlement_state: "active", usage_unit: "requests", plan: "free", free_used: 1, free_limit: 3,
  period_end: null, price: null, pro_limit: null, pro_used: null, token_usage: null,
};
const knownHeaders = { "content-type": "application/json", "access-control-allow-origin": WEB,
  "x-pals-release-manifest-sha256": fixture.expected_manifest_sha256 };

test("fresh exact issued session is scoped by subject, pool and app client; the refresh credential never enters Chromium", () => {
  probe.validateInput(fixture);
  assert.throws(() => probe.validateInput({ ...fixture, api_origin: "https://not-allowed.test" }), /invalid_preflight_scope/);
  const ready = probe.dedicatedSeed(fixture, seed, now);
  assert.equal(ready.bearer, bearer);
  assert.equal(ready.entries.length, 4);
  assert.doesNotMatch(JSON.stringify(ready.entries), /refreshToken|not-for-browser-storage/);
  for (const claims of [{ sub: "bbbbbbbb-bbbb-cccc-dddd-eeeeeeeeeeee" }, { client_id: "wrong" },
    { exp: now + 179 }, { iss: iss + "wrong" }, { "cognito:groups": ["administrators"] }]) {
    const bad = { ...seed, session_storage: { ...seed.session_storage, [second + "accessToken"]: jwt({ ...access, ...claims }) } };
    assert.throws(() => probe.dedicatedSeed(fixture, bad, now), /dedicated_session_mismatch/);
  }
});

test("routing permits only native project-page billing reads and Web assets", () => {
  const state = { sent: false, wrongBearer: false };
  const request = (url, method, headers, frame = PAGE) => ({
    url: () => url, method: () => method, headers: () => headers ?? {}, frame: () => ({ url: () => frame }),
  });
  assert.equal(probe.allowedRequest(request(PAGE, "GET"), bearer, state), true);
  assert.equal(probe.allowedRequest(request(WEB + "/_next/static/chunks/app.js", "GET"), bearer, state), true);
  assert.equal(probe.allowedRequest(request(BILLING, "OPTIONS"), bearer, state), true);
  assert.equal(probe.allowedRequest(request(BILLING, "OPTIONS", { authorization: bearer }), bearer, state), false);
  assert.equal(probe.allowedRequest(request(BILLING, "GET", { authorization: bearer }, WEB + "/"), bearer, state), false);
  for (const [url, method] of [[API + "/v1/chats", "POST"], [API + "/v1/billing/token-quotes", "POST"],
    [WEB + "/cdn-cgi/rum", "POST"], ["https://cognito-idp.ap-northeast-1.amazonaws.com/", "POST"],
    ["https://not-allowed.test", "GET"], [BILLING + "?extra=1", "GET"]]) {
    assert.equal(probe.allowedRequest(request(url, method, { authorization: bearer }), bearer, state), false, url);
  }
  assert.equal(probe.allowedRequest(request(BILLING, "GET", { authorization: "Bearer other" }), bearer, state), false);
  assert.equal(state.wrongBearer, true);
  assert.equal(probe.allowedRequest(request(BILLING, "GET", { authorization: bearer }), bearer, state), true);
  assert.equal(probe.allowedRequest(request(BILLING, "GET", { authorization: bearer }), bearer, state), false);
});

test("redacted observations differentiate edge challenge, API denial, release mismatch, CORS and unavailable quota", () => {
  const inspect = (status, headers, body) =>
    probe.summarizeBilling(probe.initialReport(), status, headers, body, fixture.expected_manifest_sha256);
  for (const [body, code] of [[summary, "active_free_quota_observed"], [{ ...summary, free_used: 3 }, "free_quota_exhausted"],
    [{ ...summary, billing_product_id: "pro" }, "free_entitlement_unverified"],
    [{ ...summary, free_used: -1 }, "free_entitlement_unverified"]]) {
    assert.equal(inspect(200, knownHeaders, body).code, code);
  }
  assert.equal(inspect(200, { ...knownHeaders, "x-pals-release-manifest-sha256": "b".repeat(64) }, summary).code,
    "deployed_manifest_unverified");
  assert.equal(inspect(200, { ...knownHeaders, "access-control-allow-origin": "https://other.test" }, summary).code,
    "browser_cors_unverified");
  const edge = inspect(403, { "cf-ray": "private-ray-value", "cf-mitigated": "challenge", "content-type": "text/html" }, null);
  assert.equal(edge.edge_challenge, true);
  assert.equal(edge.edge_header_present, true);
  assert.equal(edge.manifest, "absent");
  assert.equal(edge.app_error, null);
  assert.equal(edge.code, "billing_http_denied");
  const app = inspect(401, knownHeaders, { error: { code: "auth_token_invalid", message: "private-error-message" } });
  assert.equal(app.app_error, "auth_token_invalid");
  assert.equal(app.manifest, "matches");
  assert.doesNotMatch(JSON.stringify([app, edge]), /private|minna@example|test@example|[a-f0-9]{64}/);
  assert.equal(inspect(403, knownHeaders, { error: { code: "private secret" } }).app_error, "unrecognized");
});

test("invalid CLI input returns a fixed redacted code", async () => {
  const value = await probe.main(Readable.from([Buffer.from('{"session_path":"unsafe-data"}')]));
  assert.equal(value.code, "invalid_preflight_scope");
  assert.doesNotMatch(JSON.stringify(value), /unsafe-data/);
});

test("standalone launcher discards inherited Node hooks and debug settings", () => {
  const result = spawnSync(path.join(__dirname, "../release-billing-preflight-browser.sh"), {
    input: "{}", encoding: "utf8",
    env: { ...process.env, NODE_OPTIONS: "--require=/no-such-credential-hook.cjs", DEBUG: "pw:*" },
  });
  assert.equal(result.status, 1);
  assert.equal(JSON.parse(result.stdout).code, "invalid_preflight_scope");
  assert.equal(result.stderr, "");
});

// This opt-in local Chromium harness intercepts every allowed request and
// fulfills it with a fixture. It has no network or production credentials.
test("Chromium delivers a native CORS billing request without any mutation or release credential output",
  { skip: !process.env.PALS_TEST_PLAYWRIGHT_ROOT }, async () => {
    const { chromium } = require(require.resolve("playwright", { paths: [process.env.PALS_TEST_PLAYWRIGHT_ROOT] }));
    const served = [];
    const wrapped = {
      async launch(options) {
        const browser = await chromium.launch(options);
        return {
          async newContext(options) {
            const context = await browser.newContext(options);
            return {
              addInitScript: context.addInitScript.bind(context),
              newPage: context.newPage.bind(context),
              route: (glob, handler) => context.route(glob, route => handler({
                request: () => route.request(),
                abort: () => route.abort(),
                continue: () => {
                  const req = route.request();
                  served.push([req.method(), req.url()]);
                  if (req.url() === PAGE) return route.fulfill({
                    contentType: "text/html",
                    body: `<script>setTimeout(() => {
                      const key = Object.keys(sessionStorage).find(k => k.endsWith('.accessToken'));
                      fetch(${JSON.stringify(BILLING)}, {headers:{Authorization:'Bearer ' + sessionStorage.getItem(key)}})
                        .catch(() => {});
                      fetch('${API}/v1/chats', {method:'POST'}).catch(() => {});
                    }, 0);</script>`,
                  });
                  assert.equal(req.url(), BILLING);
                  if (req.method() === "OPTIONS") return route.fulfill({status:204,headers:{
                    "access-control-allow-origin":WEB,"access-control-allow-methods":"GET","access-control-allow-headers":"authorization",
                  }});
                  assert.equal(req.method(), "GET");
                  return route.fulfill({status:200,headers:knownHeaders,body:JSON.stringify(summary)});
                },
              })),
            };
          },
          close: browser.close.bind(browser),
        };
      },
    };
    const result = await probe.observeBrowser(fixture, probe.dedicatedSeed(fixture, seed, now), wrapped);
    assert.equal(result.status, "ready");
    assert.equal(result.code, "active_free_quota_observed");
    assert.equal(served.filter(([method, url]) => method === "GET" && url === BILLING).length, 1);
    assert.ok(served.every(([method]) => ["GET", "OPTIONS"].includes(method)));
    assert.doesNotMatch(JSON.stringify(result), /Bearer|not-for-browser-storage|test@example|[a-f0-9]{64}/);
  });
