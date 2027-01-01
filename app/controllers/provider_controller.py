
"""US 4.1 - data needed to show a provider's public profile and search providers."""

import os

from flask import (
    abort,
    current_app,
    jsonify,
    render_template,
    request,
    send_from_directory
)

from app.models.provider import ProfileModel
from app.models.search_model import SearchModel


class ProviderController:

    def __init__(self):
        self.profilemodel = ProfileModel()
        self.searchmodel = SearchModel()

    def provider_list(self):
        search = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()
        min_rating = request.args.get("min_rating", "").strip()
        max_price = request.args.get("max_price", "").strip()
        sort = request.args.get("sort", "name").strip()

        if min_rating not in ("", "1", "2", "3", "4", "5"):
            min_rating = ""

        if max_price:
            try:
                if float(max_price) < 0:
                    max_price = ""
            except ValueError:
                max_price = ""

        if sort not in ("name", "rating", "price_low", "price_high"):
            sort = "name"

        providers = self.profilemodel.list_public(
            search=search,
            category=category,
            min_rating=min_rating,
            max_price=max_price,
            sort=sort
        )

        return render_template(
            "provider/provider_list.html",
            search=search,
            category=category,
            min_rating=min_rating,
            max_price=max_price,
            sort=sort,
            providers=providers,
            categories=self.profilemodel.categories()
        )

    def provider_suggestions(self):
        query = request.args.get("q", "").strip()

        if len(query) < 2:
            return jsonify([])

        suggestions = self.searchmodel.suggestions(query)
        return jsonify(suggestions)

    def provider_profile(self, provider_id):
        provider = self.profilemodel.get_public(provider_id)

        if not provider:
            abort(404)

        services = self.profilemodel.services(provider_id)
        prices = [s["price"] for s in services]

        return render_template(
            "provider/provider_profile.html",
            p=provider,
            services=services,
            min_price=min(prices) if prices else None,
            photo_id=self.profilemodel.photo_id(provider_id),
            portfolio=self.profilemodel.portfolio(provider_id),
            rating=self.profilemodel.rating_summary(provider_id),
            reviews=self.profilemodel.reviews(provider_id)
        )

    def media(self, media_id):
        item = self.profilemodel.media(media_id) or abort(404)

        return send_from_directory(
            current_app.config["UPLOAD_FOLDER"],
            os.path.basename(item["stored_name"])
        )
