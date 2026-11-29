from datetime import date

from fastapi import HTTPException, Depends
from sqlmodel import select, Session

from app.dao.product_dao import ProductDao
from app.dao.menu_dao import MenuDAO

from app.models import Orders, OrdersItems, UserAuth, Product, Menu, OrdersMenus


class OrderDao:
    def __init__(self, session: Session, product_dao: ProductDao, menu_dao : MenuDAO):
        self.__session = session
        self.__product_dao = product_dao
        self.__menu_dao = menu_dao


    def get_order_by_user_id(self, user_id: int) -> list[Orders]:
        #va retourner un json liste des oder_menu et order_items

        query_orders = select(Orders).where(Orders.user_id == user_id)
        orders = self.__session.exec(query_orders).all()

        return list(orders)

    def get_product(self, product_id: int) -> Product | None:
        return self.__session.get(Product, product_id)

    def get_menu(self, menu_id: int) -> Menu | None:
            return self.__session.get(Menu, menu_id)


    def get_user_auth(self, user_id:int):
        query = select(UserAuth).where(UserAuth.id == user_id)
        return self.__session.exec(query).first()


    def get_order_products(self, order_id : int) -> list[OrdersItems]:
        query_items = select(OrdersItems).where(OrdersItems.order_id == order_id)
        orders_items = self.__session.exec(query_items).all()
        return list(orders_items)


    def get_order_menus(self, order_id : int) -> list[OrdersMenus]:
        query_menus = select(OrdersMenus).where(OrdersMenus.order_id == order_id)
        orders_menus = self.__session.exec(query_menus).all()
        return list(orders_menus)