import os
import jwt

from datetime import datetime, timedelta, timezone
from pwdlib import PasswordHash


class AuthManager:

    def __init__(self):

        self.secret_key = os.getenv("JWT_SECRET_KEY")

        if not self.secret_key:
            raise RuntimeError(
                "JWT_SECRET_KEY is not configured"
            )

        self.algorithm = "HS256"
        self.token_expiration = 60

        self.password_hash = PasswordHash.recommended()


    def hash_password(self, password):

        return self.password_hash.hash(password)


    def verify_password(self, password, hashed_password):

        return self.password_hash.verify(
            password,
            hashed_password
        )


    def create_token(self, user_id, role):

        if role not in (
            "SYSTEM_ADMIN",
            "SOC_ANALYST",
            "ASSET_OPERATOR",
            "ASSET_OWNER"
        ):
            raise ValueError("Invalid user role")

        now = datetime.now(timezone.utc)

        payload = {
            "sub": user_id,
            "role": role,
            "iat": now,
            "exp": now + timedelta(
                minutes=self.token_expiration
            )
        }

        return jwt.encode(
            payload,
            self.secret_key,
            algorithm=self.algorithm
        )


    def verify_token(self, token):

        try:

            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
                options={
                    "require": [
                        "sub",
                        "role",
                        "iat",
                        "exp"
                    ]
                }
            )

            if payload["role"] not in (
            "SYSTEM_ADMIN",
            "SOC_ANALYST",
            "ASSET_OPERATOR",
            "ASSET_OWNER"
        ):
                return None

            return payload

        except jwt.InvalidTokenError:

            return None