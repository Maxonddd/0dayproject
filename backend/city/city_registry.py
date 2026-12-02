from backend.city.city_asset import CityAsset


# asset -> (district, site, residents who rely on it). City of ~250,000.
SITE_INFO = {
    "IT-001": ("Central", "City Hall data center", 250000),
    "TRF-001": ("Central", "Traffic management center, City Hall", 180000),
    "TRF-002": ("West", "Main St / Herzl junction", 45000),
    "CAM-001": ("Central", "Municipal security center", 250000),
    "CAM-002": ("West", "Main St / Herzl junction, pole 3", 45000),
    "IOT-001": ("Central", "City Hall roof, comms room", 120000),
    "IOT-002": ("North", "North Park air-quality station", 30000),
    "WTR-001": ("East", "East water treatment plant", 250000),
    "PWR-001": ("West", "West District substation", 60000),
}


class CityRegistry:

    def __init__(self):

        self.assets = {}

        self.initialize_city()

    def initialize_city(self):

        self.add_asset(
            CityAsset(
                asset_id="IT-001",
                name="Municipal Core Server",
                asset_type="MUNICIPAL_IT",
                criticality=5,
                backup_available=True
            )
        )

        self.add_asset(
            CityAsset(
                asset_id="TRF-001",
                name="Traffic Control Center",
                asset_type="TRAFFIC",
                criticality=5,
                dependencies=["IT-001"],
                backup_available=True
            )
        )

        self.add_asset(
            CityAsset(
                asset_id="TRF-002",
                name="Main Junction Controller",
                asset_type="TRAFFIC",
                criticality=5,
                dependencies=["TRF-001", "PWR-001"],
                backup_available=True
            )
        )

        self.add_asset(
            CityAsset(
                asset_id="CAM-001",
                name="CCTV Control Center",
                asset_type="CCTV",
                criticality=4,
                dependencies=["IT-001"],
                backup_available=True
            )
        )

        self.add_asset(
            CityAsset(
                asset_id="CAM-002",
                name="Main Junction Camera",
                asset_type="CCTV",
                criticality=3,
                dependencies=["CAM-001", "PWR-001"],
                backup_available=True
            )
        )

        self.add_asset(
            CityAsset(
                asset_id="IOT-001",
                name="Municipal IoT Gateway",
                asset_type="IOT",
                criticality=4,
                dependencies=["IT-001"],
                backup_available=True
            )
        )

        self.add_asset(
            CityAsset(
                asset_id="IOT-002",
                name="Environmental Sensor",
                asset_type="IOT",
                criticality=2,
                dependencies=["IOT-001"],
                backup_available=True
            )
        )

        self.add_asset(
            CityAsset(
                asset_id="WTR-001",
                name="Water Control Center",
                asset_type="WATER",
                criticality=5,
                dependencies=["IT-001"],
                backup_available=True
            )
        )

        # Feeds the Main St / Herzl junction (signals and camera)
        self.add_asset(
            CityAsset(
                asset_id="PWR-001",
                name="West District Substation",
                asset_type="POWER",
                criticality=5,
                backup_available=True
            )
        )

        for asset_id, (district, location, served) in SITE_INFO.items():
            asset = self.assets.get(asset_id)
            if asset is not None:
                asset.district = district
                asset.location = location
                asset.residents_served = served

    def add_asset(self, asset):

        self.assets[asset.asset_id] = asset

    def get_asset(self, asset_id):

        return self.assets.get(asset_id)

    def get_all_assets(self):

        return list(self.assets.values())

    def get_dependents(self, asset_id):

        result = []

        for asset in self.assets.values():

            if asset_id in asset.dependencies:

                result.append(asset)

        return result

    def to_dict(self):

        result = []

        for asset in self.assets.values():

            result.append(asset.to_dict())

        return result