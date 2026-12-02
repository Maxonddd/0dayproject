
class ResponseEngine:

    def __init__(self, risk_engine, db):
        self.risk_engine = risk_engine
        self.db = db
        self.restricted_users = self.db.load_restrictions()

    def respond(
        self,
        user_id,
        allow_restriction=True,
        source=None
    ):

        if source == "AUTHENTICATION":
            account = self.db.get_user(user_id)
            allow_restriction = (
                account is not None
                and account["role"] in (
                    "ASSET_OWNER", "ASSET_OPERATOR"
                )
                and self.risk_engine.calculate_risk(
                    user_id, source
                ) >= 80
            )
        elif source != "SIMULATOR":
            allow_restriction = False

        level = self.risk_engine.get_risk_level(
            user_id,
            source
        )

        if user_id in self.restricted_users:
            return "ALREADY_RESTRICTED"

        if level == "HIGH":

            if not allow_restriction:
                return "ALERT"

            score = self.risk_engine.calculate_risk(
                user_id,
                source
            )

            self.db.save_restriction(user_id)
            self.restricted_users.add(user_id)

            self.db.save_audit_log(
                user_id=user_id,
                action="USER_RESTRICTED",
                source="AUTOMATED",
                reason=f"High risk detected. Risk score: {score}"
            )

            return "RESTRICTED"

        elif level == "MEDIUM":
            return "ALERT"

        return "MONITOR"

    def is_restricted(self, user_id):
        return user_id in self.restricted_users

    def release_user(self, user_id):

        if self.is_restricted(user_id):

            self.db.remove_restriction(user_id)
            self.restricted_users.remove(user_id)

            self.db.save_audit_log(
                user_id=user_id,
                action="USER_RELEASED",
                source="MANUAL",
                reason="Manual release requested"
            )

            return True

        return False
