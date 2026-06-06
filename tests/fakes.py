"""
Lightweight in-memory MongoDB fake for testing.
Supports the PyMongo subset used by this project:
  insert_many, find (with basic filter/sort/skip/limit/projection),
  count_documents, drop.
"""
from __future__ import annotations

import re
from copy import deepcopy
from typing import Any


class FakeCollection:
    def __init__(self):
        self._docs: list[dict] = []

    # ------------------------------------------------------------------
    def insert_many(self, docs, ordered=True):
        for doc in docs:
            d = deepcopy(doc)
            self._docs.append(d)

    def drop(self):
        self._docs.clear()

    def create_index(self, *args, **kwargs):
        pass  # no-op for tests

    def count_documents(self, query: dict) -> int:
        return sum(1 for d in self._docs if _matches(d, query))

    def find(self, query: dict, projection: dict | None = None):
        results = [d for d in self._docs if _matches(d, query)]
        return FakeCursor(results, projection)


class FakeCursor:
    def __init__(self, docs: list[dict], projection: dict | None):
        self._docs = docs
        self._projection = projection or {}
        self._sort_keys: list[tuple[str, int]] = []
        self._skip_n = 0
        self._limit_n = 0

    def sort(self, key_or_list):
        if isinstance(key_or_list, list):
            self._sort_keys = key_or_list
        else:
            self._sort_keys = [key_or_list]
        return self

    def skip(self, n: int):
        self._skip_n = n
        return self

    def limit(self, n: int):
        self._limit_n = n
        return self

    def __iter__(self):
        docs = list(self._docs)

        # Apply sort (multi-key, respects direction)
        for key, direction in reversed(self._sort_keys):
            docs.sort(
                key=lambda d: (d.get(key) is None, d.get(key)),
                reverse=(direction == -1),
            )

        # Apply skip / limit
        docs = docs[self._skip_n:]
        if self._limit_n:
            docs = docs[: self._limit_n]

        # Apply projection (only exclusion of _id is used by this project)
        for doc in docs:
            d = deepcopy(doc)
            for field, include in self._projection.items():
                if include == 0 and field in d:
                    del d[field]
            yield d


class FakeDatabase:
    def __init__(self):
        self._collections: dict[str, FakeCollection] = {}

    def __getattr__(self, name: str) -> FakeCollection:
        if name not in self._collections:
            self._collections[name] = FakeCollection()
        return self._collections[name]

    def get_collection(self, name: str) -> FakeCollection:
        return getattr(self, name)


class FakeMongoClient:
    def __init__(self):
        self._dbs: dict[str, FakeDatabase] = {}

    def get_database(self, name: str) -> FakeDatabase:
        if name not in self._dbs:
            self._dbs[name] = FakeDatabase()
        return self._dbs[name]

    def close(self):
        pass


# ------------------------------------------------------------------
# Query matching helpers
# ------------------------------------------------------------------

def _matches(doc: dict, query: dict) -> bool:
    for key, condition in query.items():
        value = doc.get(key)
        if not _field_matches(value, condition):
            return False
    return True


def _field_matches(value: Any, condition: Any) -> bool:
    if not isinstance(condition, dict):
        # Equality — if value is a list, check membership (MongoDB multikey)
        if isinstance(value, list):
            return condition in value
        return value == condition

    for op, operand in condition.items():
        if op == "$elemMatch":
            if not isinstance(value, list):
                return False
            if not any(_field_matches(elem, operand) for elem in value):
                return False
        elif op == "$regex":
            flags = 0
            if condition.get("$options", "") and "i" in condition.get("$options", ""):
                flags = re.IGNORECASE
            pattern = re.compile(operand, flags)
            if not isinstance(value, str):
                return False
            if not pattern.search(value):
                return False
        elif op == "$options":
            pass  # consumed by $regex branch
        else:
            raise NotImplementedError(f"Unsupported operator: {op}")
    return True
