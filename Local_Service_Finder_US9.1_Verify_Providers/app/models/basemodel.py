from .database import Database

class BaseModel:
    def __init__(self, database=None):
        self.__database = database

    @property
    def db(self):
        return self.__database if self.__database is not None else Database.current()
