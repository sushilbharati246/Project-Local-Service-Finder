
"""US 1.2 - Provider registration and profile management."""

import os
import uuid

from flask import (
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename

from app.controllers.admin_controller import check_csrf
from app.controllers.auth_controller import current_user
from app.models.provider import ProviderModel, ProfileModel
from app.models.user import UserModel


class ProviderRegistrationController:

    MAX_DOCUMENTS = 5
    MAX_FILE_SIZE = 10 * 1024 * 1024

    def __init__(self):
        self.usermodel = UserModel()
        self.providermodel = ProviderModel()
        self.profilemodel = ProfileModel()

    @staticmethod
    def _profile_values(form):
        name = form.get("full_name", "").strip()
        email = form.get("email", "").strip().lower()
        password = form.get("password", "")
        category = form.get("category", "").strip()
        location = form.get("location", "").strip()
        phone = form.get("phone", "").strip()
        experience_text = form.get("experience_years", "0").strip()

        if not all([name, email, password, category, location, phone]):
            raise ValueError("Please complete all required profile fields.")

        if (
            len(name) > 120
            or len(email) > 150
            or len(category) > 80
            or len(location) > 150
            or len(phone) > 30
        ):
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

            if len(name) > 120:
                raise ValueError("Service name cannot exceed 120 characters.")

            if len(description) > 300:
                raise ValueError("Service description cannot exceed 300 characters.")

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
                "delete": False,
            })

        active = [service for service in services if not service.get("delete")]

        if require_one and not active:
            raise ValueError("Add at least one service with its price.")

        return services

    @staticmethod
    def _allowed_extensions(config_key, defaults):
        configured = current_app.config.get(config_key, defaults)
        return {
            str(extension).lower().lstrip(".")
            for extension in configured
        }

    @staticmethod
    def _file_size(upload):
        stream = upload.stream
        position = stream.tell()
        stream.seek(0, os.SEEK_END)
        size = stream.tell()
        stream.seek(position)
        return size

    def _validate_upload(self, upload, allowed_extensions, label):
        if not upload or not upload.filename:
            raise ValueError(f"Please select a {label}.")

        original_name = secure_filename(upload.filename)

        if not original_name or "." not in original_name:
            raise ValueError(f"The selected {label} has an invalid filename.")

        extension = original_name.rsplit(".", 1)[1].lower()

        if extension not in allowed_extensions:
            allowed_text = ", ".join(sorted(allowed_extensions))
            raise ValueError(
                f"Invalid {label} format. Allowed formats: {allowed_text}."
            )

        size = self._file_size(upload)

        if size <= 0:
            raise ValueError(f"The selected {label} is empty.")

        if size > self.MAX_FILE_SIZE:
            raise ValueError("Each uploaded file must be 10 MB or smaller.")

        return original_name, extension

    def _prepare_uploads(self):
        photo = request.files.get("profile_photo")

        documents = [
            upload
            for upload in request.files.getlist("verification_documents")
            if upload and upload.filename
        ]

        photo_extensions = self._allowed_extensions(
            "ALLOWED_PHOTO_EXTENSIONS",
            {"jpg", "jpeg", "png"},
        )

        document_extensions = self._allowed_extensions(
            "ALLOWED_DOCUMENT_EXTENSIONS",
            {"pdf", "jpg", "jpeg", "png"},
        )

        photo_name, photo_extension = self._validate_upload(
            photo,
            photo_extensions,
            "profile photo"
        )

        if not documents:
            raise ValueError("Please upload at least one verification document.")

        if len(documents) > self.MAX_DOCUMENTS:
            raise ValueError(
                f"You can upload a maximum of {self.MAX_DOCUMENTS} verification documents."
            )

        prepared_documents = []

        for upload in documents:
            original_name, extension = self._validate_upload(
                upload,
                document_extensions,
                "verification document"
            )

            prepared_documents.append({
                "upload": upload,
                "original_name": original_name,
                "stored_name": f"providers/documents/{uuid.uuid4().hex}.{extension}",
            })

        return {
            "photo": photo,
            "photo_original_name": photo_name,
            "photo_stored_name": (
                f"providers/photos/{uuid.uuid4().hex}.{photo_extension}"
            ),
            "documents": prepared_documents,
        }

    @staticmethod
    def _save_uploads(uploads):
        upload_root = os.path.abspath(current_app.config["UPLOAD_FOLDER"])
        saved_paths = []

        try:
            for relative_path, upload in uploads:
                absolute_path = os.path.abspath(
                    os.path.join(upload_root, relative_path)
                )

                if os.path.commonpath([upload_root, absolute_path]) != upload_root:
                    raise ValueError("Invalid upload destination.")

                os.makedirs(os.path.dirname(absolute_path), exist_ok=True)
                upload.save(absolute_path)
                saved_paths.append(absolute_path)

            return saved_paths

        except Exception:
            ProviderRegistrationController._remove_saved_files(saved_paths)
            raise

    @staticmethod
    def _remove_saved_files(paths):
        for path in paths:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except OSError:
                current_app.logger.exception(
                    "Could not clean up a provider upload."
                )

    def register(self):
        if current_user():
            flash("You are already logged in.", "info")
            return redirect(url_for("user.home"))

        categories = self.providermodel.active_categories()

        if request.method == "GET":
            return render_template(
                "provider/register.html",
                categories=categories
            )

        check_csrf()
        saved_paths = []

        try:
            (
                name,
                email,
                password,
                category,
                experience,
                location,
                phone,
            ) = self._profile_values(request.form)

            if not self.providermodel.category_exists(category):
                raise ValueError(
                    "Please select a valid active service category."
                )

            services = self._services_from_form(request.form)
            uploads = self._prepare_uploads()

            if self.usermodel.get_by_email(email):
                raise ValueError("An account with this email already exists.")

            upload_items = [
                (uploads["photo_stored_name"], uploads["photo"]),
            ]

            upload_items.extend(
                (document["stored_name"], document["upload"])
                for document in uploads["documents"]
            )

            saved_paths = self._save_uploads(upload_items)

            with self.usermodel.db.transaction():
                user_id = self.usermodel.create(
                    name,
                    email,
                    phone,
                    generate_password_hash(password),
                    role="provider",
                )

                provider_id = self.providermodel.create(
                    user_id,
                    category,
                    experience,
                    location,
                    phone
                )

                for service in services:
                    self.providermodel.add_service(
                        provider_id,
                        service["name"],
                        service["description"],
                        service["price"],
                    )

                self.profilemodel.add_media(
                    provider_id,
                    "photo",
                    uploads["photo_stored_name"],
                )

                for document in uploads["documents"]:
                    self.providermodel.add_document(
                        provider_id,
                        "verification",
                        document["original_name"],
                        document["stored_name"],
                    )

            flash(
                "Your provider profile has been submitted and is pending admin verification.",
                "success",
            )

            return redirect(url_for("user.login"))

        except ValueError as error:
            self._remove_saved_files(saved_paths)

            flash(str(error), "error")

            return render_template(
                "provider/register.html",
                form=request.form,
                categories=self.providermodel.active_categories(),
            ), 400

        except Exception:
            self._remove_saved_files(saved_paths)

            current_app.logger.exception("Provider registration failed.")

            flash(
                "We could not complete your registration. Please try again.",
                "error",
            )

            return render_template(
                "provider/register.html",
                form=request.form,
                categories=self.providermodel.active_categories(),
            ), 500

    def edit(self, user):
        provider = self.providermodel.db.query(
            "SELECT * FROM providers WHERE user_id = %s",
            (user["id"],),
            one=True,
        )

        if not provider:
            abort(404)

        categories = self.providermodel.active_categories()

        if request.method == "GET":
            return render_template(
                "provider/edit_profile.html",
                user=user,
                p=provider,
                services=self.providermodel.services_for_provider(provider["id"]),
                categories=categories,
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

            if (
                len(name) > 120
                or len(category) > 80
                or len(location) > 150
                or len(phone) > 30
            ):
                raise ValueError(
                    "One or more profile fields are longer than allowed."
                )

            if not self.providermodel.category_exists(category):
                raise ValueError(
                    "Please select a valid active service category."
                )

            if experience < 0 or experience > 60:
                raise ValueError("Experience must be between 0 and 60 years.")

            services = self._services_from_form(request.form)

            with self.usermodel.db.transaction():
                self.usermodel.update_provider_account(
                    user["id"],
                    name,
                    phone
                )

                self.providermodel.update_profile(
                    provider["id"],
                    category,
                    experience,
                    location,
                    phone,
                )

                for service in services:
                    if service.get("delete"):
                        self.providermodel.delete_service(
                            provider["id"],
                            int(service["id"])
                        )

                    elif service["id"]:
                        self.providermodel.update_service(
                            provider["id"],
                            int(service["id"]),
                            service["name"],
                            service["description"],
                            service["price"],
                        )

                    else:
                        self.providermodel.add_service(
                            provider["id"],
                            service["name"],
                            service["description"],
                            service["price"],
                        )

            flash("Your provider profile has been updated.", "success")

            return redirect(url_for("provider_profile.edit"))

        except ValueError as error:
            flash(str(error), "error")

            return render_template(
                "provider/edit_profile.html",
                user=user,
                p=provider,
                services=self.providermodel.services_for_provider(provider["id"]),
                categories=self.providermodel.active_categories(),
            ), 400
