from app.models import OrderLine, OrderPublic, OrderUser
from fastapi import HTTPException

from app.dao.order_dao import OrderDao
from app.models import OrderLine

from datetime import date, datetime


class OrderService:
    def __init__(self, dao: OrderDao):
        self.__dao = dao

    def get_user_orders(self, user_id : int):
        user_orders = self.__dao.get_order_by_user_id(user_id)
        orders = []

        user_auth = self.__dao.get_user_auth(user_id=user_id)

        if not user_auth:
            raise HTTPException(status_code=404, detail="User not found")
        
        user = OrderUser(id=user_id, username=user_auth.username)

        for item in user_orders:
            if item.id:

                products_lines = []
                menus_lines = []
            
                products = self.__dao.get_order_products(item.id)
                for p in products:

                    product = self.__dao.get_product(p.product_id)
                    if product:
                        products_lines.append(OrderLine.from_product(p, product=product))


                menus = self.__dao.get_order_menus(item.id)
                for m in menus:
                    menu = self.__dao.get_menu(m.menu_id)
                    if menu:
                        menus_lines.append(OrderLine.from_menu(m, menu=menu))


                orders.append(OrderPublic(id=item.id, user=user, pickup_date=item.reservation_date, status=item.status, created_at=item.created_at, products=products_lines, menus=menus_lines, total_price=item.total_price_cents/100))
        return orders