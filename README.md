# 4a-isi-projet-back

Back-end de **Pol-eat-heck** : application web de menus à la semaine avec système de réservation (retrait et paiement sur place).
API REST en **Python / FastAPI**, base de données **SQLite** (via SQLModel), front-end statique servi par le back.

## Équipe

| Membre            | GitHub                                       |
|-------------------|----------------------------------------------|
| _Gaspard Buisson_ | [@gbuisson21](https://github.com/gbuisson21) |
| _Arthur Normand_  | [@anrmd](https://github.com/anrmd)           |
| _Sacha Lauret_    | [@casahdev](https://github.com/CasahDev)     |

Enseignant : [@esirem-chassel](https://github.com/esirem-chassel)

## Dépôts du projet

| Partie                                      | Dépôt                                                                               |
|---------------------------------------------|-------------------------------------------------------------------------------------|
| Base de données (SQLite, schéma et données) | [4a-isi-projet-db](https://github.com/gbuisson21/4a-isi-projet-db)                  |
| Front-end (HTML / CSS / JS)                 | [4a-isi-projet-front](https://github.com/gbuisson21/4a-isi-projet-front)            |
| Back-end (FastAPI)                          | [4a-isi-projet-back](https://github.com/gbuisson21/4a-isi-projet-back) _(ce dépôt)_ |

Le contrat d'API entre le front et le back est décrit dans [`API.md`](./API.md).

## Fonctionnalités

- Consultation des produits, menus et planning **sans connexion**.
- Compte utilisateur (connexion par nom d'utilisateur et mot de passe, changement de mot de passe) ; seuls les utilisateurs connectés peuvent réserver.
- Réservation de produits et de menus, retrait avec **QR code** (jeton signé) vérifié par un administrateur.
- Administrateurs : gestion des produits, du stock, des menus (disponibilité sur un jour ou une période), des jours de fermeture, des commandes, blocage de comptes.
- Le paiement n'est pas géré : il se fait directement au retrait.
- Création d'un compte administrateur **uniquement en ligne de commande**.

## Lancer le projet

Les trois dépôts doivent être clonés **côte à côte** : le back lit le schéma dans `../4a-isi-projet-db` et sert le front depuis `../4a-isi-projet-front` (chemins modifiables par variables d'environnement, voir `app/config.py`).

```bash
git clone https://github.com/gbuisson21/4a-isi-projet-db.git
git clone https://github.com/gbuisson21/4a-isi-projet-front.git
git clone https://github.com/gbuisson21/4a-isi-projet-back.git
cd 4a-isi-projet-back

python -m venv .venv
source .venv/bin/activate          # Windows (Git Bash) : source .venv/Scripts/activate
pip install -r requirements.txt

cp .env.example .env               # puis renseigner SECRETJWT et DEV
uvicorn app.main:app --reload
```

- Application (front) : <http://localhost:8000/>
- API : <http://localhost:8000/api>
- Swagger : <http://localhost:8000/docs> (en mode `DEV`)

### Variables d'environnement

| Variable    | Rôle                                                                          |
|-------------|-------------------------------------------------------------------------------|
| `SECRETJWT` | Secret de signature des jetons JWT (long, aléatoire, jamais versionné)        |
| `DEV`       | Active la documentation Swagger en développement                              |
| `DB_PATH`   | Fichier SQLite (défaut : `kfet.db`)                                           |
| `SQL_DIR`   | Dossier contenant `tables.sql` et `data.sql` (défaut : `../4a-isi-projet-db`) |
| `FRONT_DIR` | Dossier du front statique (défaut : `../4a-isi-projet-front`)                 |

### Créer un administrateur

```bash
# avec un mot de passe choisi
python admin-creation.py -u <nom_utilisateur> -p <mot_de_passe>

# sans -p : un mot de passe est généré aléatoirement et affiché
python admin-creation.py -u <nom_utilisateur>
```

## Conception

### Architecture globale : 4 niveaux d'évolution

Le projet est conçu pour pouvoir évoluer en 4 niveaux, du plus simple au plus résilient. **Le niveau 1 est celui implémenté.**

#### Niveau 1 : SQLite (implémenté)

Un seul processus FastAPI sert le front et l'API, et accède à un fichier SQLite.

```mermaid
flowchart LR
    U([Utilisateur]) --> W
    subgraph R["Réseau 10.0.0.0/30 : 2 IP utilisables"]
        W["Serveur WEB"] <--> A["API FastAPI"] --> D[("SQLite : kfet.db")]
    end
```

Limite : SQLite n'admet qu'un écrivain à la fois et le fichier est local, on ne peut donc pas multiplier les instances d'API.

#### Niveau 2 : PostgreSQL, une base en écriture et une en lecture

```mermaid
flowchart LR
    U([Utilisateur]) -->|":80"| W
    subgraph S["Net-serv /29 : 6 IP, 4 instances API max"]
        W["Serveur WEB"] <--> LB{{"Load balancer"}}
        LB --> A1["API 1"] & A2["API 2"] & A3["API 3"]
    end
    subgraph B["Net BDD /30 : 2 IP"]
        DW[("PostgreSQL écriture")] -->|SYNC| DR[("PostgreSQL lecture")]
    end
    A1 & A2 & A3 -->|":5432"| DW
    A1 & A2 & A3 -->|":5432"| DR
```

Apport : plusieurs instances d'API derrière un répartiteur de charge, lectures et écritures séparées.

#### Niveau 3 : PgBouncer, un master et des slaves

```mermaid
flowchart LR
    U([Utilisateur]) --> W["Serveur WEB"] <--> LB{{"Load balancer"}} --> A["API ×N<br/>Net-serv /28 : 14 IP, 12 API max"]
    subgraph B["Net BDD /29 : 6 IP, 5 BDD, 4 slaves max"]
        PB["PgBouncer (LB)"]
        M[("Master")]
        S1[("Slave 1")]
        S2[("Slave n")]
        PB -->|écritures| M
        PB -->|"lectures (balancing)"| S1 & S2
        M -->|sync| S1 & S2
    end
    A --> PB
```

Apport : point d'entrée unique vers la base, pool de connexions et répartition des lectures sur les slaves.

#### Niveau 4 : haute disponibilité (Patroni, HAProxy, DCS)

```mermaid
flowchart LR
    A["API ×N"] --> PB["PgBouncer (LB)"] <--> HP["HAProxy"]
    subgraph P["Cluster Patroni"]
        M[("Master")]
        S1[("Slave 1")]
        S2[("Slave n")]
        M -->|sync| S1 & S2
    end
    HP --> M & S1 & S2
    DCS{{"DCS : store de consensus"}} <--> M & S1 & S2
```

Apport : bascule automatique si le master tombe. Le DCS (store de consensus type etcd ou Consul) permet à Patroni d'élire un nouveau master.

> Le nombre maximal de slaves réellement utilisables dépend des IP occupées par PgBouncer, HAProxy et le DCS dans le sous-réseau.

### Modèle de données (tables SQLModel)

Schéma SQL de référence : [`4a-isi-projet-db/tables.sql`](https://github.com/gbuisson21/4a-isi-projet-db).

```mermaid
classDiagram
    direction LR

    class User {
        +int id
        +str name
        +bool admin
        +bool locked
        +data() dict
        +user_token_data() dict
    }
    class UserAuth {
        +int id
        +str username
        +str password_hash
    }
    class Product {
        +int id
        +str name
        +int price_cents
        +int stock
        +bool active
    }
    class Menu {
        +int id
        +str name
        +int price_cents
        +date start_date
        +date end_date
        +bool active
    }
    class MenuItem {
        +int id
        +int menu_id
        +int product_id
        +int quantity
    }
    class Orders {
        +int id
        +int user_id
        +int total_price_cents
        +str status
        +datetime reservation_date
        +datetime created_at
        +to_token_data() dict
    }
    class OrdersItems {
        +int id
        +int order_id
        +int product_id
        +int quantity
        +int unit_price_cents
    }
    class OrdersMenus {
        +int id
        +int order_id
        +int menu_id
        +int quantity
        +int unit_price_cents
    }
    class Closure {
        +int id
        +date closing_date
        +str reason
    }

    User "1" -- "1" UserAuth : identifiants
    User "1" --> "0..*" Orders : passe
    Orders "1" *-- "0..*" OrdersItems : lignes produits
    Orders "1" *-- "0..*" OrdersMenus : lignes menus
    OrdersItems "0..*" --> "1" Product
    OrdersMenus "0..*" --> "1" Menu
    Menu "1" *-- "0..*" MenuItem : composition
    MenuItem "0..*" --> "1" Product
```

Les prix sont stockés en centimes (entiers) et exposés en euros par l'API. Les lignes de commande conservent le prix unitaire au moment de la réservation.

### Architecture du back

Découpage en trois couches : **routers** (`app/routers`, HTTP et droits d'accès) → **services** (`app/services`, règles métier) → **DAO** (`app/dao`, accès base). Les dépendances sont injectées par `app/dependency.py`.

```mermaid
classDiagram
    direction TB

    class Database {
        +get_session() Session
    }

    class UserService {
        +register(UserRegister)
        +login(UserLogin)
        +change_password(id, UserChangePassword)
    }
    class ProductService {
        +get_all(page, size)
        +get_by_id(id)
        +create_product(ProductInput)
        +update_product(id, ProductUpdateInput)
        +delete_product(id)
        +update_stock(id, ProductStockUpdateInput)
    }
    class MenuService {
        +get_by_date(date, page, size)
        +get_by_id(id)
        +create_menu(MenuInput)
        +update_menu(id, MenuUpdateInput)
        +delete_menu(id)
    }
    class PlanningService {
        +get_planning(start_date, end_date)
        +create_closure(ClosureInput)
        +delete_closure(id)
    }
    class OrderService {
        +create_order(OrderInput, User)
        +delete_order(id, User)
        +get_user_orders(user_id)
        +get_all_orders(filtres, page, size)
        +get_qrcode(User, order_id)
        +verify_order(OrderTokenPublic)
        +set_no_show(order_id)
    }
    class TokenService {
        +create_user_token(User)
        +parse_user_token(str) TokenData
        +create_order_token(Orders)
        +parse_order_token(str) TokenOrderData
    }
    class HashService {
        +hash(password)
        +check_hash(password, hash)
    }

    class UserDao
    class ProductDao
    class MenuDAO
    class PlanningDao
    class OrderDao

    UserService --> UserDao
    UserService --> TokenService
    UserService --> HashService
    ProductService --> ProductDao
    MenuService --> MenuDAO
    PlanningService --> PlanningDao
    OrderService --> OrderDao
    OrderService --> ProductDao
    OrderService --> MenuDAO
    OrderService --> UserDao
    OrderService --> TokenService
    MenuDAO --> ProductDao
    PlanningDao --> MenuDAO
    OrderDao --> ProductDao
    OrderDao --> MenuDAO

    UserDao ..> Database : Session
    ProductDao ..> Database : Session
    MenuDAO ..> Database : Session
    PlanningDao ..> Database : Session
    OrderDao ..> Database : Session
```

### Sécurité en place

- Mots de passe hachés avec **argon2** (`argon2-cffi`).
- Authentification par **JWT** (stateless, compatible avec plusieurs instances d'API).
- Contrôle des droits côté back sur chaque route : `CurrentUserDep` (compte non bloqué) et `CurrentAdminDep` (rôle administrateur). Les droits côté front ne servent qu'à l'affichage.
- Jeton de retrait distinct du jeton de session (champ `typ: pickup`).
- Comptes administrateurs créables uniquement via `admin-creation.py`.

## Structure du dépôt

```
app/
├── main.py            # application FastAPI, montage du front statique
├── config.py          # chemins (DB, SQL, front)
├── database.py        # connexion SQLite / SQLModel
├── dependency.py      # injection de dépendances, droits utilisateur/admin
├── models.py          # tables et modèles d'entrée/sortie
├── routers/           # contrôleurs HTTP (+ admin/)
├── services/          # logique métier
└── dao/               # accès aux données
admin-creation.py      # création d'un compte administrateur
API.md                 # contrat d'API front/back
```

## Pistes d'amélioration (extension)

| Axe                    | Pistes                                                                                                                                             |
|------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------|
| Sécurité               | limitation du nombre de tentatives de connexion, jetons à durée courte avec rafraîchissement, HTTPS, durcissement des en-têtes, secrets hors dépôt |
| Extensibilité          | migration vers PostgreSQL (niveaux 2 à 4 ci-dessus), migrations de schéma versionnées, tests automatisés, CI                                       |
| Résilience             | plusieurs instances d'API derrière un load balancer, réplication de la base, sauvegardes régulières, supervision et logs centralisés               |
| Experience utilisateur | Ajout d'un refresh token pour permettre a l'utilisateur de rester connecter plus longtemps                                                         |