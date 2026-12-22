"""US 10.2 Part 2: persistent display language preference."""
from flask import abort, current_app, flash, redirect, render_template, request, url_for

from app.controllers.admin_controller import check_csrf
from app.models.language import LanguageCatalog
from app.models.notification_preferences import NotificationPreferences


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
            'booking_status_labels': {key: status_label(key) for key in ('pending', 'confirmed', 'declined', 'cancelled')},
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
            # Independent of the login session; survives logout and browser restart.
            response.set_cookie(LanguageCatalog.COOKIE_NAME, selected,
                                max_age=365 * 24 * 60 * 60, httponly=True, samesite='Lax',
                                secure=current_app.config['SESSION_COOKIE_SECURE'], path='/')
            return response
        return render_template('settings/language.html')

    def notifications(self, user):
        """US 8.1 Part 6: choose which booking alert categories are delivered."""
        if user['role'] not in NotificationPreferences.ROLES:
            abort(404)   # administrators receive no booking alerts
        preferences = NotificationPreferences()
        if request.method == 'POST':
            check_csrf()
            # Only known category keys count; anything else in the form is ignored.
            preferences.save(user['id'], request.form.getlist('categories'))
            flash('Notification settings saved.', 'success')
            return redirect(url_for('settings.notifications'), code=303)
        enabled = preferences.for_user(user['id'])
        categories = [dict(key=key, title=NotificationPreferences.INFO[key][0],
                           description=NotificationPreferences.INFO[key][1], enabled=enabled[key])
                      for key in NotificationPreferences.CATEGORIES]
        return render_template('settings/notifications.html', categories=categories)
