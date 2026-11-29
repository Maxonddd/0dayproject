from risk.risk_engine import RiskEngine
from models.security_event import SecurityEvent
from collector.event_collector import EventCollector
from detection.detection_engine import DetectionEngine
from response.response_engine import ResponseEngine

collector = EventCollector()
detector = DetectionEngine(collector)

# Normal user
for i in range(2):
    collector.add_event(
        SecurityEvent("david", "192.168.1.20", "LOGIN_FAILED")
    )

# Suspicious user
for i in range(5):
    collector.add_event(
        SecurityEvent("admin", "192.168.1.15", "LOGIN_FAILED")
    )

# Successful login
collector.add_event(
    SecurityEvent("admin", "192.168.1.15", "LOGIN_SUCCESS")
)

print("David:", detector.detect_brute_force("david"))
print("Admin:", detector.detect_brute_force("admin"))

risk_engine = RiskEngine(detector)

for user in ["david", "admin"]:
    print(f"User: {user}")
    print(f"Risk Score: {risk_engine.calculate_risk(user)}")
    print(f"Risk Level: {risk_engine.get_risk_level(user)}")
    print()

print("Account Takeover:", detector.detect_account_takeover("admin"))

response_engine = ResponseEngine(risk_engine)

for user in ["david", "admin"]:
    print(f"User: {user}")
    print(f"Action: {response_engine.respond(user)}")
    print(f"Restricted: {response_engine.is_restricted(user)}")
    print()

print("Releasing admin...")
print(response_engine.release_user("admin"))
print("Restricted:", response_engine.is_restricted("admin"))