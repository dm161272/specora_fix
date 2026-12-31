from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pymongo import AsyncMongoClient, ReturnDocument


def now() -> str:
    return datetime.now(UTC).isoformat()


class MemoryRepository:
    """Development repository. Data is process-local and disappears on restart."""

    def __init__(self) -> None:
        self.specs: dict[str, dict[str, Any]] = {}
        self.versions: dict[str, list[dict[str, Any]]] = {}
        self.apis: dict[str, dict[str, Any]] = {}

    async def list_specs(self, offset: int, limit: int) -> tuple[list[dict], int]:
        items = sorted((x for x in self.specs.values() if not x.get("deleted_at")),
                       key=lambda x: x["updated_at"], reverse=True)
        return items[offset:offset + limit], len(items)

    async def get_spec(self, item_id: str) -> dict | None:
        item = self.specs.get(item_id)
        return item if item and not item.get("deleted_at") else None

    async def create_spec(self, value: dict) -> dict:
        stamp, item_id = now(), str(uuid4())
        record = {"id": item_id, "especificacion": value, "created_at": stamp,
                  "updated_at": stamp, "current_version": 1}
        self.specs[item_id] = record
        self.versions[item_id] = [{"version": 1, "created_at": stamp, "especificacion": value}]
        return record

    async def update_spec(self, item_id: str, value: dict) -> dict | None:
        if item_id not in self.specs or self.specs[item_id].get("deleted_at"):
            return None
        record = self.specs[item_id]
        n = record["current_version"] + 1
        record.update(especificacion=value, updated_at=now(), current_version=n)
        self.versions[item_id].append({"version": n, "created_at": record["updated_at"],
                                       "especificacion": value})
        return record

    async def delete_spec(self, item_id: str) -> bool:
        item = self.specs.get(item_id)
        if not item or item.get("deleted_at"):
            return False
        item["deleted_at"] = now()
        return True

    async def list_versions(self, item_id: str) -> list[dict]:
        return list(reversed(self.versions.get(item_id, [])))

    async def get_version(self, item_id: str, version: int) -> dict | None:
        return next((v for v in self.versions.get(item_id, []) if v["version"] == version), None)

    async def create_api(self, value: dict) -> dict:
        value = {"id": str(uuid4()), **value}
        self.apis[value["id"]] = value
        return value

    async def get_api(self, api_id: str) -> dict | None:
        return self.apis.get(api_id)

    async def list_apis(self) -> list[dict]:
        return list(self.apis.values())

    async def update_api_status(self, api_id: str, status: str) -> dict | None:
        item = self.apis.get(api_id)
        if not item:
            return None
        item["status"] = status
        return item

    async def delete_api(self, api_id: str) -> bool:
        return self.apis.pop(api_id, None) is not None


class MongoRepository:
    """MongoDB persistence for specifications, immutable versions, and API records."""

    def __init__(self, uri: str, database: str) -> None:
        self.client = AsyncMongoClient(uri)
        self.db = self.client[database]
        self.specs, self.versions, self.apis = (self.db[name] for name in
                                                ("specifications", "versions", "apis"))

    async def list_specs(self, offset: int, limit: int) -> tuple[list[dict], int]:
        query = {"deleted_at": {"$exists": False}}
        total = await self.specs.count_documents(query)
        cursor = self.specs.find(query, {"_id": 0}).sort("updated_at", -1).skip(offset).limit(limit)
        return await cursor.to_list(length=limit), total

    async def get_spec(self, item_id: str) -> dict | None:
        item = await self.specs.find_one({"id": item_id, "deleted_at": {"$exists": False}}, {"_id": 0})
        return item

    async def create_spec(self, value: dict) -> dict:
        stamp, item_id = now(), str(uuid4())
        record = {"id": item_id, "especificacion": value, "created_at": stamp,
                  "updated_at": stamp, "current_version": 1}
        await self.specs.insert_one(record)
        await self.versions.insert_one({"specification_id": item_id, "version": 1,
                                        "created_at": stamp, "especificacion": value})
        return record

    async def update_spec(self, item_id: str, value: dict) -> dict | None:
        current = await self.specs.find_one_and_update(
            {"id": item_id, "deleted_at": {"$exists": False}}, {"$set": {"especificacion": value, "updated_at": now()},
                              "$inc": {"current_version": 1}},
            return_document=ReturnDocument.AFTER,
        )
        if current is None:
            return None
        await self.versions.insert_one({"specification_id": item_id,
                                        "version": current["current_version"],
                                        "created_at": current["updated_at"],
                                        "especificacion": value})
        current.pop("_id", None)
        return current

    async def delete_spec(self, item_id: str) -> bool:
        result = await self.specs.update_one({"id": item_id, "deleted_at": {"$exists": False}},
                                             {"$set": {"deleted_at": now()}})
        return result.modified_count > 0

    async def list_versions(self, item_id: str) -> list[dict]:
        cursor = self.versions.find({"specification_id": item_id}, {"_id": 0,
                                    "specification_id": 0}).sort("version", -1)
        return await cursor.to_list(length=1000)

    async def get_version(self, item_id: str, version: int) -> dict | None:
        return await self.versions.find_one({"specification_id": item_id, "version": version},
                                            {"_id": 0, "specification_id": 0})

    async def create_api(self, value: dict) -> dict:
        value = {"id": str(uuid4()), **value}
        await self.apis.insert_one(value.copy())
        return value

    async def get_api(self, api_id: str) -> dict | None:
        return await self.apis.find_one({"id": api_id}, {"_id": 0})

    async def list_apis(self) -> list[dict]:
        return await self.apis.find({}, {"_id": 0}).to_list(length=1000)

    async def update_api_status(self, api_id: str, status: str) -> dict | None:
        item = await self.apis.find_one_and_update({"id": api_id}, {"$set": {"status": status}},
                                                   return_document=ReturnDocument.AFTER)
        if item:
            item.pop("_id", None)
        return item

    async def delete_api(self, api_id: str) -> bool:
        result = await self.apis.delete_one({"id": api_id})
        return result.deleted_count > 0


_memory = MemoryRepository()
_mongo: MongoRepository | None = None


def repository() -> MemoryRepository | MongoRepository:
    global _mongo
    uri = os.getenv("MONGODB_URI")
    if not uri:
        return _memory
    if _mongo is None:
        _mongo = MongoRepository(uri, os.getenv("MONGODB_DATABASE", "specora"))
    return _mongo
