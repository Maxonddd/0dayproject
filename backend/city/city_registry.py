from backend.city.city_asset import CityAsset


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
                dependencies=["IT-001"]
            )
        )

        self.add_asset(
            CityAsset(
                asset_id="CAM-002",
                name="Main Junction Camera",
                asset_type="CCTV",
                criticality=3,
                dependencies=["CAM-001", "PWR-001"]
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
                dependencies=["IOT-001"]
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