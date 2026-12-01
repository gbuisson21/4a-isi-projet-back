from datetime import datetime, timezone,date

from fastapi import HTTPException
from jwt import InvalidTokenError

from app.dao.menu_dao import MenuDAO
from app.dao.order_dao import OrderDao
from app.dao.product_dao import ProductDao
from app.dao.user_dao import UserDao
from app.models import OrderLine, OrderPublic, OrderUser, OrderInput, User, OrderTokenPublic, TokenOrderData, \
    OrderCheckInput
from app.models import OrderProductInput, OrderMenuInput
from app.services.token_service import TokenService, PICKUP_TIMEZONE


def pickup_day(value: datetime) -> date:
    """Jour de retrait (heure de Paris) d'une date stockée en UTC, avec ou sans fuseau."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(PICKUP_TIMEZONE).date()


def today_in_paris() -> date:
    return datetime.now(PICKUP_TIMEZONE).date()


class OrderService:
    def __init__(self, order_dao: OrderDao, product_dao: ProductDao, menu_dao: MenuDAO, user_dao: UserDao,
                 token_service: TokenService):
        self.__order_dao = order_dao
        self.__product_dao = product_dao
        self.__menus_dao = menu_dao
        self.__user_dao = user_dao
        self.__token_service = token_service

    def get_by_id(self, order_id: int) -> OrderPublic:
        order = self.__order_dao.get_by_id(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")

        products_lines = []
        for p in self.__order_dao.get_order_products(order.id):
            product = self.__product_dao.get_by_id(p.product_id)
            if product:
                products_lines.append(OrderLine.from_product(p, product=product))

        menus_lines = []
        for m in self.__order_dao.get_order_menus(order.id):
            menu = self.__menus_dao.get_by_id(m.menu_id)
            if menu:
                menus_lines.append(OrderLine.from_menu(m, menu=menu))

        user = self.__user_dao.get_user_by_id(order.user_id)

        return OrderPublic(
            id=order.id,
            user=OrderUser(id=user.id, username=user.name),
            pickup_date=order.reservation_date,
            status=order.status,
            created_at=order.created_at,
            products=products_lines,
            menus=menus_lines,
            total_price=order.total_price_cents / 100,
        )

    def get_user_orders(self, user_id: int, status: str | None = None):
        user_orders = self.__order_dao.get_order_by_user_id(user_id, status)
        orders = []

        user_auth = self.__user_dao.get_user_auth_by_id(user_id)

        if not user_auth:
            raise HTTPException(status_code=404, detail="User not found")

        for item in user_orders:
            if item.id:
                orders.append(self.get_by_id(item.id))
        return orders

    def calculate_total_price_in_cents(self, order: OrderInput) -> int:
        price = 0
        for p in order.products:
            product = self.__product_dao.get_db_by_id(p.product_id)
            price += product.price_cents * p.quantity

        for m in order.menus:
            menu = self.__menus_dao.get_by_id(m.menu_id)
            price += menu.price_cents * m.quantity

        return price

    def validate_new_order(self, order: OrderInput):
        """Vérifie qu'une commande peut être passée, AVANT de toucher à la base :
        date (pas passée, pas un jour de fermeture), menus disponibles ce jour-là, produits existants,
        lignes en double et stock suffisant (produits commandés seuls + produits des menus)."""
        day = pickup_day(order.pickup_date)

        if day < today_in_paris():
            raise HTTPException(status_code=400, detail="The pickup date is in the past")
        if self.__order_dao.is_closed(day):
            raise HTTPException(status_code=400, detail="The Kfet is closed on the pickup date")

        # Une même ligne deux fois violerait la contrainte UNIQUE (order_id, product_id / menu_id)
        product_ids = [p.product_id for p in order.products]
        menu_ids = [m.menu_id for m in order.menus]
        if len(set(product_ids)) != len(product_ids) or len(set(menu_ids)) != len(menu_ids):
            raise HTTPException(status_code=400, detail="The same product or menu appears twice in the order")

        needed: dict[int, int] = {}  # id produit -> quantité totale à retirer du stock
        for p in order.products:
            self.__product_dao.get_db_by_id(p.product_id)  # 404 si inexistant ou supprimé
            needed[p.product_id] = needed.get(p.product_id, 0) + p.quantity

        for m in order.menus:
            menu = self.__menus_dao.get_by_id(m.menu_id)  # 404 si inexistant ou supprimé
            if not menu.start_date <= day <= menu.end_date:
                raise HTTPException(status_code=400, detail=f"The menu '{menu.name}' is not available on the pickup date")
            for product in menu.products:
                needed[product.id] = needed.get(product.id, 0) + m.quantity

        for product_id, quantity in needed.items():
            product = self.__product_dao.get_db_by_id(product_id)
            if product.stock < quantity:
                raise HTTPException(status_code=400,
                                    detail=f"Not enough stock for '{product.name}' ({product.stock} left)")

    def create_order(self, order: OrderInput, user: User):
        self.validate_new_order(order)

        o = self.__order_dao.create_order(order, self.calculate_total_price_in_cents(order), user)

        self.__order_dao.add_products_to_order(o, order.products)

        self.__order_dao.add_menus_to_order(o, order.menus)

        self.__order_dao.update_stocks(products=order.products, menus=order.menus, restore=False)

        return self.get_by_id(o.id)

    def delete_order(self, order_id, user):
        order = self.get_by_id(order_id)
        if order.user.id != user.id:
            raise HTTPException(status_code=403, detail="You are not authorized to delete this order")

        if order.status != "pending":
            raise HTTPException(status_code=400, detail="Only a pending order can be cancelled")

        # Annulation possible jusqu'à la fin du jour de retrait (heure de Paris)
        if pickup_day(order.pickup_date) < today_in_paris():
            raise HTTPException(status_code=400, detail="The pickup date is passed")

        self.__order_dao.delete(order_id)
        self.__order_dao.update_stocks(
            products=[OrderProductInput(product_id=p.id, quantity=p.quantity) for p in order.products],
            menus=[OrderMenuInput(menu_id=m.id, quantity=m.quantity) for m in order.menus],
            restore=True,
        )

    def delete_order_by_admin(self, order_id):
        order = self.get_by_id(order_id)


        self.__order_dao.delete(order_id)


        if order.status == "pending":
            self.__order_dao.update_stocks(
                products=[OrderProductInput(product_id=p.id, quantity=p.quantity) for p in order.products],
                menus=[OrderMenuInput(menu_id=m.id, quantity=m.quantity) for m in order.menus],
                restore=True,
            )

    def get_all_orders(self,pickup_date:date | None, user_id:int | None, status: str | None, page: int, size: int):
        all_orders = self.__order_dao.get_all_orders(pickup_date=pickup_date, user_id=user_id, status=status, page=page, size=size)
        all_order_public = []

        for item in all_orders:
            if item.id:
                all_order_public.append(self.get_by_id(item.id))
        return all_order_public


    def check_order(self, check: OrderCheckInput):
        try:
            order_data = self.__token_service.parse_order_token(check.order.token)
        except InvalidTokenError:
            # Jeton illisible, falsifié, expiré ou qui n'est pas un QR de commande
            raise HTTPException(status_code=400, detail="Invalid or expired QR code")

        order = self.get_by_id(order_data.id)

        if order.status != "pending":
            raise HTTPException(status_code=400, detail="Order is not pending anymore")

        self.__order_dao.update_status(order_data.id, check.status)

        return self.get_by_id(order_data.id)

    def get_qrcode(self, user: User, order_id: int):
        order = self.__order_dao.get_by_id(order_id)

        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        if order.user_id != user.id:
            raise HTTPException(status_code=403, detail="You are not authorized to view this order")

        token = self.__token_service.create_order_token(order)

        return OrderTokenPublic(token=token)

    def verify_order(self, token: OrderTokenPublic):
        data: TokenOrderData = self.__token_service.parse_order_token(token.token)
        order = self.__order_dao.get_by_id(data.id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        order = self.__order_dao.check_order(order)
        return order

    def set_no_show(self, order_id: int) -> OrderPublic:
        """Le client n'est pas venu : la commande passe en « cancelled ».
        (La base n'accepte pas de statut « no_show » : CHECK sur orders.status dans tables.sql.)"""
        order = self.get_by_id(order_id)  # 404 si elle n'existe pas

        if order.status != "pending":
            raise HTTPException(status_code=400, detail="Order is not pending anymore")

        self.__order_dao.update_status(order_id, "cancelled")
        return self.get_by_id(order_id)