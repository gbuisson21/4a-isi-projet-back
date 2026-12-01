import argparse
from datetime import datetime, timezone

from sqlmodel import select

from app.database import db
from app.dependency import get_hash_service
from app.models import User, UserAuth
from app.services.hash_service import HashService


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-u", help="username", required=True)
    parser.add_argument("-p", help="password", required=False)
    args = parser.parse_args()

    password_service = get_hash_service()

    username = args.u

    password = args.p if args.p else HashService.generate_password()

    if not args.p:
        print("No password provided, therefore this will be generated !")
        print(f"Generated password: ${password}")

    password_hash = password_service.hash(password)

    session_gen = db.get_session()
    session = next(session_gen)

    try:
        query = select(UserAuth).where(UserAuth.username == username)
        result = session.exec(query).first()

        if result:
            raise ValueError("User already exists !")

        user = User(name=username, admin=True, locked=False, created_at=datetime.now(timezone.utc))
        session.add(user)
        session.commit()
        session.refresh(user)

        if not user.id:
            raise ValueError("Missing id !")

        user_auth = UserAuth(id=user.id, username=username, password_hash=password_hash)
        session.add(user_auth)
        session.commit()

        print("User created !")
    finally:
        session_gen.close()


if __name__ == "__main__":
    main()
