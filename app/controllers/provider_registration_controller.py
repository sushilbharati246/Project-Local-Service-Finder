
"""US 1.2 - Provider registration and profile management."""
from flask import abort, flash, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from app.controllers.admin_controller import check_csrf
from app.controllers.auth_controller import current_user
from app.models.provider import ProviderModel
from app.models.user import UserModel


class ProviderRegistrationController:
    def __init__(self):
        self.usermodel = UserModel()
        self.providermodel = ProviderModel()

    @staticmethod
    def _profile_values(form):
        name = form.get("full_name", "").strip()
        email = form.get("email", "").strip().lower()
        password = form.get("password", "")
        category = form.get("category", "").strip()
        location = form.get("location", "").strip()
        phone = form.get("phone", "").strip()
        experience_text = form.get("experience_years", "0").strip()

        # Validate required fields, including password
        if not all([name, email, password, category, location, phone]):
            raise ValueError("Please complete all required profile fields.")

        if len(name) > 120 or len(email) > 150 or len(category) > 80 or len(location) > 150 or len(phone) > 30:
            raise ValueError("One or more fields are longer than allowed.")

        if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")

        if len(password) < 8:
            raise ValueError("Password must contain at least 8 characters.")

        try:
            experience = int(experience_text)
        except ValueError:
            raise ValueError("Experience must be a whole number.")

        if experience < 0 or experience > 60:
            raise ValueError("Experience must be between 0 and 60 years.")

        return name, email, password, category, experience, location, phone

    @staticmethod
    def _services_from_form(form, require_one=True):
        names = form.getlist("service_name[]")
        descriptions = form.getlist("service_description[]")
        prices = form.getlist("service_price[]")
        ids = form.getlist("service_id[]")
        deleted = set(form.getlist("service_delete[]"))
        services = []

        for i, name in enumerate(names):
            name = name.strip()
            description = descriptions[i].strip() if i < len(descriptions) else ""
            price_text = prices[i].strip() if i < len(prices) else ""
            service_id = ids[i].strip() if i < len(ids) else ""

            if service_id and service_id in deleted:
                services.append({"id": service_id, "delete": True})
                continue

            if not name and not description and not price_text and not service_id:
                continue

            if not name:
                raise ValueError("Every service needs a name.")

            try:
                price = int(price_text)
            except ValueError:
                raise ValueError("Service prices must be whole numbers.")

            if price < 0:
                raise ValueError("Service prices cannot be negative.")

            services.append({
                "id": service_id,
                "name": name,
                "description": description,
                "price": price,
                "delete": False
            })

        active = [s for s in services if not s.get("delete")]

        if require_one and not active:
            raise ValueError("Add at least one service with its price.")

        return services

    def register(self):
        if current_user():
            flash("You are already logged in.", "info")
            return redirect(url_for("user.home"))

        if request.method == "GET":
            return render_template("provider/register.html")

        check_csrf()

        try:
            name, email, password, category, experience, location, phone = (
                self._profile_values(request.form)
            )

            services = self._services_from_form(request.form)

            if self.usermodel.get_by_email(email):
                raise ValueError("An account with this email already exists.")

            db = self.usermodel.db

            with db.transaction():
                user_id = self.usermodel.create(
                    name,
                    email,
                    phone,
                    generate_password_hash(password),
                    role="provider"
                )

                provider_id = self.providermodel.create(
                    user_id, category, experience, location, phone
                )

                for service in services:
                    self.providermodel.add_service(
                        provider_id,
                        service["name"],
                        service["description"],
                        service["price"]
                    )

            flash(
                "Your provider profile has been submitted and is pending admin verification.",
                "success"
            )
            return redirect(url_for("user.login"))

        except ValueError as error:
            flash(str(error), "error")
            return render_template(
                "provider/register.html",
                form=request.form
            ), 400

    def edit(self, user):
        provider = self.providermodel.db.query(
            "SELECT * FROM providers WHERE user_id = %s",
            (user["id"],),
            one=True
        )

        if not provider:
            abort(404)

        if request.method == "GET":
            return render_template(
                "provider/edit_profile.html",
                user=user,
                p=provider,
                services=self.providermodel.services_for_provider(provider["id"])
            )

        check_csrf()

        try:
            name = request.form.get("full_name", "").strip()
            category = request.form.get("category", "").strip()
            location = request.form.get("location", "").strip()
            phone = request.form.get("phone", "").strip()

            try:
                experience = int(request.form.get("experience_years", ""))
            except ValueError:
                raise ValueError("Experience must be a whole number.")

            if not all([name, category, location, phone]):
                raise ValueError("Please complete all required profile fields.")

            if experience < 0 or experience > 60:
                raise ValueError("Experience must be between 0 and 60 years.")

            services = self._services_from_form(request.form)

            db = self.usermodel.db

            with db.transaction():
                self.usermodel.update_provider_account(
                    user["id"], name, phone
                )

                self.providermodel.update_profile(
                    provider["id"],
                    category,
                    experience,
                    location,
                    phone
                )

                for service in services:
                    if service.get("delete"):
                        self.providermodel.delete_service(
                            provider["id"], int(service["id"])
                        )

                    elif service["id"]:
                        self.providermodel.update_service(
                            provider["id"],
                            int(service["id"]),
                            service["name"],
                            service["description"],
                            service["price"]
                        )

                    else:
                        self.providermodel.add_service(
                            provider["id"],
                            service["name"],
                            service["description"],
                            service["price"]
                        )

            flash("Your provider profile has been updated.", "success")
            return redirect(url_for("provider_profile.edit"))

        except ValueError as error:
            flash(str(error), "error")

            return render_template(
                "provider/edit_profile.html",
                user=user,
                p=provider,
                services=self.providermodel.services_for_provider(provider["id"])
            ), 400
