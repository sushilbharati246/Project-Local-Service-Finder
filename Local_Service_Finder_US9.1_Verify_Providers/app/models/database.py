import pymysql
import config
from flask import g

class Database:
    """Owns a private MySQL connection for the current request."""
    def __init__(self):
        self.__connection = pymysql.connect(
            host=config.MYSQL_HOST, port=config.MYSQL_PORT,
            user=config.MYSQL_USER, password=config.MYSQL_PASSWORD,
            database=config.MYSQL_DATABASE, charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor, autocommit=False)

    def fetch_one(self, query, params=None):
        with self.__connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchone()

    def fetch_all(self, query, params=None):
        with self.__connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()

    def execute(self, query, params=None):
        with self.__connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.lastrowid

    def commit(self):
        self.__connection.commit()

    def rollback(self):
        self.__connection.rollback()

    def close(self):
        self.__connection.close()

    @classmethod
    def current(cls):
        if 'db' not in g:
            g.db = cls()
        return g.db

    @staticmethod
    def close_request(error=None):
        db = g.pop('db', None)
        if db is not None:
            db.rollback()
            db.close()
