"""Provider discovery, search, filtering and public profiles."""

import os

from flask import (
    abort,
    current_app,
    jsonify,
    render_template,
    request,
    send_from_directory,
    session
)

from app.models.availability import AvailabilityModel
from app.models.provider import ProfileModel
from app.models.search_model import SearchModel
from app.models.consentmodel import ConsentModel
from app.models.locationmodel import LocationModel
from app.models.nearby_provider import NearbyProviderModel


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

class ProviderController:
    def __init__(self):
        self.profilemodel = ProfileModel()
        self.availability = AvailabilityModel()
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

    def nearby_page(self):
        return render_template("provider/nearby.html")

    def nearby_providers(self):
        user_id = session.get("user_id")

        if not user_id:
            return jsonify(
                ok=False,
                message="Please log in first."
            ), 401

        try:
            radius = float(request.args.get("radius", "10"))

            if not 0 < radius <= 100:
                raise ValueError

        except (TypeError, ValueError):
            return jsonify(
                ok=False,
                message="Radius must be between 0 and 100 km."
            ), 400

        search = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()

        with ConsentModel() as consents:
            if not consents.has_consent(user_id, "location"):
                return jsonify(
                    ok=False,
                    message="Please grant location consent in settings first."
                ), 403

            location = LocationModel(consents.db).get(user_id)

            if not location:
                return jsonify(
                    ok=False,
                    message="Please save your location first."
                ), 400

            nearby_model = NearbyProviderModel(consents.db)

            providers = nearby_model.find(
                latitude=location["latitude"],
                longitude=location["longitude"],
                radius_km=radius,
                search=search,
                category=category
            )

        results = [
            {
                "id": provider["id"],
                "name": provider["full_name"],
                "category": provider["category"],
                "location": provider["location"],
                "distance_km": provider["distance_km"]
            }
            for provider in providers
        ]

        return jsonify(
            ok=True,
            radius_km=radius,
            count=len(results),
            providers=results
        )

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
            schedule=self.availability.schedule(provider_id),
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