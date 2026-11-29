from app.dao.user_dao import UserDao
from app.models import UserRegister, UserLogin, UserChangePassword
from app.services.token_service import TokenService
from fastapi import HTTPException
from app.services.hash_service import HashService


class UserService:
    def __init__(self, dao : UserDao, token_service : TokenService, hash_service : HashService) -> None:
        self.dao = dao
        self.token_service = token_service
        self.hash_service = hash_service
       

    def register(self, user_register : UserRegister):
        password_hash = self.hash_service.hash(user_register.password)
        user = self.dao.create_user(user_register, password_hash)
        
        return self.token_service.create_token(user)


    def login(self, user_login : UserLogin):
        user_auth = self.dao.get_user_by_mail(user_login.mail)
        if not user_auth:
            #user existe pas 
            raise HTTPException(status_code=401, detail="Mail or password incorrect !")


        same = self.hash_service.check_hash(user_login.password, user_auth.password_hash)

        if not same:
            raise HTTPException(status_code=401, detail="Mail or password incorrect !")

        if user_auth.id:
            user = self.dao.get_user_by_id(user_auth.id)
            if user:
                return self.token_service.create_token(user)


    def change_password(self, id:int , passwords:UserChangePassword):
        #check que old_password est le bon
        user = self.dao.get_user_auth_by_id(id)

        if not user:
            raise HTTPException(status_code=401, detail="Not logged in or old_password is wrong !")
        
        if not (self.hash_service.check_hash(passwords.old_password, user.password_hash)):
            raise HTTPException(status_code=401, detail="Not logged in or old_password is wrong !")
        
        #Check si mdp > 8 et pas pareil que l'ancien
        if len(passwords.new_password) < 8 or passwords.new_password == passwords.old_password:
            raise HTTPException(status_code=400, detail="New password too short or same as the old one !")

        password_hash = self.hash_service.hash(passwords.new_password)

        self.dao.change_password(id,password_hash)

        
        

        

