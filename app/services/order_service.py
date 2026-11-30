from datetime import datetime, timezone,date

from fastapi import HTTPException

from app.dao.menu_dao import MenuDAO
from app.dao.order_dao import OrderDao
from app.dao.product_dao import ProductDao
from app.dao.user_dao import UserDao
from app.models import OrderLine, OrderPublic, OrderUser, OrderInput, User, OrderTokenPublic, TokenOrderData, \
    OrderCheckInput
from app.models import OrderProductInput, OrderMenuInput
from app.services.token_service import TokenService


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

    def get_user_orders(self, user_id: int):
        user_orders = self.__order_dao.get_order_by_user_id(user_id)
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

    def create_order(self, order: OrderInput, user: User):
        o = self.__order_dao.create_order(order, self.calculate_total_price_in_cents(order), user)

        self.__order_dao.add_products_to_order(o, order.products)

        self.__order_dao.add_menus_to_order(o, order.menus)

        self.__order_dao.update_stocks(products=order.products, menus=order.menus, restore=False)

        return self.get_by_id(o.id)

    def delete_order(self, order_id, user):
        order = self.get_by_id(order_id)
        if order.user.id != user.id:
            raise HTTPException(status_code=403, detail="You are not authorized to delete this order")

        if order.pickup_date < datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="You cannot delete an order that is waiting for you")

        self.__order_dao.delete(order_id)
        self.__order_dao.update_stocks(
            products=[OrderProductInput(product_id=p.id, quantity=p.quantity) for p in order.products],
            menus=[OrderMenuInput(menu_id=m.id, quantity=m.quantity) for m in order.menus],
            restore=True,
        )
        self.__order_dao.delete(order_id)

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
        order_data = self.__token_service.parse_order_token(check.order.token)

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

    def set_no_show(self, order_id):
        order = self.get_by_id(order_id)

        if not order:
            raise HTTPException(status_code=404, detail="Order not found")


        return self.__order_dao.no_show(order)