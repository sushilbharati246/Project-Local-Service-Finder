from app.models.base_model import BaseModel


class SearchModel(BaseModel):

    def suggestions(self, query):
        if not query or len(query) < 2:
            return []

        search = f"%{query}%"

        sql = """
            SELECT suggestion, suggestion_type
            FROM (
                SELECT u.full_name AS suggestion,
                       'Provider' AS suggestion_type
                FROM providers p
                JOIN users u ON u.id = p.user_id
                WHERE p.verification_status = 'approved'
                  AND u.status = 'active'
                  AND u.full_name LIKE %s

                UNION

                SELECT p.category AS suggestion,
                       'Category' AS suggestion_type
                FROM providers p
                JOIN users u ON u.id = p.user_id
                WHERE p.verification_status = 'approved'
                  AND u.status = 'active'
                  AND p.category LIKE %s

                UNION

                SELECT p.location AS suggestion,
                       'Location' AS suggestion_type
                FROM providers p
                JOIN users u ON u.id = p.user_id
                WHERE p.verification_status = 'approved'
                  AND u.status = 'active'
                  AND p.location LIKE %s
            ) AS suggestions
            WHERE suggestion IS NOT NULL
              AND suggestion != ''
            ORDER BY suggestion
            LIMIT 8
        """

        return self.db.query(sql, (search, search, search))