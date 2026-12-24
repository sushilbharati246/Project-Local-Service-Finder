from math import isfinite
from app.models.base_model import BaseModel

class NearbyProviderModel(BaseModel):
    """Approved active providers ranked by great-circle distance."""
    def find(self, latitude, longitude, radius_km, search="", category=""):
        sql = ("SELECT p.id, p.user_id, p.category, p.location, p.phone, p.latitude, p.longitude, "
               "u.full_name, u.email, "
               "(6371 * ACOS(LEAST(1, GREATEST(-1, COS(RADIANS(%s)) * COS(RADIANS(p.latitude)) * "
               "COS(RADIANS(p.longitude) - RADIANS(%s)) + SIN(RADIANS(%s)) * SIN(RADIANS(p.latitude)))))) AS distance_km "
               "FROM providers p JOIN users u ON u.id=p.user_id "
               "WHERE p.verification_status='approved' AND u.status='active' "
               "AND p.latitude IS NOT NULL AND p.longitude IS NOT NULL")
        args=[latitude,longitude,latitude]
        if search:
            sql += " AND (u.full_name LIKE %s OR p.category LIKE %s OR p.location LIKE %s)"
            args += [f"%{search}%"]*3
        if category:
            sql += " AND p.category=%s"; args.append(category)
        sql += " HAVING distance_km <= %s ORDER BY distance_km ASC, u.full_name ASC"
        args.append(radius_km)
        rows=self.db.query(sql,args)
        for row in rows: row['distance_km']=round(float(row['distance_km']),2)
        return rows

    def update_coordinates(self, provider_user_id, latitude, longitude):
        return self.db.execute("UPDATE providers SET latitude=%s, longitude=%s WHERE user_id=%s",
                               (latitude,longitude,provider_user_id))
