/* Read the dedicated account's billing summary through the production Web app.
 * The owning issuer supplies and revokes a short-lived private session separately.
 * This diagnostic creates no chat, quote, request, login or refresh.
 */
"use strict";
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const { Refusal, readSession } = require("./release-post-request-browser.cjs");
const { seedSessionOnce } = require("./release-acceptance-browser.cjs");

const WEB = "https://palschat.site";
const PAGE = WEB + "/projects";
const API = "https://api.palschat.site";
const BILLING = API + "/v1/billing/summary";
const SCHEMA = "pals.release-billing-browser-preflight.v1";
const MAX_JSON = 64 * 1024;
const SHA = /^[a-f0-9]{64}$/u;
const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/u;
const FIELDS = [
  "client_id", "expected_manifest_sha256", "expected_subject_sha256", "schema_version",
  "session_path", "timeout_ms", "user_pool_id", "web_root",
];
const SUMMARY_FIELDS = [
  "billing_product_id", "billing_source", "entitlement_state", "free_limit", "free_used",
  "period_end", "plan", "price", "pro_limit", "pro_used", "schema_version", "token_usage", "usage_unit",
];
const APP_CODES = new Set(["auth_required", "auth_token_invalid", "billing_unavailable", "validation_error"]);
const need = (value, code) => { if (!value) throw new Refusal(code); };

function exactKeys(value, fields) {
  return value && typeof value === "object" && !Array.isArray(value)
    && Object.keys(value).sort().join(",") === fields.join(",");
}

function validateInput(input) {
  need(exactKeys(input, FIELDS) && input.schema_version === SCHEMA
    && typeof input.expected_manifest_sha256 === "string" && SHA.test(input.expected_manifest_sha256)
    && typeof input.expected_subject_sha256 === "string" && SHA.test(input.expected_subject_sha256)
    && typeof input.user_pool_id === "string" && /^ap-northeast-1_[A-Za-z0-9]{1,64}$/u.test(input.user_pool_id)
    && typeof input.client_id === "string" && /^[A-Za-z0-9]{1,128}$/u.test(input.client_id)
    && [input.web_root, input.session_path].every(p => typeof p === "string" && path.isAbsolute(p))
    && Number.isSafeInteger(input.timeout_ms) && input.timeout_ms >= 2000 && input.timeout_ms <= 60000,
  "invalid_preflight_scope");
}

function jwtClaims(value) {
  need(typeof value === "string" && value.length <= 8192
    && /^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/u.test(value), "dedicated_session_mismatch");
  try { return JSON.parse(Buffer.from(value.split(".")[1], "base64url").toString("utf8")); }
  catch { throw new Refusal("dedicated_session_mismatch"); }
}

function dedicatedSeed(input, session, now = Date.now() / 1000) {
  const storage = session.session_storage;
  const prefix = `CognitoIdentityServiceProvider.${input.client_id}.`;
  const lastUser = prefix + "LastAuthUser";
  const user = storage[lastUser];
  need(typeof user === "string" && /^[A-Za-z0-9._+-]{1,64}@[A-Za-z0-9.-]{1,200}$/u.test(user), "dedicated_session_mismatch");
  const key = prefix + user + ".";
  const accessKey = key + "accessToken", idKey = key + "idToken", clockKey = key + "clockDrift";
  need(exactKeys(storage, [lastUser, accessKey, idKey, clockKey, key + "refreshToken"].sort())
    && storage[clockKey] === "0", "dedicated_session_mismatch");
  const access = jwtClaims(storage[accessKey]), id = jwtClaims(storage[idKey]);
  const issuer = `https://cognito-idp.ap-northeast-1.amazonaws.com/${input.user_pool_id}`;
  need(access && id && UUID.test(access.sub) && access.sub === id.sub
    && crypto.createHash("sha256").update(access.sub).digest("hex") === input.expected_subject_sha256
    && access.iss === issuer && id.iss === issuer && access.token_use === "access" && id.token_use === "id"
    && access.client_id === input.client_id && id.aud === input.client_id
    && [access, id].every(claim => Number.isSafeInteger(claim.exp) && claim.exp >= now + 180
      && (claim["cognito:groups"] === undefined || Array.isArray(claim["cognito:groups"]) && !claim["cognito:groups"].length)),
  "dedicated_session_mismatch");
  return { entries: [lastUser, accessKey, idKey, clockKey].map(name => [name, storage[name]]), bearer: "Bearer " + storage[accessKey] };
}

// Preserve the app's native browser fetch and headers. A redirect may not turn
// the one authorized API read into any other target or fetch.
function refuseApiRedirects(apiOrigin) {
  if (location.origin !== "https://palschat.site") return;
  const fetchFromPage = globalThis.fetch.bind(globalThis);
  globalThis.fetch = (request, options) => {
    const url = new URL(request instanceof Request ? request.url : request, location.href);
    return fetchFromPage(request, url.origin === apiOrigin ? { ...options, redirect: "error" } : options);
  };
}

function allowedRequest(request, bearer, state) {
  const method = request.method(), url = new URL(request.url());
  if (url.href === BILLING && method === "OPTIONS") return !request.headers().authorization;
  if (url.href === BILLING && method === "GET" && !state.sent && request.frame().url() === PAGE) {
    if (request.headers().authorization !== bearer) {
      state.wrongBearer = true;
      return false;
    }
    state.sent = true;
    return true;
  }
  return url.origin === WEB && method === "GET" && !request.headers().authorization
    && (url.href === PAGE || /^\/_next\/static\/[A-Za-z0-9_./@()+\[\]-]+$/u.test(url.pathname) && !url.pathname.includes(".."));
}

function initialReport() {
  return { schema_version: SCHEMA, status: "blocked", code: "billing_request_not_observed",
    page_http_status: null, cors_preflight_http_status: null, billing_http_status: null,
    billing_request_failed: false, manifest: "absent", response_kind: "unknown", cors_allows_web: false,
    edge_header_present: false, edge_challenge: false, app_error: null, free_quota_available: null };
}

function allowedFreeQuota(value) {
  if (!exactKeys(value, SUMMARY_FIELDS) || value.schema_version !== "pals.billing-summary.v2"
    || value.billing_product_id !== "free" || value.billing_source !== "free" || value.plan !== "free"
    || value.entitlement_state !== "active" || value.usage_unit !== "requests" || value.free_limit !== 3
    || !Number.isSafeInteger(value.free_used) || value.free_used < 0
    || [value.period_end, value.price, value.pro_limit, value.pro_used, value.token_usage].some(field => field !== null)) return null;
  return value.free_used < value.free_limit;
}

function summarizeBilling(report, status, headers, body, expectedManifest) {
  report.billing_http_status = status;
  const manifest = headers["x-pals-release-manifest-sha256"];
  report.manifest = manifest === expectedManifest ? "matches" : manifest === undefined ? "absent" : "different";
  report.cors_allows_web = headers["access-control-allow-origin"] === WEB;
  report.edge_header_present = Object.hasOwn(headers, "cf-ray");
  report.edge_challenge = headers["cf-mitigated"] === "challenge";
  const contentType = (headers["content-type"] || "").split(";")[0].trim().toLowerCase();
  report.response_kind = contentType === "application/json" ? "json" : contentType === "text/html" ? "html" : "other";
  if (status !== 200) {
    const code = body?.error?.code;
    report.app_error = APP_CODES.has(code) ? code : typeof code === "string" ? "unrecognized" : null;
    report.code = "billing_http_denied";
  } else if (report.manifest !== "matches") report.code = "deployed_manifest_unverified";
  else if (!report.cors_allows_web) report.code = "browser_cors_unverified";
  else {
    report.free_quota_available = report.response_kind === "json" ? allowedFreeQuota(body) : null;
    if (report.free_quota_available === true) {
      report.status = "ready";
      report.code = "active_free_quota_observed";
    } else report.code = report.free_quota_available === false ? "free_quota_exhausted" : "free_entitlement_unverified";
  }
  return report;
}

async function parsedReply(response, headers) {
  if (!(headers["content-type"] || "").toLowerCase().startsWith("application/json")
    || Number(headers["content-length"]) > MAX_JSON) return null;
  try {
    const body = await response.body();
    return body.length <= MAX_JSON ? JSON.parse(body.toString("utf8")) : null;
  } catch { return null; }
}

async function beforeDeadline(promise, deadline) {
  let timer;
  try {
    return await Promise.race([promise, new Promise(resolve => {
      timer = setTimeout(() => resolve(null), Math.max(1, deadline - Date.now()));
    })]);
  } finally { clearTimeout(timer); }
}

async function observeBrowser(input, seed, chromium) {
  const report = initialReport(), state = { sent: false, wrongBearer: false };
  const deadline = Date.now() + input.timeout_ms;
  const browser = await chromium.launch({ headless: true, timeout: input.timeout_ms });
  const stop = () => { void browser.close().finally(() => process.exit(143)); };
  process.once("SIGTERM", stop);
  try {
    const context = await browser.newContext({ serviceWorkers: "block" });
    await context.addInitScript(seedSessionOnce, { origin: WEB, entries: seed.entries });
    await context.addInitScript(refuseApiRedirects, API);
    await context.route("**/*", async route => {
      let permitted = false;
      try { permitted = allowedRequest(route.request(), seed.bearer, state); } catch { /* Invalid URL. */ }
      if (permitted) await route.continue();
      else await route.abort();
    });
    const page = await context.newPage();
    let billingResponse = null;
    page.on("response", response => {
      if (response.url() !== BILLING) return;
      if (response.request().method() === "OPTIONS") report.cors_preflight_http_status = response.status();
      else if (response.request().method() === "GET" && state.sent) billingResponse ??= response;
    });
    page.on("requestfailed", request => {
      if (request.url() === BILLING && request.method() === "GET") report.billing_request_failed = true;
    });
    let landing;
    try {
      landing = await page.goto(PAGE, { waitUntil: "domcontentloaded", timeout: Math.max(1, deadline - Date.now()) });
    } catch {
      report.code = "public_web_navigation_failed";
      return report;
    }
    report.page_http_status = landing?.status() ?? null;
    if (page.url() !== PAGE || report.page_http_status !== 200) {
      report.code = "public_web_navigation_failed";
      return report;
    }
    while (!billingResponse && !state.wrongBearer && !report.billing_request_failed && Date.now() < deadline) {
      await page.waitForTimeout(Math.min(50, Math.max(1, deadline - Date.now())));
    }
    if (state.wrongBearer) report.code = "browser_bearer_mismatch";
    else if (billingResponse) {
      report.billing_http_status = billingResponse.status();
      const details = await beforeDeadline(billingResponse.allHeaders().then(async headers => ({
        headers, body: await parsedReply(billingResponse, headers),
      })), deadline);
      if (!details) report.code = "browser_response_timed_out";
      else {
        summarizeBilling(report, report.billing_http_status, details.headers, details.body, input.expected_manifest_sha256);
        if (report.status === "ready" && report.billing_request_failed) {
          report.status = "blocked";
          report.code = "browser_response_failed";
        }
      }
    } else if (report.billing_request_failed) report.code = "browser_request_failed";
    return report;
  } finally {
    process.off("SIGTERM", stop);
    await browser.close();
  }
}

async function main(inputStream) {
  let input;
  try {
    const pieces = [];
    let size = 0;
    for await (const chunk of inputStream) {
      size += chunk.length;
      need(size <= MAX_JSON, "invalid_preflight_scope");
      pieces.push(chunk);
    }
    try { input = JSON.parse(Buffer.concat(pieces).toString("utf8")); }
    catch { throw new Refusal("invalid_preflight_scope"); }
    validateInput(input);
    let sessionPath;
    try { sessionPath = fs.realpathSync(input.session_path); } catch { throw new Refusal("private_session_required"); }
    need(sessionPath === input.session_path, "private_session_required");
    const seed = dedicatedSeed(input, readSession(input.session_path, WEB));
    const modules = path.join(input.web_root, "node_modules");
    if (fs.existsSync(path.join(modules, "playwright-core", ".local-browsers"))) process.env.PLAYWRIGHT_BROWSERS_PATH = "0";
    const { chromium } = require(path.join(modules, "playwright"));
    return await observeBrowser(input, seed, chromium);
  } catch (error) {
    return { ...initialReport(), code: error instanceof Refusal ? error.message : "browser_dependency_or_execution_failed" };
  }
}

module.exports = { validateInput, dedicatedSeed, allowedRequest, initialReport, summarizeBilling, observeBrowser, main };
if (require.main === module) {
  main(process.stdin).then(report => {
    process.stdout.write(JSON.stringify(report) + "\n");
    process.exitCode = report.status === "ready" ? 0 : 1;
  });
}
