
"""Provider verification, uploaded documents and notifications."""

import pymysql

from .base_model import BaseModel
from .notification_preferences import NotificationPreferences
from .user import now


_SELECT = (
    "SELECT p.*, u.full_name, u.email, u.status AS account_status, u.suspension_reason "
    "FROM providers p JOIN users u ON u.id = p.user_id"
)


def _num(value, digits=1):
    return round(float(value), digits) if value is not None else None


class ProviderModel(BaseModel):

    def list_providers(self, status="", search=""):
        sql = _SELECT + " WHERE 1=1"
        args = []

        if status:
            sql += " AND p.verification_status = %s"
            args.append(status)

        if search:
            sql += (
                " AND (u.full_name LIKE %s OR u.email LIKE %s "
                "OR p.category LIKE %s OR p.location LIKE %s)"
            )
            args += [f"%{search}%"] * 4

        sql += (
            " ORDER BY CASE p.verification_status "
            "WHEN 'pending' THEN 0 ELSE 1 END, p.created_at DESC"
        )

        return self.db.query(sql, args)

    def get(self, provider_id):
        return self.db.query(
            _SELECT + " WHERE p.id = %s",
            (provider_id,),
            one=True
        )

    def documents(self, provider_id):
        return self.db.query(
            "SELECT * FROM provider_documents "
            "WHERE provider_id = %s ORDER BY doc_type, id",
            (provider_id,)
        )

    def document(self, doc_id):
        return self.db.query(
            "SELECT * FROM provider_documents WHERE id = %s",
            (doc_id,),
            one=True
        )

    def add_document(self, provider_id, doc_type, original_name, stored_name):
        return self.db.execute(
            "INSERT INTO provider_documents "
            "(provider_id, doc_type, original_name, stored_name, uploaded_at) "
            "VALUES (%s, %s, %s, %s, %s)",
            (provider_id, doc_type, original_name, stored_name, now())
        )

    # US 2.1 - Service categories

    def active_categories(self):
        return self.db.query(
            "SELECT id, name FROM service_categories "
            "WHERE is_active = 1 ORDER BY name"
        )

    def category_exists(self, category):
        result = self.db.query(
            "SELECT id FROM service_categories "
            "WHERE name = %s AND is_active = 1",
            (category,),
            one=True
        )
        return result is not None

    def create(self, user_id, category, experience_years, location, phone):
        return self.db.execute(
            "INSERT INTO providers "
            "(user_id, category, experience_years, location, phone, "
            "verification_status, created_at) "
            "VALUES (%s, %s, %s, %s, %s, 'pending', %s)",
            (user_id, category, experience_years, location, phone, now())
        )

    def update_profile(self, provider_id, category, experience_years, location, phone):
        self.db.execute(
            "UPDATE providers SET category = %s, experience_years = %s, "
            "location = %s, phone = %s WHERE id = %s",
            (category, experience_years, location, phone, provider_id)
        )

    def services_for_provider(self, provider_id):
        return self.db.query(
            "SELECT * FROM provider_services "
            "WHERE provider_id = %s ORDER BY id",
            (provider_id,)
        )

    def add_service(self, provider_id, name, description, price):
        return self.db.execute(
            "INSERT INTO provider_services "
            "(provider_id, name, description, price) "
            "VALUES (%s, %s, %s, %s)",
            (provider_id, name, description, price)
        )

    def update_service(self, provider_id, service_id, name, description, price):
        self.db.execute(
            "UPDATE provider_services SET name = %s, "
            "description = %s, price = %s "
            "WHERE id = %s AND provider_id = %s",
            (name, description, price, service_id, provider_id)
        )

    def delete_service(self, provider_id, service_id):
        self.db.execute(
            "DELETE FROM provider_services "
            "WHERE id = %s AND provider_id = %s",
            (service_id, provider_id)
        )

    def set_verification(self, provider_id, status, admin_id, reason=None):
        self.db.execute(
            "UPDATE providers SET verification_status = %s, "
            "rejection_reason = %s, reviewed_by = %s, reviewed_at = %s "
            "WHERE id = %s",
            (
                status,
                reason if status == "rejected" else None,
                admin_id,
                now(),
                provider_id
            )
        )


class ProfileModel(BaseModel):

    def get_public(self, provider_id):
        return self.db.query(
            _PUBLIC + " AND p.id = %s",
            (provider_id,),
            one=True
        )

    def list_public(
        self,
        search="",
        category="",
        min_rating="",
        max_price="",
        sort="name"
    ):
        sql = """
            SELECT
                p.id,
                p.user_id,
                p.category,
                p.experience_years,
                p.location,
                p.phone,
                u.full_name,
                u.email,
                COALESCE(r.avg_rating, 0) AS avg_rating,
                COALESCE(r.review_count, 0) AS review_count,
                ps.min_price
            FROM providers p
            JOIN users u ON u.id = p.user_id
            LEFT JOIN (
                SELECT
                    provider_id,
                    AVG(rating) AS avg_rating,
                    COUNT(*) AS review_count
                FROM reviews
                GROUP BY provider_id
            ) r ON r.provider_id = p.id
            LEFT JOIN (
                SELECT
                    provider_id,
                    MIN(price) AS min_price
                FROM provider_services
                GROUP BY provider_id
            ) ps ON ps.provider_id = p.id
            WHERE p.verification_status = 'approved'
              AND u.status = 'active'
        """

        args = []

        if search:
            sql += """
                AND (
                    u.full_name LIKE %s
                    OR p.category LIKE %s
                    OR p.location LIKE %s
                )
            """
            args.extend([f"%{search}%"] * 3)

        if category:
            sql += " AND p.category = %s"
            args.append(category)

        if min_rating:
            sql += " AND COALESCE(r.avg_rating, 0) >= %s"
            args.append(float(min_rating))

        if max_price:
            sql += " AND ps.min_price <= %s"
            args.append(float(max_price))

# A profile is public only when the admin approved it AND the account is active (US 9.1).
_PUBLIC = (
    "SELECT p.id, p.user_id, p.category, p.experience_years, p.location, p.phone, "
    "u.full_name, u.email FROM providers p JOIN users u ON u.id = p.user_id "
    "WHERE p.verification_status = 'approved' AND u.status = 'active'"
)

        sort_options = {
            "name": "u.full_name ASC",
            "rating": "r.avg_rating DESC, u.full_name ASC",
            "price_low": "ps.min_price ASC, u.full_name ASC",
            "price_high": "ps.min_price DESC, u.full_name ASC"
        }

        order_by = sort_options.get(sort, sort_options["name"])
        sql += f" ORDER BY {order_by}"

        providers = self.db.query(sql, args)

        for provider in providers:
            provider["avg_rating"] = _num(provider["avg_rating"])
            provider["review_count"] = int(provider["review_count"])
            provider["photo_id"] = self.photo_id(provider["id"])

    def list_public(self, search="", category=""):
        sql = _PUBLIC
        args = []
        if search:
            sql += " AND (u.full_name LIKE %s OR p.category LIKE %s OR p.location LIKE %s)"
            args += [f"%{search}%"] * 3
        if category:
            sql += " AND p.category = %s"
            args.append(category)
        providers = self.db.query(sql + " ORDER BY u.full_name", args)
        for p in providers:
            p.update(self.rating_summary(p["id"]))
            p["photo_id"] = self.photo_id(p["id"])
        return providers

    # US 2.1 - Get active service categories from the central table.

    def categories(self):
        rows = self.db.query(
            "SELECT name FROM service_categories "
            "WHERE is_active = 1 ORDER BY name"
        )
        return [row["name"] for row in rows]

    def services(self, provider_id):
        return self.db.query(
            "SELECT * FROM provider_services "
            "WHERE provider_id = %s ORDER BY id",
            (provider_id,)
        )

    def photo_id(self, provider_id):
        row = self.db.query(
            "SELECT id FROM provider_media "
            "WHERE provider_id = %s AND kind = 'photo' "
            "ORDER BY id DESC",
            (provider_id,),
            one=True
        )
        return row["id"] if row else None

    def portfolio(self, provider_id):
        return self.db.query(
            "SELECT * FROM provider_media "
            "WHERE provider_id = %s AND kind = 'portfolio' ORDER BY id",
            (provider_id,)
        )

    def media(self, media_id):
        """A media file, only if its provider is publicly visible."""

        return self.db.query(
            "SELECT m.* FROM provider_media m "
            "JOIN providers p ON p.id = m.provider_id "
            "JOIN users u ON u.id = p.user_id "
            "WHERE m.id = %s "
            "AND p.verification_status = 'approved' "
            "AND u.status = 'active'",
            (media_id,),
            one=True
        )

    def rating_summary(self, provider_id):
        row = self.db.query(
            "SELECT AVG(rating) AS avg_rating, "
            "COUNT(*) AS review_count "
            "FROM reviews WHERE provider_id = %s",
            (provider_id,),
            one=True
        )

        return {
            "avg_rating": _num(row["avg_rating"]),
            "review_count": int(row["review_count"])
        }

    def reviews(self, provider_id):
        return self.db.query(
            "SELECT r.rating, r.comment, r.created_at, "
            "u.full_name AS reviewer "
            "FROM reviews r JOIN users u ON u.id = r.user_id "
            "WHERE r.provider_id = %s ORDER BY r.id DESC",
            (provider_id,)
        )

    # Methods used by existing tests and demo data.

    def add_service(self, provider_id, name, description, price):
        self.db.execute(
            "INSERT INTO provider_services "
            "(provider_id, name, description, price) "
            "VALUES (%s, %s, %s, %s)",
            (provider_id, name, description, price)
        )

    def add_media(self, provider_id, kind, stored_name, caption=None):
        self.db.execute(
            "INSERT INTO provider_media "
            "(provider_id, kind, stored_name, caption, created_at) "
            "VALUES (%s, %s, %s, %s, %s)",
            (provider_id, kind, stored_name, caption, now())
        )

    def add_review(self, provider_id, user_id, rating, comment):
        self.db.execute(
            "INSERT INTO reviews "
            "(provider_id, user_id, rating, comment, created_at) "
            "VALUES (%s, %s, %s, %s, %s)",
            (provider_id, user_id, rating, comment, now())
        )


class NotificationModel(BaseModel):

    _INSERT = (
        "INSERT INTO notifications "
        "(user_id, title, message, is_read, created_at) "
        "VALUES (%s, %s, %s, 0, %s)"
    )

    def add(self, user_id, title, message):
        args = (user_id, title, message, now())
        category = NotificationPreferences.category_for(title)

        if category is None:
            self.db.execute(self._INSERT, args)
            return

        try:
            self.db.execute(
                NotificationPreferences.delivery_sql(category),
                args
            )
        except pymysql.err.ProgrammingError as error:
            if error.args[0] != 1146:
                raise
            self.db.execute(self._INSERT, args)

    def for_user(self, user_id):
        return self.db.query(
            "SELECT * FROM notifications "
            "WHERE user_id = %s ORDER BY id DESC",
            (user_id,)
        )

    def unread_count(self, user_id):
        return self.db.query(
            "SELECT COUNT(*) AS c FROM notifications "
            "WHERE user_id = %s AND is_read = 0",
            (user_id,),
            one=True
        )["c"]

    def mark_all_read(self, user_id):
        self.db.execute(
            "UPDATE notifications SET is_read = 1 WHERE user_id = %s",
            (user_id,)
        )
        if isinstance(rating, bool):
            raise ValueError("Rating must be an integer between 1 and 5.")

        if isinstance(rating, str):
            if not rating.strip().isdigit():
                raise ValueError("Rating must be an integer between 1 and 5.")
            rating = int(rating.strip())
        elif not isinstance(rating, int):
            raise ValueError("Rating must be an integer between 1 and 5.")

        if not 1 <= rating <= 5:
            raise ValueError("Rating must be between 1 and 5.")

        if not isinstance(comment, str):
            raise ValueError("Comment must be text.")

        comment = comment.strip()

        if len(comment) > 500:
            raise ValueError("Comment cannot exceed 500 characters.")

        return self.db.execute(
            "INSERT INTO reviews (provider_id, user_id, rating, comment, created_at) "
            "VALUES (%s, %s, %s, %s, %s)", (provider_id, user_id, rating, comment, now()))
