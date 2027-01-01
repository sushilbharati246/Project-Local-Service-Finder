from app.models.basemodel import BaseModel
from app.models.security import DataEncryptor


class LocationModel(BaseModel):
    """The last location a user chose to share. Stored encrypted and rounded (about 100 m)."""

    def __init__(self, db=None):
        super().__init__(db)
        self.__encryptor = DataEncryptor()

    def save(self, user_id, latitude, longitude):
        latitude = round(float(latitude), 3)
        longitude = round(float(longitude), 3)
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError("Coordinates are out of range.")
        lat_token = self.__encryptor.encrypt(latitude)
        lng_token = self.__encryptor.encrypt(longitude)
        self._db.execute(
            "INSERT INTO user_locations (user_id, latitude_encrypted, longitude_encrypted) "
            "VALUES (%s, %s, %s) "
            "ON DUPLICATE KEY UPDATE latitude_encrypted = %s, longitude_encrypted = %s, saved_at = NOW()",
            (user_id, lat_token, lng_token, lat_token, lng_token),
        )
        return {"latitude": latitude, "longitude": longitude}

    def get(self, user_id):
        row = self._db.fetch_one(
            "SELECT latitude_encrypted, longitude_encrypted, saved_at FROM user_locations "
            "WHERE user_id = %s",
            (user_id,),
        )
        if row is None:
            return None
        return {
            "latitude": self.__encryptor.decrypt(row["latitude_encrypted"]),
            "longitude": self.__encryptor.decrypt(row["longitude_encrypted"]),
            "saved_at": row["saved_at"],
        }

    def delete(self, user_id):
        return self._db.execute("DELETE FROM user_locations WHERE user_id = %s", (user_id,))
