from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .models import CatalogProduct


CATALOG_PATH = Path(__file__).parent / "data" / "catalog.json"


@lru_cache(maxsize=1)
def load_catalog() -> tuple[CatalogProduct, ...]:
    with CATALOG_PATH.open(encoding="utf-8") as catalog_file:
        rows = json.load(catalog_file)
    return tuple(CatalogProduct.model_validate(row) for row in rows)

