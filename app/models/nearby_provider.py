
from math import isfinite
from app.models.basemodel import BaseModel


class NearbyProviderModel(BaseModel):
    """Find approved and active providers by distance."""

    def find(self, latitude, longitude, radius_km, search="", category=""):
        latitude = float(latitude)
        longitude = float(longitude)
        radius_km = float(radius_km)

        if not (
            isfinite(latitude)
            and isfinite(longitude)
            and isfinite(radius_km)
            and -90 <= latitude <= 90
            and -180 <= longitude <= 180
            and 0 < radius_km <= 100
        ):
            raise ValueError("Invalid location or search radius.")

        sql = (
            "SELECT p.id, p.user_id, p.category, p.location, "
            "p.phone, p.latitude, p.longitude, u.full_name, "
            "(6371 * ACOS(LEAST(1, GREATEST(-1, "
            "COS(RADIANS(%s)) * COS(RADIANS(p.latitude)) * "
            "COS(RADIANS(p.longitude) - RADIANS(%s)) + "
            "SIN(RADIANS(%s)) * SIN(RADIANS(p.latitude))"
            ")))) AS distance_km "
            "FROM providers p "
            "JOIN users u ON u.id = p.user_id "
            "WHERE p.verification_status = 'approved' "
            "AND u.status = 'active' "
            "AND p.latitude IS NOT NULL "
            "AND p.longitude IS NOT NULL"
        )

        args = [latitude, longitude, latitude]

        if search:
            sql += (
                " AND (u.full_name LIKE %s "
                "OR p.category LIKE %s "
                "OR p.location LIKE %s)"
            )
            args.extend([f"%{search}%"] * 3)

        if category:
            sql += " AND p.category = %s"
            args.append(category)

        sql += (
            " HAVING distance_km <= %s "
            "ORDER BY distance_km ASC, u.full_name ASC"
        )
        args.append(radius_km)

        rows = self._db.fetch_all(sql, args)

        for row in rows:
            row["distance_km"] = round(float(row["distance_km"]), 2)

        return rows
