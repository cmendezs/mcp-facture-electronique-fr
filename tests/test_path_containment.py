"""Identifiers must not be able to redirect a request to another endpoint."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from mcp_einvoicing_core.exceptions import UnsafePathError

from mcp_facture_electronique_fr.clients.directory_client import DirectoryClient
from mcp_facture_electronique_fr.clients.flow_client import FlowClient

BAD = ["../flows/x", "a/../../b", "x?y=1", "x#y", "%2e%2e", "..", ""]
SIRET = "70204275500240"


@pytest.fixture()
def request_mock(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    mock = AsyncMock(return_value=MagicMock(status_code=200))
    monkeypatch.setattr(FlowClient, "_request", mock)
    monkeypatch.setattr(DirectoryClient, "_request", mock)
    return mock


CALLS: list[tuple[type, str, tuple[Any, ...], tuple[Any, ...]]] = [
    (FlowClient, "get_flow", (), ()),
    (FlowClient, "get_webhook", (), ()),
    (FlowClient, "update_webhook", (), ({},)),
    (FlowClient, "delete_webhook", (), ()),
    (DirectoryClient, "get_company_by_siren", (), ()),
    (DirectoryClient, "get_company_by_id_instance", (), ()),
    (DirectoryClient, "get_establishment_by_siret", (), ()),
    (DirectoryClient, "get_establishment_by_id_instance", (), ()),
    (DirectoryClient, "get_routing_code_by_siret_and_code", (), ("CODE",)),
    (DirectoryClient, "get_routing_code_by_siret_and_code", (SIRET,), ()),
    (DirectoryClient, "get_routing_code_by_id_instance", (), ()),
    (DirectoryClient, "update_routing_code", (), (MagicMock(),)),
    (DirectoryClient, "replace_routing_code", (), (MagicMock(),)),
    (DirectoryClient, "get_directory_line_by_code", (), ()),
    (DirectoryClient, "get_directory_line", (), ()),
    (DirectoryClient, "update_directory_line", (), (MagicMock(),)),
    (DirectoryClient, "replace_directory_line", (), (MagicMock(),)),
    (DirectoryClient, "delete_directory_line", (), ()),
]


@pytest.mark.parametrize("bad", BAD)
@pytest.mark.parametrize(("cls", "method", "before", "after"), CALLS)
async def test_unsafe_identifier_sends_nothing(
    cls: type,
    method: str,
    before: tuple[Any, ...],
    after: tuple[Any, ...],
    bad: str,
    request_mock: AsyncMock,
) -> None:
    client = cls.__new__(cls)
    with pytest.raises(UnsafePathError):
        await getattr(client, method)(*before, bad, *after)
    request_mock.assert_not_awaited()


async def test_routing_code_with_slash_is_encoded(request_mock: AsyncMock) -> None:
    client = DirectoryClient.__new__(DirectoryClient)
    await client.get_routing_code_by_siret_and_code(SIRET, "SERVICE/A@1")
    assert request_mock.await_args is not None
    assert request_mock.await_args.args == (
        "GET",
        f"/code-routage/siret:{SIRET}/code:SERVICE%2FA%401",
    )
