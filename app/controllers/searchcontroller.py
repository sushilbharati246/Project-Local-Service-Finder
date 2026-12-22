from flask import render_template, request, jsonify
from app.controllers.basecontroller import BaseController
from app.models.searchmodel import SearchModel


class SearchController(BaseController):
    """User Story 2.2: search page and the suggestions that appear while the user types."""

    def __init__(self):
        pass

    def results(self):
        """GET /search?q=plumber - the results page (open to everyone, no login needed)."""
        with SearchModel() as search:
            query = search.clean(request.args.get("q", ""))
            providers = [card.to_dict() for card in search.search(query)] if query else []
            popular = search.popular_categories()
        return render_template("search.html", q=query, searched=bool(query),
                               providers=providers, popular=popular)

    def suggestions(self):
        """GET /api/search/suggestions?q=pl - JSON list used by the search box."""
        with SearchModel() as search:
            query = search.clean(request.args.get("q", ""))
            items = search.suggest(query) if query else search.popular_categories()
        response = jsonify(ok=True, query=query, popular=not query, suggestions=items)
        response.headers["Cache-Control"] = "no-store"
        return response
