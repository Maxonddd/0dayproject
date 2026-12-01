"""
Plug-in points. Each group implements ONE class and points an environment
variable at it; nobody needs to edit another group's code.

    SENTINEL_ASSET_SOURCE      = "package.module:ClassName"  (smart city data)
    SENTINEL_RISK_SCORER       = "package.module:ClassName"  (risk assessment)
    SENTINEL_RECOVERY_PRIORITIZER = "package.module:ClassName" (recovery, role 1)
    SENTINEL_HEALTH_CHECKER    = "package.module:ClassName"  (recovery, role 2)

When a variable is not set the built-in default below is used, so the system
always runs. Exception: the recovery prioritizer defaults to the recovery
group's DependencyAwarePrioritizer (see DEFAULT_SPECS); set the variable to
"builtin" to use the built-in one. See backend/integration/examples/ for templates and INTEGRATION.md.
"""

import importlib
import logging
import os

from backend.city.city_asset import CityAsset
from backend.integration.contracts import (
    AssetDefinition,
    AssetHealth,
    RecoveryQueueItem,
    RiskAssessment,
    risk_level_for,
)


log = logging.getLogger("sentinel.integration")


# ======================================================================
# Interfaces (duck-typed: any class with these methods works)
# ======================================================================

class AssetSource:
    """Smart city data group: provide the list of city assets."""

    name = "base"

    def load_assets(self) -> list[AssetDefinition]:
        raise NotImplementedError


class RiskScorer:
    """Risk assessment group: score one event."""

    name = "base"

    def score(self, event, asset) -> RiskAssessment:
        """`event` is backend.city.city_event.CityEvent (event_type,
        telemetry, source_ip...). `asset` is backend.city.city_asset.CityAsset."""
        raise NotImplementedError


class RecoveryPrioritizer:
    """Recovery role 1: decide the order in which to recover assets."""

    name = "base"

    def prioritize(self, engine) -> list[RecoveryQueueItem]:
        """`engine` is the EnhancedCityEngine (engine.registry, engine.continuity_engine,
        engine.impact_engine, engine.containment_engine)."""
        raise NotImplementedError


class HealthChecker:
    """Recovery role 2: report the health of each asset."""

    name = "base"

    def check(self, engine) -> list[AssetHealth]:
        raise NotImplementedError


# ======================================================================
# Defaults (current behaviour of the system)
# ======================================================================

class BuiltInAssetSource(AssetSource):
    """Keeps the assets defined in backend/city/city_registry.py."""

    name = "builtin:city_registry"

    def load_assets(self):
        return None  # None = do not touch the registry


class BuiltInRiskScorer(RiskScorer):
    """Uses backend/city/city_detection_engine.py unchanged."""

    name = "builtin:city_detection_engine"

    def score(self, event, asset):
        return None  # None = keep the detection engine's result


def stage_of(asset) -> str:
    if asset.isolated:
        return "CONTAINED"
    if asset.operational_status not in ("ONLINE", "BACKUP_MODE"):
        return "OUTAGE"
    if asset.risk_score >= 30:
        return "AT_RISK"
    if asset.security_status == "RECOVERED":
        return "RECOVERED"
    return "HEALTHY"


class BuiltInRecoveryPrioritizer(RecoveryPrioritizer):
    """priority = criticality*20 + dependents*10 + risk/10; assets blocked
    by a down dependency come after the asset that blocks them.
    Same rule as frontend/src/recovery/recoveryModel.ts."""

    name = "builtin:criticality_blast_radius"

    def prioritize(self, engine):
        items = []
        for asset in engine.registry.get_all_assets():
            stage = stage_of(asset)
            if stage in ("HEALTHY", "RECOVERED"):
                continue
            dependents = engine.impact_engine.calculate_blast_radius(asset.asset_id)
            blocked_by = [
                d for d in asset.dependencies
                if not engine.continuity_engine.is_available(d)
            ]
            recommendation = engine.containment_engine.recommend_action(asset.asset_id)
            if stage == "CONTAINED":
                next_step = "Verify threat removed, then recover"
            elif recommendation in ("ACTIVATE_BACKUP_AND_ISOLATE", "ISOLATE_ASSET"):
                next_step = "Contain: " + recommendation.replace("_", " ").lower()
            elif recommendation == "MANUAL_REVIEW_REQUIRED":
                next_step = "Manual review, then restore"
            elif recommendation == "INVESTIGATE":
                next_step = "Investigate, then restore"
            else:
                next_step = "Restore service"
            if blocked_by:
                next_step = "Wait for " + ", ".join(blocked_by)
            items.append({
                "asset_id": asset.asset_id,
                "priority": asset.criticality * 20 + len(dependents) * 10 + round(asset.risk_score / 10),
                "stage": stage,
                "blocked_by": blocked_by,
                "recommendation": recommendation,
                "next_step": next_step,
            })
        items.sort(key=lambda i: (1 if i["blocked_by"] else 0, -i["priority"]))
        return [RecoveryQueueItem(rank=n + 1, **i) for n, i in enumerate(items)]


class BuiltInHealthChecker(HealthChecker):
    """Availability from the continuity engine (dependencies included)."""

    name = "builtin:continuity_engine"

    def check(self, engine):
        result = []
        for asset in engine.registry.get_all_assets():
            available = engine.continuity_engine.is_available(asset.asset_id)
            result.append(AssetHealth(
                asset_id=asset.asset_id,
                available=available,
                operational_status=asset.operational_status,
                security_status=asset.security_status,
                checks={
                    "service_online": asset.operational_status in ("ONLINE", "BACKUP_MODE"),
                    "dependencies_available": all(
                        engine.continuity_engine.is_available(d) for d in asset.dependencies
                    ),
                    "risk_below_threshold": asset.risk_score < 30,
                    "not_isolated": not asset.isolated,
                },
            ))
        return result


# ======================================================================
# Loading
# ======================================================================

SLOTS = {
    "asset_source": ("SENTINEL_ASSET_SOURCE", BuiltInAssetSource),
    "risk_scorer": ("SENTINEL_RISK_SCORER", BuiltInRiskScorer),
    "recovery_prioritizer": ("SENTINEL_RECOVERY_PRIORITIZER", BuiltInRecoveryPrioritizer),
    "health_checker": ("SENTINEL_HEALTH_CHECKER", BuiltInHealthChecker),
}

# Group plug-ins that are on by default (used when the env var is unset).
# Set the env var to "builtin" to fall back to the built-in class instead.
DEFAULT_SPECS = {
    "recovery_prioritizer": "backend.recovery_group.recovery_prioritizer:DependencyAwarePrioritizer",
}


def load_class(spec: str):
    module_name, _, class_name = spec.partition(":")
    if not module_name or not class_name:
        raise ValueError(f"Plugin spec must look like 'package.module:ClassName', got {spec!r}")
    return getattr(importlib.import_module(module_name), class_name)


class PluginRegistry:

    def __init__(self):
        self.plugins = {}
        self.errors = {}
        self.reload()

    def reload(self):
        self.plugins.clear()
        self.errors.clear()
        for slot, (env_var, default) in SLOTS.items():
            spec = os.getenv(env_var, "").strip() or DEFAULT_SPECS.get(slot, "")
            if not spec or spec.lower() == "builtin":
                self.plugins[slot] = default()
                continue
            try:
                self.plugins[slot] = load_class(spec)()
                log.info("Loaded %s plugin %s", slot, spec)
            except Exception as error:  # keep the system up, report it
                log.exception("Failed to load %s plugin %s", slot, spec)
                self.errors[slot] = f"{spec}: {error}"
                self.plugins[slot] = default()

    def __getattr__(self, slot):
        plugins = self.__dict__.get("plugins", {})
        if slot in plugins:
            return plugins[slot]
        raise AttributeError(slot)

    def describe(self):
        return {
            slot: {
                "env_var": SLOTS[slot][0],
                "active": getattr(plugin, "name", type(plugin).__name__),
                "class": f"{type(plugin).__module__}.{type(plugin).__name__}",
                "custom": not type(plugin).__name__.startswith("BuiltIn"),
                "error": self.errors.get(slot),
            }
            for slot, plugin in self.plugins.items()
        }


plugins = PluginRegistry()


# ======================================================================
# Wiring into the city engines (non-invasive)
# ======================================================================

def _as_assessment(value):
    if value is None:
        return None
    if isinstance(value, RiskAssessment):
        return value
    if isinstance(value, (int, float)):
        return RiskAssessment(risk_score=int(value))
    if isinstance(value, dict):
        return RiskAssessment(**value)
    raise TypeError("RiskScorer.score must return RiskAssessment, dict, number or None")


def apply_plugins(engine):
    """Attach the active plugins to a CityEngine instance."""

    # Asset source: replace the registry content (dependencies are kept as ids).
    definitions = plugins.asset_source.load_assets()
    if definitions:
        engine.registry.assets.clear()
        for d in definitions:
            d = d if isinstance(d, AssetDefinition) else AssetDefinition(**d)
            engine.registry.add_asset(CityAsset(
                asset_id=d.asset_id,
                name=d.name,
                asset_type=d.asset_type,
                criticality=d.criticality,
                dependencies=d.dependencies,
                backup_available=d.backup_available,
            ))

    # Risk scorer: run the original detection first (validation, defaults),
    # then let the plugin override the score.
    detector = engine.detector
    original = getattr(detector, "_original_analyze_event", detector.analyze_event)
    detector._original_analyze_event = original

    def analyze_event(event):
        event = original(event)
        asset = engine.registry.get_asset(event.asset_id)
        assessment = _as_assessment(plugins.risk_scorer.score(event, asset))
        if assessment is not None:
            event.risk_score = max(0, min(100, assessment.risk_score))
            event.risk_level = assessment.risk_level or risk_level_for(event.risk_score)
            if assessment.reasons:
                event.details = (event.details + " | " if event.details else "") + "; ".join(assessment.reasons)
        return event

    detector.analyze_event = analyze_event
    return engine
