import re
import config
from app.models.basemodel import BaseModel


class ProviderCard:
    """One provider as shown in the search results. Data is private; pages read it through properties."""

    def __init__(self, row):
        self.__id = row["provider_id"]
        self.__name = row["full_name"]
        self.__headline = row["headline"]
        self.__category = row["category"]
        self.__icon = row["icon"]
        self.__location = row["location"]
        self.__rating = float(row["rating"])
        self.__reviews = row["review_count"]
        self.__price = float(row["starting_price"]) if row["starting_price"] is not None else None
        self.__verified = bool(row["is_verified"])
        self.__experience = row["experience_years"]

    @property
    def name(self):
        return self.__name

    @property
    def initials(self):
        parts = self.__name.split()
        return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()

    @property
    def stars(self):
        full = int(round(self.__rating))
        return "★" * full + "☆" * (5 - full)

    def to_dict(self):
        return {
            "provider_id": self.__id, "name": self.__name, "headline": self.__headline,
            "category": self.__category, "icon": self.__icon, "location": self.__location,
            "rating": self.__rating, "reviews": self.__reviews, "price": self.__price,
            "verified": self.__verified, "experience": self.__experience,
            "initials": self.initials, "stars": self.stars,
        }


class SearchModel(BaseModel):
    """Search and suggestions over approved providers. Every SQL value is passed as a parameter."""

    MAX_TERMS = 5

    # ---------- text cleaning ----------
    @staticmethod
    def clean(text):
        """Trim, remove control characters, collapse spaces and cut to the maximum length."""
        text = re.sub(r"[\x00-\x1f\x7f]", " ", text or "")
        text = re.sub(r"\s+", " ", text).strip()
        return text[:config.SEARCH_MAX_LENGTH]

    @staticmethod
    def _like(term, prefix=False):
        """Make a LIKE pattern. % and _ typed by the user are escaped so they are plain characters."""
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return escaped + "%" if prefix else "%" + escaped + "%"

    # ---------- suggestions while typing ----------
    def suggest(self, text, limit=None):
        """Categories, services and provider names that match the typed text (prefix matches first)."""
        limit = limit or config.SUGGESTION_LIMIT
        text = self.clean(text)
        if not text:
            return []
        pattern = self._like(text)
        found = []

        for row in self._db.fetch_all(
            "SELECT c.name AS label, c.icon AS icon, COUNT(p.provider_id) AS total "
            "FROM categories c "
            "LEFT JOIN providers p ON p.category_id = c.category_id AND p.status = 'approved' "
            "WHERE c.is_active = 1 AND c.name LIKE %s "
            "GROUP BY c.category_id, c.name, c.icon ORDER BY c.name LIMIT %s",
            (pattern, limit),
        ):
            found.append({"kind": "category", "label": row["label"], "icon": row["icon"],
                          "hint": f"{row['total']} provider" + ("" if row["total"] == 1 else "s")})

        for row in self._db.fetch_all(
            "SELECT s.service_name AS label FROM provider_services s "
            "JOIN providers p ON p.provider_id = s.provider_id AND p.status = 'approved' "
            "WHERE s.service_name LIKE %s GROUP BY s.service_name ORDER BY s.service_name LIMIT %s",
            (pattern, limit),
        ):
            found.append({"kind": "service", "label": row["label"], "icon": "🛠️", "hint": "Service"})

        for row in self._db.fetch_all(
            "SELECT p.full_name AS label, c.name AS category FROM providers p "
            "JOIN categories c ON c.category_id = p.category_id "
            "WHERE p.status = 'approved' AND p.full_name LIKE %s ORDER BY p.full_name LIMIT %s",
            (pattern, limit),
        ):
            found.append({"kind": "provider", "label": row["label"], "icon": "👤", "hint": row["category"]})

        lowered = text.lower()
        order = {"category": 0, "service": 1, "provider": 2}
        found.sort(key=lambda item: (not item["label"].lower().startswith(lowered), order[item["kind"]]))
        return found[:limit]

    def popular_categories(self, limit=6):
        """Shown when the search box is focused but still empty."""
        rows = self._db.fetch_all(
            "SELECT c.name AS label, c.icon AS icon, COUNT(p.provider_id) AS total "
            "FROM categories c "
            "LEFT JOIN providers p ON p.category_id = c.category_id AND p.status = 'approved' "
            "WHERE c.is_active = 1 GROUP BY c.category_id, c.name, c.icon "
            "ORDER BY total DESC, c.name LIMIT %s",
            (limit,),
        )
        return [{"kind": "category", "label": r["label"], "icon": r["icon"],
                 "hint": f"{r['total']} providers"} for r in rows]

    # ---------- full search ----------
    def search(self, text, limit=None):
        """Return a list of ProviderCard. Every word must match a name, category, service, headline or place."""
        limit = limit or config.RESULT_LIMIT
        text = self.clean(text)
        terms = text.split(" ")[: self.MAX_TERMS] if text else []
        if not terms:
            return []

        where, params = [], []
        for term in terms:
            where.append(
                "(p.full_name LIKE %s OR c.name LIKE %s OR p.location LIKE %s OR p.headline LIKE %s "
                "OR EXISTS (SELECT 1 FROM provider_services s "
                "WHERE s.provider_id = p.provider_id AND s.service_name LIKE %s))"
            )
            params.extend([self._like(term)] * 5)

        sql = (
            "SELECT p.provider_id, p.full_name, p.headline, p.experience_years, p.location, p.rating, "
            "p.review_count, p.starting_price, p.is_verified, c.name AS category, c.icon AS icon "
            "FROM providers p JOIN categories c ON c.category_id = p.category_id "
            "WHERE p.status = 'approved' AND " + " AND ".join(where) + " "
            "ORDER BY (p.full_name LIKE %s) DESC, (c.name LIKE %s) DESC, p.is_verified DESC, "
            "p.rating DESC, p.review_count DESC LIMIT %s"
        )
        params.extend([self._like(text, prefix=True), self._like(text, prefix=True), limit])
        return [ProviderCard(row) for row in self._db.fetch_all(sql, tuple(params))]
