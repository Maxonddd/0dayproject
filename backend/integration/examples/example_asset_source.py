"""
TEMPLATE for the smart city data group.

Load the city's assets from your own data (JSON file, DB, CSV...) and start
the backend with:

    SENTINEL_ASSET_SOURCE=backend.integration.examples.example_asset_source:JsonAssetSource
    SENTINEL_ASSETS_FILE=path/to/assets.json      (optional, default: scenarios/city_assets.json)

Every item must match AssetDefinition (see GET /integration/contracts).
"""

import json
import os
from pathlib import Path

from backend.integration.contracts import AssetDefinition
from backend.integration.plugins import AssetSource


ROOT = Path(__file__).resolve().parents[3]


class JsonAssetSource(AssetSource):

    name = "example:json_file"

    def load_assets(self):
        path = Path(os.getenv("SENTINEL_ASSETS_FILE", ROOT / "scenarios" / "city_assets.json"))
        data = json.loads(path.read_text(encoding="utf-8"))
        assets = [AssetDefinition(**item) for item in data]
        ids = {a.asset_id for a in assets}
        for a in assets:
            missing = [d for d in a.dependencies if d not in ids]
            if missing:
                raise ValueError(f"{a.asset_id} depends on unknown assets {missing}")
        return assets
