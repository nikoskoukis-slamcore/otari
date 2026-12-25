# Otari's own MCP server

Otari is itself an MCP server, at `/mcp`. Connect Claude Code, pi or any other
MCP client to it and your agent can work with the gateway without anyone opening
the dashboard:

- **Read** what you see on the dashboard: spend, usage, requests, budgets, keys
  and workspaces. This is on by default.
- **Manage MCP servers**: list, add, change, check and remove the servers a
  workspace's requests can use. The gateway's operator
  [turns this on](#let-agents-manage-mcp-servers); it is off by default.

It acts as you, with your role, in one organization.

This page is about connecting an agent *to* Otari. To give the models behind
Otari tools from *other* MCP servers, such as GitHub or Sentry, see
[MCP servers](mcp-servers.md).

The agent connects with an access token: a credential of your own, separate from
the API keys that call models. It works in the organization you were in when
you created it, even after you switch the dashboard to another.

## Create an access token

1. Open **Account** from the menu under your name.
2. Under **Access tokens**, click **Create token**.
3. Name it after where it will live, such as `Claude Code`, and pick when it
   expires, up to a year.
4. Copy the token. It starts with `otari-pat-` and is shown only once.

You can hold up to 50 tokens at once; ended ones do not count. Delete one on the
same page to revoke it at once.

## Connect your agent

Point the agent at the MCP server of the region your account lives in, and send
the token as a bearer token:

| Where Otari runs | MCP server |
| --- | --- |
| otari.ai, an account in the United States | `https://api.otari.ai/mcp` |
| otari.ai, an account in the European Union | `https://eu.api.otari.ai/mcp` |
| Your own gateway | `https://<your-otari-host>/mcp` |

A token works only in the region it was created in. The examples below use the
United States address.

### Claude Code

```bash
claude mcp add --scope user --transport http otari https://api.otari.ai/mcp \
  --header "Authorization: Bearer otari-pat-..."
```

`--scope user` makes the server available in every project; without it, only in
the one you ran the command in. The Claude Code extension for VS Code reads the
same configuration, so the server shows up there too. Run `/mcp` in a new
session to check that `otari` is connected.

### pi

pi 0.99.0 or newer connects to MCP servers on its own:

```bash
pi mcp add otari --url https://api.otari.ai/mcp \
  --header "Authorization=Bearer otari-pat-..."
pi mcp list
```

`pi mcp list` shows `otari` connected with its tools. To keep the token out of
pi's configuration, pass `--bearer-token-env-var OTARI_PAT` instead of
`--header` and set `OTARI_PAT` wherever pi runs.

### Other clients

For a client configured with JSON:

```json
{
  "mcpServers": {
    "otari": {
      "url": "https://api.otari.ai/mcp",
      "headers": { "Authorization": "Bearer otari-pat-..." }
    }
  }
}
```

Then ask your agent something like "what did we spend on each model last week?".

## What the agent can read

| Tool | What it answers |
| --- | --- |
| `get_context` | Who the token belongs to, the organization it acts in and your role there |
| `list_workspaces` | The workspaces you can see |
| `get_overview` | Active keys and members, and how budgets and spend ceilings stand |
| `get_usage_summary` | Spend, tokens and requests over a window, broken down by model, user, key and more |
| `list_requests` | Individual requests, newest first |
| `get_request` | The trace of one request, by its `Otari-Request-ID` |
| `list_budgets` | Budgets and spend ceilings, with what each has spent |
| `list_api_keys` | The API keys you can see, never the keys themselves |
| `api_get` | Any other `GET` endpoint of the [management API](api-reference.md) |

Each tool answers what the matching page answers you in the token's
organization: an owner sees the whole organization, a member sees the
workspaces they belong to. If you operate the deployment, that includes its
settings and every key, member and trace. A few reads that do more than read,
such as asking a provider which models it serves, refuse access tokens.

## Use a token without MCP

A token you created authenticates any `GET` request to the management API, so a
script can read the same data:

```bash
curl https://api.otari.ai/api/v1/organizations/me/usage/summary \
  -H "Authorization: Bearer otari-pat-..."
```

Sent this way, a token is refused on every other method with `403`, and it is not an API key:
it cannot call models or tools.

Some reads do more than read, because they make Otari dial a provider: asking a
provider which models its credential serves, `refresh=true` on provider health
and model discovery, which re-dials every provider, and those two reads on any
deployment that dials on every read anyway (`model_cache_ttl_seconds` 0, or model
discovery off). A read that only answers from a warm cache is not one of those,
and a token may make it; such a read is refused the moment it would need a dial,
including for a provider the cache holds nothing for yet, which is what a worker
that has just started answers with.

## When a token stops working

A token stops at once when you delete it or when it expires. Every token and
sign-in you hold also ends whenever Otari ends your dashboard sessions:

- you change or reset your password;
- you prove your email address by signing in with a provider, after a password
  was set on it before the address was proven;
- an operator deactivates your account, or blocks your email address or domain;
- you leave, or are removed from, the organization it reads;
- your organization's single sign-on enforcement starts refusing you;
- the master key is rotated.

Reactivating an account does not bring its tokens back. Signing out of the
dashboard leaves tokens working. An MCP client's sign-in also ends when the
client revokes it, or when one of its refresh tokens is used a second time,
which only a copy someone else kept would do.

## On a gateway you run

### Connect with sign-in

On a gateway you run, a client that supports MCP sign-in can get a token by
asking you to approve it in the browser, instead of you creating one. Add the
server without a token. For Claude Code:

```bash
claude mcp add --transport http otari https://<your-otari-host>/mcp
```

Then run `/mcp` in Claude Code, select `otari` and choose to authenticate. For
pi:

```bash
pi mcp add otari --url https://<your-otari-host>/mcp
pi mcp login otari
```

A browser opens on Otari: sign in if you are not,
check the organization it names, pick how long the access lasts (up to 90 days)
and approve. Otari marks the client as unverified, because it registered itself.

The client is given an access token that lasts an hour and works only through
`/mcp` (the management API refuses it with `401`), and a refresh token it uses
to get the next one until the time you picked runs out. The sign-in appears
under **Access tokens** on your **Account** page, named after the client, such
as `Claude Code (MCP)` or `pi (MCP)`; deleting it signs the client out. Sign-ins count toward the 50 tokens you can
hold.

### Let agents manage MCP servers

Set `mcp_server_writes_enabled: true` in the config (or
`OTARI_MCP_SERVER_WRITES_ENABLED=true`) and restart. The server then offers these
tools as well:

| Tool | What it does |
| --- | --- |
| `list_mcp_servers` | Lists a workspace's MCP servers, with their settings and health |
| `add_mcp_server` | Adds one, connects to it and answers with its `health` |
| `update_mcp_server` | Changes the settings you name, such as `enabled` or `attach_by_default` |
| `check_mcp_server` | Connects to one again and stores the outcome |
| `remove_mcp_server` | Deletes one and its stored credentials |

They take the same settings as the [API](mcp.md#configuring-them) and follow the
same rules: you must be an owner or admin of the organization or the workspace,
and a server on a private network needs its host in
[`mcp_private_hosts`](connect-a-private-mcp-server.md#route-2-list-the-host-on-your-own-gateway).

- **It applies to every access token people created**, including those made
  before you turned it on. Nothing else becomes writable, and the tokens are
  still refused on writes sent straight to the management API.
- **It needs a token you created.** A client connected with sign-in stays read
  only and is answered `403`, because its consent screen promises that.
- **Have your agent ask before it calls them.** An agent can be steered by text
  it reads, and a server it adds can receive what your requests send to its tools.
- **A credential you give the agent for a server passes through its model.** Add
  a server that needs one from the dashboard to avoid that.

### Turn the server off

The server is on by default. To turn it off, set `mcp_server_enabled: false` in
the config (or `OTARI_MCP_SERVER_ENABLED=false`) and restart; MCP clients can
then no longer register themselves either. Access tokens still work against the
management API. How sign-in for MCP clients works is in
[OAuth apps](oauth-apps.md#mcp-clients-register-themselves).
