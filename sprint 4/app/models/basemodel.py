from app.models.database import Database


class BaseModel:
    """Parent of all models. Gives each model its database connection.

    Pass an existing Database to share one connection (and one transaction) between models.
    Use it with 'with' so the connection is always closed:  with UserModel() as users: ...
    """

    def __init__(self, db=None):
        self._owns_db = db is None
        self._db = db if db is not None else Database()

    @property
    def db(self):
        return self._db

    def close(self):
        if self._owns_db:
            self._db.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
