class PermissionEngine:

    def __init__(self, response_engine):

        self.response_engine = response_engine

        self.normal_permissions = {
            "HOME",
            "PERSONAL_FILES",
            "COMPANY_FILES",
            "INTERNAL_RESOURCES"
        }

        self.restricted_permissions = {
            "HOME"
        }

    def get_permissions(self, user_id):

        if self.response_engine.is_restricted(user_id):

            return self.restricted_permissions.copy()

        return self.normal_permissions.copy()

    def has_permission(self, user_id, resource):

        permissions = self.get_permissions(user_id)

        return resource in permissions

    def get_access_status(self, user_id):

        restricted = self.response_engine.is_restricted(
            user_id
        )

        return {
            "user_id": user_id,
            "restricted": restricted,
            "access_mode": (
                "RESTRICTED" if restricted else "NORMAL"
            ),
            "allowed_resources": sorted(
                self.get_permissions(user_id)
            )
        }