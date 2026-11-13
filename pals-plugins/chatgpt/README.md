# PALS Math for ChatGPT

This is the ChatGPT package source for `pals-math` version `0.1.0`. The
portable Agent Plugins manifest declares the remote PALS MCP server. The
shared package builder must copy `../skills/pals-math/` into
`./skills/pals-math/`, including its referenced files. Portable packages
discover `./skills/` automatically; `onboardingSkill` points at that copy.

Status: preparation preview. JSON/schema and static package checks concern
the local files only. ChatGPT installation, authenticated tool execution,
public review, and publication require separate host verification.

## Local preview and public submission

For a ChatGPT developer-mode preview that requires a registered connection,
create the connection to `https://api.palschat.site/mcp`, complete OAuth,
and obtain its actual `plugin_asdk_app…` technical ID from ChatGPT. A
registered mapping belongs in a separate preview package's `.app.json`
and `extensions.com.openai.apps`. No ID is assigned in this source.

For public submission, build the complete portable package with `mcp.json`
and the shared skills. Upload it through the OpenAI plugin dashboard,
then connect the declared MCP server, verify the domain, complete OAuth,
and inspect the tool scan. Current submission rules reject ZIPs containing
`apps` references or hooks. Keep the public package free of those mappings.

Before submitting, supply the verified publisher identity, listing category,
real website/support/privacy/terms URLs, primary icon, five positive and
three negative review cases, and a reviewer-accessible demo recording.
Unconfirmed listing metadata and review evidence are omitted here.

## OAuth callback boundary

The existing development connection uses callback
`https://chatgpt.com/connector/oauth/x9i-KSQskPP4` and CIMD URL
`https://chatgpt.com/oauth/x9i-KSQskPP4/client.json`. These identify that
development connection. If the submission dashboard supplies another
callback/CIMD pair, the PALS authorization allowlist and dedicated native
client must be configured for that exact pair before authentication.
Installing this package does not update that server configuration.

## Primary references

- [OpenAI package format](https://developers.openai.com/plugins/build/plugins)
- [OpenAI submission requirements](https://developers.openai.com/plugins/deploy/submission)
- [OpenAI authentication](https://developers.openai.com/plugins/build/auth)
- [Agent Plugins manifest schema](https://agent-plugins.org/schemas/1.0.0/plugin.schema.json)
- [Agent Plugins MCP schema](https://agent-plugins.org/schemas/1.0.0/mcp.schema.json)
- [OpenAI public Figma example](https://github.com/openai/plugins/tree/main/plugins/figma)
