from sqlmodel import select, Session

from app.models import Orders, OrdersItems, OrdersMenus, OrderInput, OrderProductInput, \
    OrderMenuInput


class OrderDao:
    def __init__(self, session: Session):
        self.__session = session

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

    def create_order(self, order: OrderInput, totalPrice: int) -> Orders:
        new_order = Orders(user_id=order.user_id, reservation_date=order.pickup_date, status="pending",
                           total_price_cents=order.total_price_cents)
        self.__session.add(new_order)
        self.__session.commit()
        self.__session.refresh(new_order)
        return new_order

    def add_products_to_order(self, o: Orders, products: list[OrderProductInput]):
        for p in products:
            new_order_item = OrdersItems(order_id=o.id, product_id=p.product_id, quantity=p.quantity)
            self.__session.add(new_order_item)
        self.__session.commit()
        self.__session.refresh(o)

    def add_menus_to_order(self, o: Orders, menus: list[OrderMenuInput]):
        for m in menus:
            new_order_menu = OrdersMenus(order_id=o.id, menu_id=m.menu_id, quantity=m.quantity)
            self.__session.add(new_order_menu)
        self.__session.commit()
        self.__session.refresh(o)

    def update_stocks(self, o: OrderInput):
        for p in o.products:
            product = self.__product_dao.get_by_id(p.product_id)
            stock_update = ProductStockUpdateInput(stock=product.stock - p.quantity)
            self.__product_dao.update_stock(p.product_id, stock_update)

        for m in o.menus:
            menu = self.__menus_dao.get_by_id(m.menu_id)

            for p in menu.products:
                product = self.__product_dao.get_by_id(p.id)
                stock_update = ProductStockUpdateInput(stock=product.stock - 1)
                self.__product_dao.update_stock(p.id, stock_update)
