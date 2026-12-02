from datetime import datetime, timezone


SECTORS = {
    "MUNICIPAL_IT": "Municipal IT",
    "TRAFFIC": "Transport",
    "CCTV": "Public safety",
    "IOT": "Environment",
    "WATER": "Water",
    "POWER": "Energy",
}


class CityAsset:

    def __init__(
        self,
        asset_id,
        name,
        asset_type,
        criticality,
        dependencies=None,
        backup_available=False
    ):

        self.asset_id = asset_id
        self.name = name
        self.asset_type = asset_type
        self.criticality = criticality

        self.dependencies = (
            list(dependencies)
            if dependencies is not None
            else []
        )

        self.backup_available = backup_available

        # City-wide (macro) view: where the system is, which service
        # sector it belongs to, and roughly how many residents rely on it.
        self.district = "Central"
        self.sector = SECTORS.get(asset_type, "Other")
        self.location = ""
        self.residents_served = 0

        self.operational_status = "ONLINE"
        self.security_status = "NORMAL"

        self.risk_score = 0
        self.isolated = False
        self.backup_active = False

        self.last_updated = datetime.now(timezone.utc)

    def to_dict(self):

        return {
            "asset_id": self.asset_id,
            "name": self.name,
            "asset_type": self.asset_type,
            "criticality": self.criticality,
            "dependencies": self.dependencies,
            "backup_available": self.backup_available,
            "district": self.district,
            "sector": self.sector,
            "location": self.location,
            "residents_served": self.residents_served,
            "backup_active": self.backup_active,
            "operational_status": self.operational_status,
            "security_status": self.security_status,
            "risk_score": self.risk_score,
            "isolated": self.isolated,
            "last_updated": self.last_updated.isoformat()
        }