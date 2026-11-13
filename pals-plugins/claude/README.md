# PALS Math for Claude

Preview package for mathematical proof generation, Lean verification, and explanations of verified Lean proofs through your PALS account. The release builder combines this Claude manifest and remote MCP configuration with the shared `skills/pals-math/` workflow. Account permissions, execution availability, and billing are enforced by the PALS service; installing the package grants no additional entitlement.

## Install in hosted Claude

After the PALS service deployment has been verified:

1. Use **Customize > Plugins > Add > Upload plugin** to upload the built `pals-claude-0.1.0.plugin` archive. A ZIP archive of the same contents is also supported.
2. Open **PALS Math > Connectors**, add or connect **pals**, and complete PALS sign-in and consent.
3. Choose Claude's published identity if the connector setup offers an OAuth client choice. Do not enter a personal token or API key.
4. Ask Claude to generate a proof, verify provided Lean source, or explain a verified Lean proof. The bundled skill determines the workflow and preserves the service's evidence and charge confirmation requirements.

The connector points to `https://api.palschat.site/mcp`. Claude manages the OAuth flow and credentials. This package contains no OAuth client secret, request headers, local server command, or hooks.

The intended hosted identity is `https://claude.ai/oauth/mcp-oauth-client-metadata`, with the exact callback `https://claude.ai/api/mcp/auth_callback`. These values are server-side registration bindings, not package configuration. Claude Code uses a different native identity and loopback redirect; this package does not establish its authorization compatibility. Cowork compatibility has not been tested.

## Release status

Version 0.1.0 is a local preview. Packaging checks do not demonstrate a deployed service, successful host installation, OAuth connection, tool execution, or account billing. A service running in connection-check mode rejects all tool calls, even after sign-in. No hosted Claude installation or end-to-end workflow has been verified for this package.

For public **Discover > Add** distribution, Anthropic requires submission and review. Submit the plugin bundle from a public GitHub repository and the remote server as an MCP connector, then pair the listings. No directory entry or registration ID is included. A distribution license has not been selected; selecting one is a directory submission prerequisite.

## Format references

- [Claude plugin structure and upload](https://claude.com/docs/plugins/build)
- [Claude ZIP and .plugin upload validation rules](https://platform.claude.com/docs/en/manage-claude/plugins-api)
- [Remote connector OAuth and callbacks](https://claude.com/docs/connectors/building/authentication)
- [Directory publication and connector pairing](https://claude.com/docs/directory/publish)
- [Anthropic productivity plugin example](https://github.com/anthropics/knowledge-work-plugins/tree/main/productivity)
