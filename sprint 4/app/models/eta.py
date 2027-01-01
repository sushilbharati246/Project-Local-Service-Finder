"""US 8.2 Part 5. Estimated arrival time from the provider's position to the destination.

No routing service is used. The distance is the straight line between the two points (haversine)
made longer by a detour factor, because roads are rarely straight, and divided by an average
travelling speed. It is an estimate, not navigation."""
import math
from datetime import datetime, timedelta


class EtaCalculator:
    EARTH_RADIUS_KM = 6371.0088
    AVERAGE_SPEED_KMH = 25.0        # city traffic on a motorbike or car
    DETOUR_FACTOR = 1.3             # road distance is about 30% longer than the straight line
    ARRIVING_KM = 0.05              # within 50 metres counts as "arriving now"

    @classmethod
    def distance_km(cls, lat1, lng1, lat2, lng2):
        """Great-circle distance in kilometres (haversine)."""
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        d_phi = phi2 - phi1
        d_lambda = math.radians(lng2 - lng1)
        a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
        return 2 * cls.EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))

    @classmethod
    def estimate(cls, provider, destination, now=None):
        """provider and destination are {'latitude','longitude'} dicts. Returns
        {'distance_km', 'minutes', 'arrival_time', 'arriving'} or None if either point is missing."""
        try:
            lat1, lng1 = float(provider['latitude']), float(provider['longitude'])
            lat2, lng2 = float(destination['latitude']), float(destination['longitude'])
        except (TypeError, KeyError, ValueError):
            return None
        if not all(math.isfinite(v) for v in (lat1, lng1, lat2, lng2)):
            return None
        km = cls.distance_km(lat1, lng1, lat2, lng2)
        arriving = km <= cls.ARRIVING_KM
        minutes = 0 if arriving else max(1, math.ceil(km * cls.DETOUR_FACTOR / cls.AVERAGE_SPEED_KMH * 60))
        when = (now or datetime.now()) + timedelta(minutes=minutes)
        return {'distance_km': round(km, 1), 'minutes': minutes,
                'arrival_time': f'{when:%H:%M}', 'arriving': arriving}
