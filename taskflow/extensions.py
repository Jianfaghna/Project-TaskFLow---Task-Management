# FILE | Objek SQLAlchemy dan CSRF yang dipakai bersama

from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.orm import DeclarativeBase


# BAGIAN | Basis deklaratif untuk model database
class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
csrf = CSRFProtect()
