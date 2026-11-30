from datetime import datetime, timezone,date

from fastapi import HTTPException

from app.dao.menu_dao import MenuDAO
from app.dao.order_dao import OrderDao
from app.dao.product_dao import ProductDao
from app.dao.user_dao import UserDao
from app.models import OrderLine, Orders, OrderPublic, OrderUser, OrderInput, User, ProductStockUpdateInput


class OrderService:
    def __init__(self, order_dao: OrderDao, product_dao: ProductDao, menu_dao: MenuDAO, user_dao: UserDao):
        self.__order_dao = order_dao
        self.__product_dao = product_dao
        self.__menus_dao = menu_dao
        self.__user_dao = user_dao

    def get_by_id(self, item: Orders):
        products_lines = []
        menus_lines = []

        products = self.__order_dao.get_order_products(item.id)
        for p in products:

            product = self.__product_dao.get_by_id(p.product_id)
            if product:
                products_lines.append(OrderLine.from_product(p, product=product))

        menus = self.__order_dao.get_order_menus(item.id)
        for m in menus:
            menu = self.__menus_dao.get_by_id(m.menu_id)
            if menu:
                menus_lines.append(OrderLine.from_menu(m, menu=menu))

        user = self.__user_dao.get_user_by_id(item.user_id)

        return OrderPublic(id=item.id, user=OrderUser(id=user.id, username=user.name),
                           pickup_date=item.reservation_date, status=item.status,
                           created_at=item.created_at, products=products_lines, menus=menus_lines,
                           total_price=item.total_price_cents / 100)

    def get_user_orders(self, user_id: int):
        user_orders = self.__order_dao.get_order_by_user_id(user_id)
        orders = []

        user_auth = self.__user_dao.get_user_auth_by_id(user_id)

        if not user_auth:
            raise HTTPException(status_code=404, detail="User not found")

        for item in user_orders:
            if item.id:
                orders.append(self.get_by_id(item))
        return orders

    def calculate_total_price_in_cents(self, order: OrderInput) -> int:
        price = 0
        for p in order.products:
            product = self.__product_dao.get_by_id(p.product_id)
            price += product.price_cents * p.quantity

        for m in order.menus:
            menu = self.__menus_dao.get_by_id(m.menu_id)
            price += menu.price_cents * m.quantity

        return price

    def create_order(self, order: OrderInput, user: User):
        o = self.__order_dao.create_order(order, self.calculate_total_price_in_cents(order), user)

        self.__order_dao.add_products_to_order(o, order.products)

        self.__order_dao.add_menus_to_order(o, order.menus)

        self.__order_dao.update_stocks(order, False)

        return self.get_by_id(o)


    def get_all_orders(self,pickup_date:date | None, user_id:int | None, status: str | None, page: int, size: int):
        all_orders = self.__order_dao.get_all_orders(pickup_date=pickup_date, user_id=user_id, status=status, page=page, size=size)
        all_order_public = []

        for item in all_orders:
            all_order_public.append(self.get_by_id(item))

        return all_order_public