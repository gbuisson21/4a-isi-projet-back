import jwt
from jwt import InvalidTokenError

from app.models import User, TokenData, Orders, TokenOrderData
import os
import datetime

class TokenService:
    def __init__(self) -> None:
        self.__secret = os.environ['SECRETJWT']
        self.ALGORITHM = "HS256"
        self.ACCESS_TOKEN_EXPIRE_MINUTES = datetime.timedelta(minutes=20)

    def create_user_token(self, user: User):
        to_encode = user.user_token_data()

        expire = datetime.datetime.now(datetime.timezone.utc) + self.ACCESS_TOKEN_EXPIRE_MINUTES

        to_encode.update({ "exp": expire})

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
            return TokenData(id=user_id, name=username, admin=admin == "admin", locked=locked)
        except (KeyError, ValueError):
            raise InvalidTokenError()


    def create_order_token(self, order: Orders):
        to_encode = order.to_token_data()

        expire = order.reservation_date + self.ACCESS_TOKEN_EXPIRE_MINUTES

        to_encode.update({"exp": expire})

        encoded_jwt = jwt.encode(to_encode, self.__secret, algorithm=self.ALGORITHM)
        return encoded_jwt

    def parse_order_token(self, token: str) -> TokenOrderData:
        payload = self.decode_access_token(token)
        try:
            order = payload.get("sub")
            type = payload.get("typ")

            return TokenOrderData(id=order, type=type)
        except (KeyError, ValueError):
            raise InvalidTokenError()

