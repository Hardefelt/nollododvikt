"""Ladda katalog från JSON (spec 3.0). Används av appen och pipelinen."""
import json
from typing import List

from catalog.schema import CatalogArchetype
from engine.catalog_model import Archetype


def load_catalog(path: str) -> List[Archetype]:
    """Läs en katalogfil (CatalogFile-schema) och konvertera till engin-archetyper."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):  # tolerant: ren lista
        items = data
    else:
        items = data["archetypes"]
    return [CatalogArchetype(**it).to_engine() for it in items]