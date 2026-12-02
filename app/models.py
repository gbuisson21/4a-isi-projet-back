"""Modèles SQLModel : correspondent aux tables de 4a-isi-projet-db/tables.sql."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from fastapi.security import OAuth2PasswordBearer
from pydantic import field_validator, model_validator
from sqlalchemy import DateTime
from sqlmodel import Field, Relationship, SQLModel
from typing import Literal


# ---------- Tables ----------

class MenuItem(SQLModel, table=True):
    """Table de liaison menus <-> products."""
    __tablename__ = "menu_items"

    id: int | None = Field(default=None, primary_key=True)
    menu_id: int = Field(foreign_key="menus.id")
    product_id: int = Field(foreign_key="products.id")
    quantity: int = 1


class Product(SQLModel, table=True):
    __tablename__ = "products"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    price_cents: int
    stock: int
    active: bool = True


class Menu(SQLModel, table=True):
    __tablename__ = "menus"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    price_cents: int
    start_date: date
    end_date: date
    active: bool = True

    products: list[Product] = Relationship(link_model=MenuItem)


class Closure(SQLModel, table=True):
    __tablename__ = "closings"

    id: int | None = Field(default=None, primary_key=True)
    closing_date: date = Field(unique=True)
    reason: str | None = None


class UserAuth(SQLModel, table=True):
    __tablename__ = "user_auth"
    id: int | None = Field(default=None, primary_key=True)
    username: str  # mail de connexion
    password_hash: str


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)

    name: str
    admin: bool
    locked: bool
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc))

    def data(self):
        return {"id": self.id, "name": self.name, "admin": self.admin, "locked": self.locked,
                "created_at": self.created_at.isoformat()}

    def user_token_data(self):
        if self.admin:
            role = "admin"
        else:
            role = "user"

        return {"id": self.id, "sub": self.name, "admin": self.admin, "locked": self.locked, "role": role}


# ---------- Modèles de réponse (format d'API.md, prix en euros) ----------

class ProductPublic(SQLModel):
    id: int
    name: str
    price: float
    stock: int

    @classmethod
    def from_db(cls, product: Product) -> "ProductPublic":
        return cls(id=product.id, name=product.name,
                   price=product.price_cents / 100, stock=product.stock)


class MenuPublic(SQLModel):
    id: int
    name: str
    price: float
    start_date: date
    end_date: date
    products: list[ProductPublic]

    @classmethod
    def from_db(cls, menu: Menu) -> "MenuPublic":
        return cls(id=menu.id, name=menu.name, price=menu.price_cents / 100,
                   start_date=menu.start_date, end_date=menu.end_date,
                   products=[ProductPublic.from_db(p) for p in menu.products])


class PlanningDay(SQLModel):
    date: date
    is_closed: bool
    closure_reason: str | None
    menus: list[MenuPublic]


class ClosurePublic(SQLModel):
    """Format `Closure` d'API.md : { id, date, reason }."""
    id: int
    date: date
    reason: str | None = None

    @classmethod
    def from_db(cls, closure: Closure) -> "ClosurePublic":
        return cls(
            id=closure.id,
            date=closure.closing_date,
            reason=closure.reason)


class Token(SQLModel):
    access_token: str
    token_type: str


class TokenData(SQLModel):
    id: int
    name: str
    admin: bool
    locked: bool


class RefreshToken(SQLModel):
    refresh_token: str
    token_type: str


class RefreshTokenData(SQLModel):
    sub: str
    typ: str


class UserRegister(SQLModel):
    username: str

    @field_validator("username")
    @classmethod
    def username_validator(cls, v):
        v = v.strip()
        if not 3 <= len(v) <= 30:
            raise ValueError("Username must be between 3 and 30 characters")
        return v


class UserLogin(SQLModel):
    username: str
    password: str


class LoginResponse(SQLModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str


class UserPublic(SQLModel):
    id: int
    username: str
    role: str
    is_locked: bool

    @classmethod
    def from_db(cls, user: User) -> "UserPublic":
        if user.admin:
            role = "admin"
        else:
            role = "user"
        return cls(id=user.id, username=user.name, role=role, is_locked=user.locked)


class UserLockInput(SQLModel):
    locked: bool


class UserChangePassword(SQLModel):
    old_password: str
    new_password: str


class RegisterResponse(SQLModel):
    id: int
    username: str
    password: str


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/user/login")


class UserPublic(SQLModel):
    id: int
    username: str
    role: str
    is_locked: bool
    created_at: datetime

    @classmethod
    def from_db(self, user: User) -> "UserPublic":
        return UserPublic(
            id=user.id,
            username=user.name,
            role="admin" if user.admin else "user",
            is_locked=user.locked,
            created_at=user.created_at,
        )


# ---------- Modèles d'entrée (format d'API.md, prix en euros) ----------

class ProductInput(SQLModel):
    name: str
    price: float
    stock: int = 0

    @field_validator("price")
    @classmethod
    def price_cents_validator(cls, v):
        if v <= 0:
            raise ValueError("Price must be greater than 0")
        return v

    @field_validator("stock")
    @classmethod
    def stock_validator(cls, v):
        if v < 0:
            raise ValueError("Stock must be greater than 0")
        return v

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name cannot be empty")
        return v


class ProductUpdateInput(SQLModel):
    name: str | None = None
    price: float | None = None

    def to_db_dict(self) -> dict:
        data = self.model_dump(exclude_unset=True)
        if "price" in data:
            data["price_cents"] = round(data.pop("price") * 100)
        return data

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v):
        if v is None: return v
        v = v.strip()
        if not v:
            raise ValueError("name cannot be empty")
        return v

    @field_validator("price")
    @classmethod
    def price_cents_validator(cls, v):
        if v is None: return v
        if v <= 0:
            raise ValueError("Price must be greater than 0")
        return v


class ProductStockUpdateInput(SQLModel):
    stock: int

    def to_db_dict(self):
        return {"stock": self.stock}

    @field_validator("stock")
    @classmethod
    def stock_validator(cls, v):
        if v < 0:
            raise ValueError("Stock must be greater than 0")
        return v


class MenuInput(SQLModel):
    name: str
    price: float
    start_date: date
    end_date: date
    product_ids: list[int]

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name cannot be empty")
        return v

    @field_validator("price")
    @classmethod
    def price_cents_validator(cls, v):
        if v <= 0:
            raise ValueError("Price must be greater than 0")
        return v

    @field_validator("product_ids")
    @classmethod
    def product_ids_validator(cls, v):
        if len(v) < 1:
            raise ValueError("There must be at least one product in the menu")
        return v

    @model_validator(mode="after")
    def date_validator(self):
        if self.start_date > self.end_date:
            raise ValueError("Start date must be before end date")
        return self


class MenuUpdateInput(SQLModel):
    name: str | None = None
    price: float | None = None
    start_date: date | None = None
    end_date: date | None = None
    product_ids: list[int] | None = None

    def to_db_dict(self):
        data = self.model_dump(exclude_unset=True)
        if "price" in data:
            data["price_cents"] = round(data.pop("price") * 100)
        return data

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        if v is None: return v
        v = v.strip()
        if not v:
            raise ValueError("name cannot be empty")
        return v

    @field_validator("price")
    @classmethod
    def price_cents_validator(cls, v):
        if v is None: return v
        if v <= 0:
            raise ValueError("Price must be greater than 0")
        return v

    @model_validator(mode="after")
    def date_validator(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("Start date must be before end date")
        return self


class ClosureInput(SQLModel):
    date: str
    reason: str | None = None

    @field_validator("date")
    @classmethod
    def closure_date_validator(cls, v):
        if date.fromisoformat(v.strip()) is None:
            raise ValueError("Closure date must be in YYYY-MM-DD format")
        return v.strip()


# ---------- Modèles reservation ----------
def utcnow() -> datetime:
    return datetime.now(timezone.utc)  # pas de .isoformat()


class Orders(SQLModel, table=True):
    __tablename__ = "orders"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int
    total_price_cents: int
    status: str = "pending"
    reservation_date: datetime
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
    )

    def to_token_data(self):
        return {
            "sub": f"{self.id}",
            "typ": "pickup"
        }


class OrdersItems(SQLModel, table=True):
    __tablename__ = "order_items"

    id: int | None = Field(default=None, primary_key=True)
    order_id: int
    product_id: int
    quantity: int
    unit_price_cents: int


class OrdersMenus(SQLModel, table=True):
    __tablename__ = "order_menu"

    id: int | None = Field(default=None, primary_key=True)
    order_id: int
    menu_id: int
    quantity: int
    unit_price_cents: int


class OrderUser(SQLModel):
    id: int
    username: str


class OrderLine(SQLModel):
    id: int
    name: str
    unit_price: float
    quantity: int

    @classmethod
    def from_product(cls, orders_items: OrdersItems, product: Product) -> "OrderLine":
        return cls(id=orders_items.product_id, name=product.name, unit_price=orders_items.unit_price_cents / 100,
                   quantity=orders_items.quantity)

    @classmethod
    def from_menu(cls, orders_menus: OrdersMenus, menu: Menu) -> "OrderLine":
        return cls(id=orders_menus.menu_id, name=menu.name, unit_price=orders_menus.unit_price_cents / 100,
                   quantity=orders_menus.quantity)


class OrderPublic(SQLModel):
    id: int
    user: OrderUser
    pickup_date: datetime
    status: str
    created_at: datetime
    products: list[OrderLine]
    menus: list[OrderLine]
    total_price: float


class OrderProductInput(SQLModel):
    product_id: int
    quantity: int

    @field_validator("quantity")
    @classmethod
    def quantity_validator(cls, v):
        if v < 1:
            raise ValueError("Quantity must be greater than 0")
        return v


class OrderMenuInput(SQLModel):
    menu_id: int
    quantity: int

    @field_validator("quantity")
    @classmethod
    def quantity_validator(cls, v):
        if v < 1:
            raise ValueError("Quantity must be greater than 0")
        return v


class OrderInput(SQLModel):
    pickup_date: datetime
    products: list[OrderProductInput]
    menus: list[OrderMenuInput]

    @field_validator("pickup_date")
    @classmethod
    def pickup_date_validator(cls, v):
        if v.tzinfo is None:
            v = v.replace(tzinfo=ZoneInfo("Europe/Paris"))
        if v < datetime.now(ZoneInfo("Europe/Paris")):
            raise ValueError("Pickup date must be in the future")
        return v.astimezone(timezone.utc)

    @model_validator(mode="after")
    def quantity_validator(self):
        if len(self.products) == 0 and len(self.menus) == 0:
            raise ValueError("There must be at least one product or one menu in the order")
        return self


class OrderTokenPublic(SQLModel):
    token: str


# Statuts possibles d'une commande (contrainte CHECK de orders.status dans tables.sql).
# « cancelled » = commande non retirée (client absent) ou refusée au comptoir.
OrderStatus = Literal["pending", "completed", "cancelled"]


class OrderCheckInput(SQLModel):
    status: Literal["completed", "cancelled"]
    order: OrderTokenPublic


class TokenOrderData(SQLModel):
    id: int
    type: str
