"""US 10.2 Part 2: display language for the current browser session."""
from flask import current_app, flash, redirect, render_template, request, url_for

from app.controllers.admin_controller import check_csrf
from app.models.language import LanguageCatalog


class SettingsController:
    def current_language(self):
        return LanguageCatalog.normalize(request.cookies.get(LanguageCatalog.COOKIE_NAME))

    def template_context(self):
        language = self.current_language()

        def translate(message, **values):
            return LanguageCatalog.translate(language, message, **values)

        def status_label(value, capitalize=True):
            label = translate(value)
            return label.capitalize() if capitalize and language == 'en' else label

        return {
            'language': language,
            'tr': translate,
            'status_label': status_label,
            'system_message': lambda message: LanguageCatalog.system_message(language, message),
            'booking_status_labels': {key: status_label(key) for key in ('pending', 'confirmed', 'declined')},
        }

    def language(self):
        if request.method == 'POST':
            check_csrf()
            selected = request.form.get('language')
            if selected not in LanguageCatalog.SUPPORTED:
                flash('Select a supported language.', 'error')
                return render_template('settings/language.html'), 400
            flash('Language updated.', 'success')
            response = redirect(url_for('settings.language'), code=303)
            # Independent of the persistent login session. Part 3 will add a
            # durable preference. No max_age/expires means a browser-session cookie.
            response.set_cookie(LanguageCatalog.COOKIE_NAME, selected,
                                httponly=True, samesite='Lax',
                                secure=current_app.config['SESSION_COOKIE_SECURE'], path='/')
            return response
        return render_template('settings/language.html')
