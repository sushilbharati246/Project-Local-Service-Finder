from contextlib import contextmanager
import pymysql
from flask import current_app, g

class Database:
    def __init__(self, config):
        self.__connection = pymysql.connect(host=config["MYSQL_HOST"], port=config["MYSQL_PORT"], user=config["MYSQL_USER"], password=config["MYSQL_PASSWORD"], database=config["MYSQL_DB"], charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor, autocommit=True)

    def query(self, sql, args=(), one=False):
        with self.__connection.cursor() as cursor:
            cursor.execute(sql, args)
            return cursor.fetchone() if one else cursor.fetchall()

    def execute(self, sql, args=()):
        with self.__connection.cursor() as cursor:
            cursor.execute(sql, args)
            return cursor.lastrowid

    @contextmanager
    def transaction(self):
        self.__connection.begin()
        try:
            yield
            self.__connection.commit()
        except BaseException:
            self.__connection.rollback()
            raise

    def close(self):
        self.__connection.close()

def get_db():
    if "db" not in g:
        g.db = Database(current_app.config)
    return g.db

def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

class BaseModel:
    @property
    def db(self):
        return get_db()
