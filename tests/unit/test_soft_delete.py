"""
Unit tests for soft-delete & restore behavior on company_files and file_connections.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.company_files.models import create_file_document
from app.modules.company_files.service import CompanyFilesService
from app.modules.file_connections.models import create_connection_document


def test_create_file_document_has_soft_delete_defaults():
    doc = create_file_document(
        company_id="c1",
        name="Sales",
        slug="sales",
        description="Sales data",
        original_filename="sales.csv",
        upload_mode="replace",
        columns=[],
        import_id="imp1",
    )
    assert doc["is_deleted"] is False
    assert doc["deleted_at"] is None
    assert doc["deleted_by"] is None


def test_create_connection_document_has_soft_delete_defaults():
    doc = create_connection_document(
        company_id="c1",
        name="Orders -> Products",
        left_file_id="f1",
        left_key="sku",
        right_file_id="f2",
        right_key="sku",
        alias="product",
    )
    assert doc["is_deleted"] is False
    assert doc["deleted_at"] is None
    assert doc["deleted_by"] is None


@pytest.mark.asyncio
async def test_company_files_soft_delete_and_restore():
    repo = MagicMock()
    repo.get_file_by_id = AsyncMock(
        return_value={"_id": "f1", "name": "Custom Sales", "slug": "custom_sales", "is_deleted": False}
    )
    repo.soft_delete_file_record = AsyncMock()
    repo.get_file_by_id_including_deleted = AsyncMock(
        return_value={
            "_id": "f1",
            "company_id": "c1",
            "name": "Custom Sales",
            "slug": "custom_sales",
            "description": "Custom sales",
            "status": "ready",
            "upload_mode": "replace",
            "row_count": 5,
            "columns": [],
            "is_deleted": True,
        }
    )
    repo.restore_file_record = AsyncMock()

    tenant_repo = MagicMock()
    tenant_repo.bump_schema_version = AsyncMock()
    cache = MagicMock()
    cache.delete_pattern = AsyncMock()

    svc = CompanyFilesService(
        repo=repo,
        parser=MagicMock(),
        tenant_repo=tenant_repo,
        cache=cache,
    )
    svc._clear_tenant_cache = AsyncMock()

    await svc.delete_file("c1", "u1", "f1")
    repo.soft_delete_file_record.assert_awaited_once_with("c1", "f1", deleted_by="u1")
    tenant_repo.bump_schema_version.assert_awaited_once_with("c1")

    restored = await svc.restore_file("c1", "u1", "f1")
    repo.restore_file_record.assert_awaited_once_with("c1", "f1")
    assert restored["name"] == "Custom Sales"
