from fastapi import HTTPException
from sqlmodel import select, Session, col

from app.models import Product, ProductPublic, ProductInput, ProductUpdateInput, ProductStockUpdateInput, Menu


class ProductDao:
    def __init__(self, session: Session):
        self.__session = session

    def get_all(self, page: int = 0, size: int = 15):
        """Liste les produits actifs avec leur stock."""
        products = self.__session.exec(
            select(Product).where(Product.active == True).limit(size).offset(size * page).order_by(
                Product.id)).all()  # noqa: E712
        return [ProductPublic.from_db(product) for product in products]

    def get_by_id(self, product_id: int) -> Product:
        """Détail d'un produit."""
        return ProductPublic.from_db(self.get_db_by_id(product_id))

    def get_db_by_id(self, product_id: int) -> Product:
        """Produit actif de la table (pour les relations, ex. produits d'un menu) ; 404 sinon."""
        product = self.__session.get(Product, product_id)
        if product is None or not product.active:
            raise HTTPException(status_code=404, detail="Product not found")
        return product

    def create_product(self, product: ProductInput) -> ProductPublic:
        product_with_id = Product(name=product.name, price_cents=round(product.price * 100), stock=product.stock)
        self.__session.add(product_with_id)
        self.__session.commit()

        return ProductPublic.from_db(product_with_id)

    def update_product(self, id_product: int, product: ProductUpdateInput):
        db_product = self.get_db_by_id(id_product)  # 404 si absent ou supprimé

        product_data = product.to_db_dict()

        db_product.sqlmodel_update(product_data)
        self.__session.add(db_product)
        self.__session.commit()
        self.__session.refresh(db_product)
        return ProductPublic.from_db(db_product)

    def delete_product(self, product_id: int):
        """Suppression « douce » : le produit passe en active = 0.

        Il disparaît du catalogue (toutes les lectures filtrent sur active) mais reste en base,
        car les commandes passées (order_items) y font référence : un vrai DELETE serait
        refusé par la clé étrangère (erreur 500).
        """
        product = self.get_db_by_id(product_id)  # 404 si absent ou déjà supprimé

        # TODO Check si le produit est dans une réservation en attente (409, cf. API.md)
        menus_with_product_query = select(Menu).where(Menu.active == True,  # noqa: E712
                                                      col(Menu.products).any(Product.id == product_id))
        menus_with_product = self.__session.exec(menus_with_product_query).all()

        if len(menus_with_product) > 0:
            raise HTTPException(status_code=409, detail="Product used in menus, please first remove those menus")

        product.active = False
        self.__session.add(product)
        self.__session.commit()
        return True

    def update_stock(self, product_id: int, product_stock: ProductStockUpdateInput):
        db_product = self.get_db_by_id(product_id)  # 404 si absent ou supprimé

        product_data = product_stock.to_db_dict()

        db_product.sqlmodel_update(product_data)
        self.__session.add(db_product)
        self.__session.commit()
        self.__session.refresh(db_product)
        return ProductPublic.from_db(db_product)
