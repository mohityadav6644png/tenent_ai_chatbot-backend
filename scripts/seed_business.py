"""
Business Data Seeding (scripts/seed_business.py)
Seeds BrightPath Academy (demo tenant) from school_data CSVs and secondary tenant fixtures.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid
from bson import ObjectId

from app.container import get_enrichment_worker
from app.core.cache import invalidate_company_cache
from app.infrastructure.company_files.csv_parser import CompanyFilesCsvParser
from app.infrastructure.db.company_files_repo import MongoCompanyFilesRepository
from app.infrastructure.db.mongodb import (
    app_database,
    business_database_writer,
    company_files_collection,
    dataset_catalog_collection,
    file_connections_collection,
)
from app.modules.company_files.models import create_file_document, create_row_document
from app.modules.file_connections.models import create_connection_document
from scripts.seed_constants import BHARAT_ID, BRIGHTPATH_ID, PRODUCTS_CATALOG, STOCK_FIXTURES

SCHOOL_DATA_DIR = Path(__file__).resolve().parent / "school_data"

BRIGHTPATH_FILE_SPECS = (
    {
        "filename": "brightpath_students.csv",
        "name": "Students",
        "slug": "students",
        "description": (
            "Students of Class 6 to Class 10 with section, admission date, "
            "annual fee, fee paid and fee status (Paid, Partial or Pending)."
        ),
        "hidden_keys": {"parent_phone"},
    },
    {
        "filename": "brightpath_exam_marks.csv",
        "name": "Exam Marks",
        "slug": "exam_marks",
        "description": (
            "Term 1 exam marks for Maths, Science and English. Each row is one student "
            "in one subject. Max marks are 100 and the pass mark is 40; Result is Pass or Fail."
        ),
        "hidden_keys": set(),
    },
    {
        "filename": "brightpath_teachers.csv",
        "name": "Teachers",
        "slug": "teachers",
        "description": "Teachers with subject, classes taught, joining date and monthly salary.",
        "hidden_keys": {"monthly_salary", "email"},
    },
)


def _build_columns(detected_columns, hidden_keys):
    """Build final column definitions from CSV preview metadata with explicit hidden flags."""
    return [
        {
            "key": col["key"],
            "label": col["label"],
            "type": col["type"],
            "example": col.get("example"),
            "meaning": None,
            "hidden": col["key"] in hidden_keys,
            "role": col.get("role"),
            "role_confidence": col.get("role_confidence"),
            "profile": col.get("profile"),
            "linked_to": col.get("linked_to", []),
        }
        for col in detected_columns
    ]


async def seed_demo_company_files(now: datetime):
    """Seed BrightPath Academy Company Files, rows, stats, and File Connections from school_data CSVs."""
    b_db = business_database_writer
    cid = BRIGHTPATH_ID

    await company_files_collection.delete_many({"company_id": cid})
    await file_connections_collection.delete_many({"company_id": cid})
    await b_db["company_rows"].delete_many({"company_id": cid})
    await dataset_catalog_collection.delete_many({"company_id": cid})

    parser = CompanyFilesCsvParser()
    files_repo = MongoCompanyFilesRepository(
        app_db=app_database,
        writer_db=b_db,
        reader_db=b_db,
    )
    import_id = f"seed_{uuid.uuid4().hex[:8]}"
    seeded_files = {}

    for spec in BRIGHTPATH_FILE_SPECS:
        csv_path = SCHOOL_DATA_DIR / spec["filename"]
        if not csv_path.exists():
            raise FileNotFoundError(f"Missing BrightPath demo CSV: {csv_path}")

        content_bytes = csv_path.read_bytes()
        preview = parser.parse_preview(content_bytes=content_bytes, filename=spec["filename"])
        final_columns = _build_columns(preview["columns"], spec["hidden_keys"])
        valid_rows, _, _, _ = parser.parse_for_ingestion(
            content_bytes=content_bytes,
            columns=final_columns,
        )

        file_doc = create_file_document(
            company_id=cid,
            name=spec["name"],
            slug=spec["slug"],
            description=spec["description"],
            original_filename=spec["filename"],
            upload_mode="replace",
            columns=final_columns,
            import_id=import_id,
            data_health=preview.get("data_health", {}),
        )
        file_doc["is_demo_protected"] = True
        file_doc["status"] = "ready"
        file_doc["row_count"] = len(valid_rows)
        file_doc["created_at"] = now
        file_doc["updated_at"] = now

        res = await company_files_collection.insert_one(file_doc)
        file_id = str(res.inserted_id)

        row_docs = [
            create_row_document(
                company_id=cid,
                file_id=file_id,
                import_id=import_id,
                data=row,
            )
            for row in valid_rows
        ]
        if row_docs:
            await b_db["company_rows"].insert_many(row_docs)

        stats = await files_repo.compute_file_stats(cid, file_id, final_columns)
        await company_files_collection.update_one(
            {"_id": res.inserted_id},
            {"$set": {"stats": stats, "updated_at": now}},
        )

        seeded_files[spec["slug"]] = {
            "id": file_id,
            "row_count": len(valid_rows),
        }

    # Connect Exam Marks -> Students via student_id (Teachers remains unconnected per test plan)
    conn_doc = create_connection_document(
        company_id=cid,
        name="Exam Marks -> Students",
        left_file_id=seeded_files["exam_marks"]["id"],
        left_key="student_id",
        right_file_id=seeded_files["students"]["id"],
        right_key="student_id",
        alias="students",
        cardinality="many_to_one",
        status="active",
        match_rate=1.0,
        matched_rows=seeded_files["exam_marks"]["row_count"],
        left_rows=seeded_files["exam_marks"]["row_count"],
        right_rows=seeded_files["students"]["row_count"],
        origin="auto",
        confidence=0.99,
        confidence_label="high",
    )
    conn_res = await file_connections_collection.insert_one(conn_doc)

    worker = get_enrichment_worker()
    await worker.run_enrichment(cid, str(conn_res.inserted_id))
    await invalidate_company_cache(cid)


async def seed_business_data():
    b_db = business_database_writer
    now = datetime.now(timezone.utc)

    # Clear legacy retail business collections for BrightPath Academy so only school CSVs exist
    for coll_name in ("customers", "products", "orders", "invoices", "stock_levels"):
        await b_db[coll_name].delete_many({"company_id": BRIGHTPATH_ID})

    # Keep secondary tenant (Bharat Foods) seeded for multi-tenant isolation checks
    cid = BHARAT_ID
    cname = "Bharat Foods"

    await b_db["customers"].delete_many({"company_id": cid})
    await b_db["customers"].insert_many([
        {"company_id": cid, "name": f"{cname} Retail Mumbai", "city": "Mumbai", "region": "West", "created_at": now - timedelta(days=200)},
        {"company_id": cid, "name": f"{cname} Wholesale Delhi", "city": "Delhi", "region": "North", "created_at": now - timedelta(days=180)},
        {"company_id": cid, "name": f"{cname} Mart Bengaluru", "city": "Bengaluru", "region": "South", "created_at": now - timedelta(days=90)},
    ])

    await b_db["products"].delete_many({"company_id": cid})
    await b_db["products"].insert_many([dict(p, company_id=cid) for p in PRODUCTS_CATALOG])

    await b_db["orders"].delete_many({"company_id": cid})
    orders = []
    for i in range(1, 28):
        o_date = now - timedelta(days=i * 7)
        orders.append({
            "company_id": cid,
            "customer_name": f"{cname} Retail Mumbai" if i % 2 == 0 else f"{cname} Wholesale Delhi",
            "region": "West" if i % 3 == 0 else ("North" if i % 3 == 1 else "South"),
            "status": "completed" if i % 5 != 0 else "pending",
            "order_date": o_date,
            "total": 3200 + (i * 280),
            "items": [
                {"product_name": "Basmati Rice 5kg", "category": "Grains", "qty": 4, "price": 450},
                {"product_name": "Organic Turmeric 500g", "category": "Spices", "qty": 5, "price": 180},
            ],
        })
    await b_db["orders"].insert_many(orders)

    await b_db["invoices"].delete_many({"company_id": cid})
    await b_db["invoices"].insert_many([
        {"company_id": cid, "invoice_number": f"INV-{cid[:4]}-001", "invoice_date": now - timedelta(days=60), "amount": 12500, "status": "paid"},
        {"company_id": cid, "invoice_number": f"INV-{cid[:4]}-002", "invoice_date": now - timedelta(days=45), "amount": 8400, "status": "overdue"},
        {"company_id": cid, "invoice_number": f"INV-{cid[:4]}-003", "invoice_date": now - timedelta(days=10), "amount": 15000, "status": "unpaid"},
    ])

    await b_db["stock_levels"].delete_many({"company_id": cid})
    await b_db["stock_levels"].insert_many([dict(s, company_id=cid) for s in STOCK_FIXTURES])

    await seed_demo_company_files(now)
    print("[OK] Business database seeded with BrightPath Academy CSV datasets, connections, and secondary tenant data.")
