import jwt
from jwt import InvalidTokenError

from app.models import User, TokenData, Orders, TokenOrderData, RefreshTokenData
import os
import datetime
from zoneinfo import ZoneInfo

from pydantic import ValidationError

PICKUP_TIMEZONE = ZoneInfo("Europe/Paris")


class TokenService:
    def __init__(self) -> None:
        self.__secret = os.environ['SECRETJWT']
        self.ALGORITHM = "HS256"
        self.ACCESS_TOKEN_EXPIRE_MINUTES = datetime.timedelta(minutes=20)

    def create_user_token(self, user: User):
        to_encode = user.user_token_data()

        expire = datetime.datetime.now(datetime.timezone.utc) + self.ACCESS_TOKEN_EXPIRE_MINUTES

        to_encode.update({"exp": expire, "typ": "access"})

        encoded_jwt = jwt.encode(to_encode, self.__secret, algorithm=self.ALGORITHM)
        return encoded_jwt

    @classmethod
    def is_admin(cls, token: TokenData):
        return token.admin and not token.locked

    def decode_access_token(self, token: str) -> dict:
        try:
            return jwt.decode(token, self.__secret, algorithms=[self.ALGORITHM])
        except jwt.PyJWTError as exc:
            raise InvalidTokenError() from exc

    def parse_user_token(self, token: str) -> TokenData:
        payload = self.decode_access_token(token)
        try:
            username = payload.get("sub")
            user_id = payload.get("id")
            admin = payload.get("role")
            locked = payload.get("locked")

            if payload.get("typ") != "access":
                raise InvalidTokenError()
            return TokenData(id=user_id, name=username, admin=admin == "admin", locked=locked)
        except (KeyError, ValueError):
            raise InvalidTokenError()

    def create_order_token(self, order: Orders):
        to_encode = order.to_token_data()

        # Le jeton reste valable jusqu'à la fin du jour de retrait (heure de Paris).
        # reservation_date est stockée en UTC, parfois sans fuseau quand elle est relue depuis SQLite.
        pickup = order.reservation_date
        if pickup.tzinfo is None:
            pickup = pickup.replace(tzinfo=datetime.timezone.utc)
        pickup_day = pickup.astimezone(PICKUP_TIMEZONE).date()
        expire = datetime.datetime.combine(pickup_day + datetime.timedelta(days=1), datetime.time.min,
                                           tzinfo=PICKUP_TIMEZONE)

        to_encode.update({"exp": expire})

        encoded_jwt = jwt.encode(to_encode, self.__secret, algorithm=self.ALGORITHM)
        return encoded_jwt

    def parse_order_token(self, token: str) -> TokenOrderData:
        payload = self.decode_access_token(token)
        try:
            data = TokenOrderData(id=payload.get("sub"), type=payload.get("typ"))
        except (KeyError, ValueError, ValidationError):
            raise InvalidTokenError()
        # Un jeton de connexion (signé avec la même clé) ne doit pas servir de QR code
        if data.type != "pickup":
            raise InvalidTokenError()
        return data

    def create_refresh_token(self, user: User):
        expire = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30)

        to_encode = {"sub": f"{user.id}", "exp": expire, "typ": "refresh"}

        encoded_jwt = jwt.encode(to_encode, self.__secret, algorithm=self.ALGORITHM)
        return encoded_jwt

    def parse_refresh_token(self, token: str) -> RefreshTokenData:
        payload = self.decode_access_token(token)
        try:
            user_id = payload.get("sub")
            typ = payload.get("typ")

            if typ != "refresh":
                raise InvalidTokenError()

            return RefreshTokenData(sub=f"{user_id}", typ=typ)
        except (KeyError, ValueError):
            raise InvalidTokenError()
