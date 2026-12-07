"""
Business Data Seeding (scripts/seed_business.py)
Seeds 6+ months of realistic denormalized business documents (orders, invoices, customers, stock).
"""

from datetime import datetime, timedelta, timezone
import uuid
from bson import ObjectId
from app.container import get_enrichment_worker
from app.infrastructure.azure.redis_cache import invalidate_company_cache
from app.infrastructure.db.mongodb import (
    business_database_writer,
    company_files_collection,
    file_connections_collection,
)
from app.modules.file_connections.models import create_connection_document
from scripts.seed_constants import ACME_ID, BHARAT_ID, PRODUCTS_CATALOG, STOCK_FIXTURES


async def seed_demo_company_files(now: datetime):
    """Seed realistic Company Files, rows, and File Connections for Acme Traders."""
    b_db = business_database_writer
    cid = ACME_ID

    await company_files_collection.delete_many({"company_id": cid})
    await file_connections_collection.delete_many({"company_id": cid})
    await b_db["company_rows"].delete_many({"company_id": cid})

    import_id = f"seed_{uuid.uuid4().hex[:8]}"
    products_id = ObjectId()
    orders_id = ObjectId()
    stock_id = ObjectId()

    products_rows = [
        {"sku": "SKU-101", "product_name": "Basmati Rice 5kg", "category": "Grains", "unit_price": 450},
        {"sku": "SKU-102", "product_name": "Organic Turmeric 500g", "category": "Spices", "unit_price": 180},
        {"sku": "SKU-103", "product_name": "Mustard Oil 1L", "category": "Oils", "unit_price": 160},
        {"sku": "SKU-104", "product_name": "Toor Dal 1kg", "category": "Pulses", "unit_price": 150},
        {"sku": "SKU-105", "product_name": "Whole Wheat Atta 10kg", "category": "Flours", "unit_price": 420},
        {"sku": "SKU-106", "product_name": "Green Cardamom 100g", "category": "Spices", "unit_price": 320},
    ]

    sales_rows = [
        {"order_id": "ORD-2001", "sku": "SKU-101", "customer_name": "Acme Retail Mumbai", "region": "West", "quantity": 25, "total_amount": 11250, "status": "completed", "order_date": (now - timedelta(days=5)).strftime("%Y-%m-%d")},
        {"order_id": "ORD-2002", "sku": "SKU-102", "customer_name": "Acme Wholesale Delhi", "region": "North", "quantity": 40, "total_amount": 7200, "status": "completed", "order_date": (now - timedelta(days=8)).strftime("%Y-%m-%d")},
        {"order_id": "ORD-2003", "sku": "SKU-103", "customer_name": "Acme Mart Bengaluru", "region": "South", "quantity": 30, "total_amount": 4800, "status": "completed", "order_date": (now - timedelta(days=12)).strftime("%Y-%m-%d")},
        {"order_id": "ORD-2004", "sku": "SKU-101", "customer_name": "Acme Wholesale Delhi", "region": "North", "quantity": 18, "total_amount": 8100, "status": "completed", "order_date": (now - timedelta(days=16)).strftime("%Y-%m-%d")},
        {"order_id": "ORD-2005", "sku": "SKU-105", "customer_name": "Acme Retail Mumbai", "region": "West", "quantity": 22, "total_amount": 9240, "status": "completed", "order_date": (now - timedelta(days=20)).strftime("%Y-%m-%d")},
        {"order_id": "ORD-2006", "sku": "SKU-104", "customer_name": "Acme Mart Bengaluru", "region": "South", "quantity": 35, "total_amount": 5250, "status": "pending", "order_date": (now - timedelta(days=24)).strftime("%Y-%m-%d")},
        {"order_id": "ORD-2007", "sku": "SKU-106", "customer_name": "Acme Retail Mumbai", "region": "West", "quantity": 15, "total_amount": 4800, "status": "completed", "order_date": (now - timedelta(days=34)).strftime("%Y-%m-%d")},
        {"order_id": "ORD-2008", "sku": "SKU-101", "customer_name": "Acme Mart Bengaluru", "region": "South", "quantity": 28, "total_amount": 12600, "status": "completed", "order_date": (now - timedelta(days=41)).strftime("%Y-%m-%d")},
    ]

    stock_rows = [
        {"sku": "SKU-101", "warehouse": "Mumbai-Central", "quantity_on_hand": 18, "reorder_threshold": 20},
        {"sku": "SKU-102", "warehouse": "Delhi-Hub", "quantity_on_hand": 120, "reorder_threshold": 30},
        {"sku": "SKU-103", "warehouse": "Mumbai-Central", "quantity_on_hand": 8, "reorder_threshold": 25},
        {"sku": "SKU-104", "warehouse": "Bengaluru-South", "quantity_on_hand": 65, "reorder_threshold": 40},
        {"sku": "SKU-105", "warehouse": "Delhi-Hub", "quantity_on_hand": 14, "reorder_threshold": 20},
        {"sku": "SKU-106", "warehouse": "Mumbai-Central", "quantity_on_hand": 45, "reorder_threshold": 15},
    ]

    files = [
        {
            "_id": products_id,
            "company_id": cid,
            "name": "Products Catalog",
            "slug": "products",
            "description": "Master product SKU catalog with categories and unit prices.",
            "original_filename": "products_catalog.csv",
            "status": "ready",
            "upload_mode": "replace",
            "row_count": len(products_rows),
            "is_demo_protected": True,
            "columns": [
                {"key": "sku", "label": "SKU", "type": "text", "hidden": False, "example": "SKU-101"},
                {"key": "product_name", "label": "Product Name", "type": "text", "hidden": False, "example": "Basmati Rice 5kg"},
                {"key": "category", "label": "Category", "type": "text", "hidden": False, "example": "Grains"},
                {"key": "unit_price", "label": "Unit Price", "type": "number", "hidden": False, "example": 450},
            ],
            "stats": {},
            "data_health": {},
            "last_import_id": import_id,
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": orders_id,
            "company_id": cid,
            "name": "Sales Orders",
            "slug": "sales_orders",
            "description": "Regional sales orders linked to products by SKU.",
            "original_filename": "sales_orders.csv",
            "status": "ready",
            "upload_mode": "replace",
            "row_count": len(sales_rows),
            "is_demo_protected": True,
            "columns": [
                {"key": "order_id", "label": "Order ID", "type": "text", "hidden": False, "example": "ORD-2001"},
                {"key": "sku", "label": "SKU", "type": "text", "hidden": False, "example": "SKU-101"},
                {"key": "customer_name", "label": "Customer Name", "type": "text", "hidden": False, "example": "Acme Retail Mumbai"},
                {"key": "region", "label": "Region", "type": "text", "hidden": False, "example": "West"},
                {"key": "quantity", "label": "Quantity", "type": "number", "hidden": False, "example": 25},
                {"key": "total_amount", "label": "Total Amount", "type": "number", "hidden": False, "example": 11250},
                {"key": "status", "label": "Status", "type": "text", "hidden": False, "example": "completed"},
                {"key": "order_date", "label": "Order Date", "type": "date", "hidden": False, "example": "2026-11-01"},
            ],
            "stats": {},
            "data_health": {},
            "last_import_id": import_id,
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": stock_id,
            "company_id": cid,
            "name": "Warehouse Stock",
            "slug": "warehouse_stock",
            "description": "Current inventory levels and reorder thresholds by SKU and warehouse.",
            "original_filename": "warehouse_stock.csv",
            "status": "ready",
            "upload_mode": "replace",
            "row_count": len(stock_rows),
            "is_demo_protected": True,
            "columns": [
                {"key": "sku", "label": "SKU", "type": "text", "hidden": False, "example": "SKU-101"},
                {"key": "warehouse", "label": "Warehouse", "type": "text", "hidden": False, "example": "Mumbai-Central"},
                {"key": "quantity_on_hand", "label": "Quantity On Hand", "type": "number", "hidden": False, "example": 18},
                {"key": "reorder_threshold", "label": "Reorder Threshold", "type": "number", "hidden": False, "example": 20},
            ],
            "stats": {},
            "data_health": {},
            "last_import_id": import_id,
            "created_at": now,
            "updated_at": now,
        },
    ]
    await company_files_collection.insert_many(files)

    row_docs = []
    for fid, rows in [(products_id, products_rows), (orders_id, sales_rows), (stock_id, stock_rows)]:
        for r in rows:
            row_docs.append({
                "company_id": cid,
                "file_id": str(fid),
                "import_id": import_id,
                "data": r,
                "updated_at": now,
            })
    await b_db["company_rows"].insert_many(row_docs)

    conn_orders = create_connection_document(
        company_id=cid,
        name="Sales Orders -> Products Catalog",
        left_file_id=str(orders_id),
        left_key="sku",
        right_file_id=str(products_id),
        right_key="sku",
        alias="product",
        cardinality="many_to_one",
        status="active",
        match_rate=1.0,
        matched_rows=len(sales_rows),
        left_rows=len(sales_rows),
        right_rows=len(products_rows),
        origin="auto",
        confidence=0.98,
        confidence_label="high",
    )
    conn_stock = create_connection_document(
        company_id=cid,
        name="Warehouse Stock -> Products Catalog",
        left_file_id=str(stock_id),
        left_key="sku",
        right_file_id=str(products_id),
        right_key="sku",
        alias="product",
        cardinality="many_to_one",
        status="active",
        match_rate=1.0,
        matched_rows=len(stock_rows),
        left_rows=len(stock_rows),
        right_rows=len(products_rows),
        origin="auto",
        confidence=0.98,
        confidence_label="high",
    )
    res1 = await file_connections_collection.insert_one(conn_orders)
    res2 = await file_connections_collection.insert_one(conn_stock)

    worker = get_enrichment_worker()
    await worker.run_enrichment(cid, str(res1.inserted_id))
    await worker.run_enrichment(cid, str(res2.inserted_id))
    await invalidate_company_cache(cid)


async def seed_business_data():
    b_db = business_database_writer
    now = datetime.now(timezone.utc)

    for cid, cname in [(ACME_ID, "Acme Traders"), (BHARAT_ID, "Bharat Foods")]:
        # Customers
        await b_db["customers"].delete_many({"company_id": cid})
        custs = [
            {"company_id": cid, "name": f"{cname} Retail Mumbai", "city": "Mumbai", "region": "West", "created_at": now - timedelta(days=200)},
            {"company_id": cid, "name": f"{cname} Wholesale Delhi", "city": "Delhi", "region": "North", "created_at": now - timedelta(days=180)},
            {"company_id": cid, "name": f"{cname} Mart Bengaluru", "city": "Bengaluru", "region": "South", "created_at": now - timedelta(days=90)},
        ]
        await b_db["customers"].insert_many(custs)

        # Products
        await b_db["products"].delete_many({"company_id": cid})
        await b_db["products"].insert_many([dict(p, company_id=cid) for p in PRODUCTS_CATALOG])

        # 6+ months of Orders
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

        # Invoices
        await b_db["invoices"].delete_many({"company_id": cid})
        invs = [
            {"company_id": cid, "invoice_number": f"INV-{cid[:4]}-001", "invoice_date": now - timedelta(days=60), "amount": 12500, "status": "paid"},
            {"company_id": cid, "invoice_number": f"INV-{cid[:4]}-002", "invoice_date": now - timedelta(days=45), "amount": 8400, "status": "overdue"},
            {"company_id": cid, "invoice_number": f"INV-{cid[:4]}-003", "invoice_date": now - timedelta(days=10), "amount": 15000, "status": "unpaid"},
        ]
        await b_db["invoices"].insert_many(invs)

        # Stock Levels
        await b_db["stock_levels"].delete_many({"company_id": cid})
        await b_db["stock_levels"].insert_many([dict(s, company_id=cid) for s in STOCK_FIXTURES])

    await seed_demo_company_files(now)
    print("[OK] Business database seeded with customers, products, orders, invoices, stock, company_files, and connections.")

