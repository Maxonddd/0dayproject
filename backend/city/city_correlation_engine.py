from datetime import timedelta
from uuid import uuid4


class CityCorrelationEngine:

    def __init__(self, registry):

        self.registry = registry

        self.events = []

        self.correlation_window = timedelta(
            seconds=120
        )

    def are_related(
        self,
        first_event,
        second_event
    ):

        time_difference = abs(
            first_event.timestamp
            - second_event.timestamp
        )

        if time_difference > self.correlation_window:
            return False

        if first_event.risk_score < 30:
            return False

        if second_event.risk_score < 30:
            return False

        # Same asset
        if first_event.asset_id == second_event.asset_id:
            return True

        # Shared source IP
        if (
            first_event.source_ip
            and first_event.source_ip
            == second_event.source_ip
        ):
            return True

        first_asset = self.registry.get_asset(
            first_event.asset_id
        )

        second_asset = self.registry.get_asset(
            second_event.asset_id
        )

        if first_asset is None or second_asset is None:
            return False

        # Direct infrastructure dependency
        if first_asset.asset_id in second_asset.dependencies:
            return True

        if second_asset.asset_id in first_asset.dependencies:
            return True

        return False

    def correlate(self, event):

        if event.risk_score < 30:

            self.events.append(event)

            return event

        related_events = []

        for previous_event in self.events:

            if self.are_related(
                event,
                previous_event
            ):

                related_events.append(
                    previous_event
                )

        incident_ids = {
            previous_event.incident_id

            for previous_event in related_events

            if previous_event.incident_id is not None
        }

        if len(incident_ids) == 1:

            event.incident_id = next(
                iter(incident_ids)
            )

        else:

            event.incident_id = str(uuid4())

        self.events.append(event)

        return event

    def get_incidents(self):

        incidents = {}

        for event in self.events:

            if event.incident_id is None:
                continue

            if event.incident_id not in incidents:

                incidents[event.incident_id] = []

            incidents[event.incident_id].append(
                event
            )

        return incidents