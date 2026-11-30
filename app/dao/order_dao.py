from datetime import date, datetime, time, timedelta, timezone
from fastapi import HTTPException

from sqlmodel import select, Session

from app.dao.menu_dao import MenuDAO
from app.dao.product_dao import ProductDao
from app.models import OrdersItems, OrdersMenus, OrderInput, OrderProductInput, Orders, OrderMenuInput, \
    ProductStockUpdateInput, User


class OrderDao:
    def __init__(self, session: Session, product_dao: ProductDao, menu_dao: MenuDAO):
        self.__session = session
        self.__product_dao = product_dao
        self.__menus_dao = menu_dao

    def get_order_by_user_id(self, user_id: int) -> list[Orders]:
        # va retourner un json liste des oder_menu et order_items

        query_orders = select(Orders).where(Orders.user_id == user_id)
        orders = self.__session.exec(query_orders).all()

        return list(orders)

    def get_order_products(self, order_id: int) -> list[OrdersItems]:
        query_items = select(OrdersItems).where(OrdersItems.order_id == order_id)
        orders_items = self.__session.exec(query_items).all()
        return list(orders_items)

    def get_order_menus(self, order_id: int) -> list[OrdersMenus]:
        query_menus = select(OrdersMenus).where(OrdersMenus.order_id == order_id)
        orders_menus = self.__session.exec(query_menus).all()
        return list(orders_menus)

    def create_order(self, order: OrderInput, totalPrice: int, user: User) -> Orders:
        new_order = Orders(user_id=user.id, reservation_date=order.pickup_date, status="pending",
                           total_price_cents=totalPrice)
        self.__session.add(new_order)
        self.__session.commit()
        self.__session.refresh(new_order)
        return new_order

    def add_products_to_order(self, o: Orders, products: list[OrderProductInput]):
        for p in products:
            prod = self.__product_dao.get_db_by_id(p.product_id)
            new_order_item = OrdersItems(order_id=o.id, product_id=p.product_id, quantity=p.quantity,
                                         unit_price_cents=prod.price_cents)
            self.__session.add(new_order_item)
        self.__session.commit()
        self.__session.refresh(o)

    def add_menus_to_order(self, o: Orders, menus: list[OrderMenuInput]):
        for m in menus:
            menu = self.__menus_dao.get_by_id(m.menu_id)
            new_order_menu = OrdersMenus(order_id=o.id, menu_id=m.menu_id, quantity=m.quantity,
                                         unit_price_cents=menu.price_cents)
            self.__session.add(new_order_menu)
        self.__session.commit()
        self.__session.refresh(o)

    def update_stocks(self, products: list[OrderProductInput], menus: list[OrderMenuInput], restore: bool):
        for p in products:
            product = self.__product_dao.get_by_id(p.product_id)
            if restore:
                stock = product.stock + p.quantity
            else:
                stock = product.stock - p.quantity
            stock_update = ProductStockUpdateInput(stock=stock)
            self.__product_dao.update_stock(p.product_id, stock_update)

        for m in menus:
            menu = self.__menus_dao.get_by_id(m.menu_id)

            for p in menu.products:
                product = self.__product_dao.get_by_id(p.id)
                if restore:
                    stock = product.stock + 1
                else:
                    stock = product.stock - 1
                stock_update = ProductStockUpdateInput(stock=stock)
                self.__product_dao.update_stock(p.id, stock_update)

    def delete(self, order_id):
        order = self.__session.get(Orders, order_id)
        if order:
            self.__session.delete(order)
            self.__session.commit()

            for p in self.get_order_products(order.id):
                product = self.__product_dao.get_by_id(p.product_id)
                stock_update = ProductStockUpdateInput(stock=product.stock - p.quantity)
                self.__product_dao.update_stock(p.product_id, stock_update)

            for m in self.get_order_menus(order.id):
                menu = self.__menus_dao.get_by_id(m.menu_id)

                for p in menu.products:
                    product = self.__product_dao.get_by_id(p.id)
                    stock_update = ProductStockUpdateInput(stock=product.stock - 1)
                    self.__product_dao.update_stock(p.id, stock_update)

    def get_by_id(self, order_id):
        query = select(Orders).where(Orders.id == order_id)
        order = self.__session.exec(query).first()
        return order

    def get_all_orders(self,pickup_date:date | None, user_id:int | None, status: str | None, page: int, size: int)-> list[Orders] :

        query = select(Orders)  # noqa: E712

        if pickup_date is not None:
            #permet de transformer un date en datetime
            start = datetime.combine(pickup_date, time.min, tzinfo=timezone.utc)
            end = start + timedelta(days=1)


            query = query.where(Orders.reservation_date >= start, Orders.reservation_date < end)
        if user_id is not None:
            query = query.where(Orders.user_id == user_id)
        if status is not None:
            query = query.where(Orders.status == status)

        query = query.limit(size).offset(size * page)
        orders = self.__session.exec(query).all()

        return list(orders)


    def update_status(self, order_id: int, status: str):
        order = self.get_by_id(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        order.status = status
        self.__session.add(order)
        self.__session.commit()