from backend.city.city_engine import CityEngine
from backend.city.city_event import CityEvent


def test_city_scenario():

    city = CityEngine()

    print("\n=== DETECT ===")

    events = [
        CityEvent(
            asset_id="IT-001",
            event_type="UNUSUAL_CONNECTION",
            source_ip="192.0.2.50",
            telemetry={
                "packet_rate": 1500,
                "failed_connections": 12
            }
        ),

        CityEvent(
            asset_id="CAM-001",
            event_type="VIDEO_STREAM_LOST"
        ),

        CityEvent(
            asset_id="TRF-002",
            event_type="INVALID_SIGNAL_STATE",
            source_ip="192.0.2.50"
        ),

        CityEvent(
            asset_id="IOT-001",
            event_type="TELEMETRY_ANOMALY"
        )
    ]

    for event in events:

        result = city.process_event(event)

        print(
            event.asset_id,
            event.event_type,
            event.risk_score,
            event.risk_level
        )

        print(
            "Recommendation:",
            result["recommendation"]
        )

    assert events[0].risk_score == 100
    assert events[1].risk_score == 45
    assert events[2].risk_score == 65
    assert events[3].risk_score == 50

    print("\n=== ASSESS ===")

    incidents = city.get_incidents()

    assert len(incidents) == 1

    for incident in incidents:

        impact = incident["impact"]

        print("Events:", incident["event_count"])

        print(
            "Observed assets:",
            impact["observed_assets"]
        )

        print(
            "Potentially affected:",
            impact["potentially_affected_assets"]
        )

        print(
            "Exposure:",
            impact["exposure_percentage"],
            "%"
        )

        assert incident["event_count"] == 4
        assert impact["total_exposed_assets"] == 8

    print("\n=== CONTAIN ===")

    denied = city.contain_asset(
        "IT-001",
        approved=False
    )

    assert denied["executed"] is False

    containment = city.contain_asset(
        "IT-001",
        approved=True
    )

    print(containment)

    assert containment["executed"] is True
    assert containment["backup_active"] is True

    print("\n=== RECOVER ===")

    denied = city.recover_asset(
        "IT-001",
        approved=True
    )

    assert denied["recovered"] is False

    recovery = city.recover_asset(
        asset_id="IT-001",
        threat_removed=True,
        integrity_verified=True,
        health_check_passed=True,
        approved=True
    )

    print(recovery)

    assert recovery["recovered"] is True

    asset = city.registry.get_asset("IT-001")

    assert asset.operational_status == "ONLINE"
    assert asset.isolated is False
    assert asset.backup_active is False
    assert asset.risk_score == 0

    print("\nALL CITY TESTS PASSED")


if __name__ == "__main__":

    test_city_scenario()