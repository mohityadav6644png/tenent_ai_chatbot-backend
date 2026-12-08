"""
Database Seeding Script (scripts/seed.py)
Seeds BrightPath Academy (primary demo tenant), Bharat Foods, users, invites, reports,
audit events, and school_data CSV datasets for full end-to-end testing.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from bson import ObjectId

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.infrastructure.db.mongodb import (
    audit_events_collection,
    close_mongodb_connection,
    connect_to_mongodb,
    conversations_collection,
    invites_collection,
    messages_collection,
    password_resets_collection,
    reports_collection,
    tenants_collection,
    users_collection,
)
from scripts.seed_business import seed_business_data
from scripts.seed_constants import (
    BHARAT_ID,
    BRIGHTPATH_ID,
    DEMO_COMPANYADMIN_HASH,
    DEMO_EMPLOYEE_HASH,
    DEMO_INVITE_HASH,
    DEMO_PASSWORD_HASH,
    DEMO_RESET_HASH,
    SUSPENDED_ID,
)


async def seed_app_data():
    await connect_to_mongodb()
    now = datetime.now(timezone.utc)

    # 1. Tenants
    tenants = [
        {"_id": BRIGHTPATH_ID, "name": "BrightPath Academy", "status": "active", "monthly_query_limit": 10000, "monthly_token_limit": 500000, "queries_month": 42, "schema_version": 1, "created_at": now},
        {"_id": BHARAT_ID, "name": "Bharat Foods", "status": "active", "monthly_query_limit": 10000, "monthly_token_limit": 500000, "queries_month": 15, "schema_version": 1, "created_at": now},
        {"_id": SUSPENDED_ID, "name": "Global Retail", "status": "suspended", "monthly_query_limit": 5000, "queries_month": 0, "schema_version": 1, "created_at": now},
    ]
    for t in tenants:
        await tenants_collection.update_one({"_id": t["_id"]}, {"$set": t}, upsert=True)

    # Remove stale legacy demo users if present from an earlier seed
    await users_collection.delete_many({"email": {"$in": ["asha@acme.in", "employee@acme.in", "superadmin@example.com"]}})

    # 2. Users (Both project credentials and Quick Demo Access accounts)
    users = [
        {"email": "owner@platform.com", "name": "Platform Owner", "role": "super_admin", "company_id": None, "password": DEMO_PASSWORD_HASH, "is_active": True, "created_at": now},
        {"email": "admin@brightpath.in", "name": "School Admin", "role": "company_admin", "company_id": BRIGHTPATH_ID, "password": DEMO_PASSWORD_HASH, "is_active": True, "created_at": now},
        {"email": "companyadmin@example.com", "name": "School Admin", "role": "company_admin", "company_id": BRIGHTPATH_ID, "password": DEMO_COMPANYADMIN_HASH, "is_active": True, "created_at": now},
        {"email": "staff@brightpath.in", "name": "BrightPath Staff", "role": "employee", "company_id": BRIGHTPATH_ID, "password": DEMO_PASSWORD_HASH, "is_active": True, "created_at": now},
        {"email": "demo@example.com", "name": "BrightPath User", "role": "employee", "company_id": BRIGHTPATH_ID, "password": DEMO_EMPLOYEE_HASH, "is_active": True, "created_at": now},
        {"email": "vikram@bharat.in", "name": "Vikram Patel", "role": "company_admin", "company_id": BHARAT_ID, "password": DEMO_PASSWORD_HASH, "is_active": True, "created_at": now},
    ]
    for u in users:
        await users_collection.update_one({"email": u["email"]}, {"$set": u}, upsert=True)

    # 3. Pending Invites
    await invites_collection.delete_many({"company_id": BRIGHTPATH_ID})
    inv_doc = {
        "_id": ObjectId("6aed88887c9b4d71857865aa"),
        "company_id": BRIGHTPATH_ID,
        "email": "newhire@brightpath.in",
        "name": "Meera Nair",
        "role": "employee",
        "token_hash": DEMO_INVITE_HASH,
        "status": "pending",
        "expires_at": now + timedelta(days=7),
        "created_at": now,
    }
    await invites_collection.insert_one(inv_doc)

    # 4. Password Resets
    emp = await users_collection.find_one({"email": "staff@brightpath.in"})
    if emp:
        await password_resets_collection.delete_many({"email": {"$in": ["staff@brightpath.in", "employee@acme.in"]}})
        await password_resets_collection.insert_one({
            "user_id": str(emp["_id"]),
            "email": "staff@brightpath.in",
            "token_hash": DEMO_RESET_HASH,
            "used": False,
            "expires_at": now + timedelta(hours=2),
            "created_at": now,
        })

    # 5. Scheduled Reports (BrightPath Academy)
    await reports_collection.delete_many({"company_id": BRIGHTPATH_ID})
    reports = [
        {"_id": ObjectId("6aed694d7c9b4d71857865ab"), "company_id": BRIGHTPATH_ID, "name": "Weekly Exam Performance", "query": "What is the average marks in each subject?", "schedule": {"frequency": "weekly", "day": "monday"}, "recipients": [{"email": "admin@brightpath.in"}], "status": "active", "created_at": now},
        {"_id": ObjectId("6aed694d7c9b4d71857865ac"), "company_id": BRIGHTPATH_ID, "name": "Pending Fee Summary", "query": "Show pending fee by class", "schedule": {"frequency": "daily", "time": "09:00"}, "recipients": [{"email": "admin@brightpath.in"}], "status": "active", "created_at": now},
        {"_id": ObjectId("6aed694d7c9b4d71857865ad"), "company_id": BRIGHTPATH_ID, "name": "Top Students Report", "query": "Who are the top 5 students by total marks?", "schedule": {"frequency": "monthly"}, "recipients": [{"email": "admin@brightpath.in"}], "status": "paused", "created_at": now},
    ]
    await reports_collection.insert_many(reports)

    # 6. Conversations & Messages
    demo_emp = await users_collection.find_one({"email": "demo@example.com"})
    for target_user, conv_oid, msg_oid in [
        (demo_emp, ObjectId("6aed79f07c9b4d71857865b1"), ObjectId("6aed79f07c9b4d71857865b2")),
        (emp, ObjectId("6aed79f07c9b4d71857865b3"), ObjectId("6aed79f07c9b4d71857865b4")),
    ]:
        if target_user:
            uid = str(target_user["_id"])
            await conversations_collection.delete_many({"user_id": uid})
            await messages_collection.delete_many({"user_id": uid})
            await conversations_collection.insert_one({
                "_id": conv_oid,
                "user_id": uid,
                "company_id": BRIGHTPATH_ID,
                "title": "How many students are in each class?",
                "created_at": now,
            })
            await messages_collection.insert_one({
                "_id": msg_oid,
                "conversation_id": str(conv_oid),
                "user_id": uid,
                "question": "How many students are in each class?",
                "decision": "answer",
                "created_at": now,
            })

    # 7. Audit Events
    await audit_events_collection.delete_many({})
    await audit_events_collection.insert_many([
        {"occurred_at": now - timedelta(hours=3), "actor": "owner@platform.com", "action": "TENANT_CREATE", "target": "BrightPath Academy", "result": "success"},
        {"occurred_at": now - timedelta(hours=2), "actor": "admin@brightpath.in", "action": "USER_INVITE", "target": "newhire@brightpath.in", "result": "success"},
        {"occurred_at": now - timedelta(minutes=45), "actor": "owner@platform.com", "action": "SCHEMA_SYNC", "target": BRIGHTPATH_ID, "result": "success"},
    ])
    print("[OK] App database seeded with BrightPath Academy tenants, users, invites, reports, and audit events.")


async def main():
    await seed_app_data()
    await seed_business_data()
    await close_mongodb_connection()


if __name__ == "__main__":
    asyncio.run(main())
