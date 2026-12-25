"""Where a deployment turns it on, an agent manages MCP servers through ``/mcp`` with its person's role."""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from gateway.core.config import API_ROOT, GatewayConfig
from gateway.services import mcp_stateless
from gateway.services.mcp_stateless import CheckFailure, ServerCheck

from .test_mcp_oauth import _sign_in
from .test_organization_member_keys import _World
from .test_organization_member_keys import world as world
from .test_personal_access_tokens import _bearer, _call_tool, _mcp, _mint

_WRITE_TOOLS = {"add_mcp_server", "update_mcp_server", "check_mcp_server", "remove_mcp_server"}
# A public IP literal, so the address check never reaches a DNS resolver.
_SETTINGS = {"name": "docs", "url": "https://93.184.216.34/mcp"}


@pytest.fixture
def test_config(test_config: GatewayConfig) -> GatewayConfig:
    return test_config.model_copy(update={"mcp_server_writes_enabled": True})


@pytest.fixture(autouse=True)
def _checks_stay_in_process(monkeypatch: pytest.MonkeyPatch) -> None:
    async def unreachable(*_: Any, **__: Any) -> ServerCheck:
        return ServerCheck(tool_names=[], failure=CheckFailure.UNREACHABLE)

    monkeypatch.setattr(mcp_stateless, "check_stored_server", unreachable)


def _answer(result: dict[str, Any]) -> Any:
    assert result["isError"] is False, result
    return json.loads(result["content"][0]["text"])


def _refusal(result: dict[str, Any]) -> str:
    assert result["isError"] is True, result
    text: str = result["content"][0]["text"]
    return text


def test_an_agent_manages_a_workspaces_mcp_servers(client: TestClient, world: _World) -> None:
    token = _mint(client, world, "alpha_owner")["token"]
    listed = _mcp(client, _bearer(token), "tools/list").json()["result"]["tools"]
    assert {tool["name"] for tool in listed if not tool["annotations"]["readOnlyHint"]} == _WRITE_TOOLS

    workspace = {"workspace_id": str(world.workspaces["alpha_one"])}
    settings = {**_SETTINGS, "purpose_hint": "Look things up"}
    added = _answer(_call_tool(client, token, "add_mcp_server", {**workspace, "settings": settings}))
    assert added["health"]["status"] == "failing"
    server = {**workspace, "server_id": added["id"]}

    # Only what was named changes: the hint is not reset by being left out.
    changes = {"attach_by_default": True}
    changed = _answer(_call_tool(client, token, "update_mcp_server", {**server, "changes": changes}))
    assert (changed["attach_by_default"], changed["purpose_hint"]) == (True, "Look things up")

    assert _answer(_call_tool(client, token, "check_mcp_server", server))["id"] == added["id"]
    _answer(_call_tool(client, token, "remove_mcp_server", server))
    assert _answer(_call_tool(client, token, "list_mcp_servers", workspace))["data"] == []


@pytest.mark.parametrize(
    ("who", "workspace", "refused"), [("alpha_member", "alpha_one", "403"), ("alpha_owner", "beta_one", "404")]
)
def test_an_agent_adds_a_server_only_where_its_person_may(
    client: TestClient, world: _World, who: str, workspace: str, refused: str
) -> None:
    token = _mint(client, world, who)["token"]
    arguments = {"workspace_id": str(world.workspaces[workspace]), "settings": _SETTINGS}
    assert refused in _refusal(_call_tool(client, token, "add_mcp_server", arguments))


def test_a_token_still_never_writes_outside_the_mcp_tools(client: TestClient, world: _World) -> None:
    token = _mint(client, world, "alpha_owner")["token"]
    servers = f"{API_ROOT}/workspaces/{world.workspaces['alpha_one']}/mcp-servers"
    assert client.post(servers, json=_SETTINGS, headers=_bearer(token)).status_code == 403


def test_a_signed_in_client_never_writes(client: TestClient, world: _World) -> None:
    """Its person approved it on a screen that says it cannot change anything."""
    _client_id, token = _sign_in(client, world)
    arguments = {"workspace_id": str(world.workspaces["alpha_one"]), "settings": _SETTINGS}
    assert "read-only" in _refusal(_call_tool(client, token["access_token"], "add_mcp_server", arguments))
