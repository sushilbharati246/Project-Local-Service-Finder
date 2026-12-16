(() => {
    'use strict';

    const $ = (selector, root = document) => root.querySelector(selector);
    const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
    const csrfToken = () => (($('meta[name="csrf-token"]') || {}).content || '');

    /* ---------- toast ---------- */
    function toast(message, type = 'info') {
        const box = $('#toasts');
        if (!box) return;
        const item = document.createElement('div');
        item.className = 'toast ' + type;
        item.textContent = message;
        box.appendChild(item);
        setTimeout(() => item.remove(), 4500);
    }

    /* ---------- POST helper (sends the CSRF token) ---------- */
    async function postJSON(url, body) {
        const response = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
            body: JSON.stringify(body),
            credentials: 'same-origin',
        });
        let data = {};
        try { data = await response.json(); } catch (error) { /* not JSON */ }
        return { ok: response.ok, status: response.status, data };
    }

    /* ---------- theme ---------- */
    const root = document.documentElement;
    try {
        const saved = localStorage.getItem('lsf-theme');
        if (saved) root.dataset.theme = saved;
    } catch (error) { /* storage blocked */ }
    const themeToggle = $('#themeToggle');
    if (themeToggle) {
        themeToggle.addEventListener('click', () => {
            const dark = root.dataset.theme
                ? root.dataset.theme === 'dark'
                : window.matchMedia('(prefers-color-scheme: dark)').matches;
            root.dataset.theme = dark ? 'light' : 'dark';
            try { localStorage.setItem('lsf-theme', root.dataset.theme); } catch (error) { /* ignore */ }
        });
    }

    /* ---------- mobile menu ---------- */
    const navToggle = $('#navToggle');
    if (navToggle) {
        navToggle.addEventListener('click', () => {
            const open = $('#navMenu').classList.toggle('open');
            navToggle.setAttribute('aria-expanded', String(open));
        });
    }

    /* ---------- flash messages ---------- */
    $$('.flash').forEach((flash) => {
        $('.flash-close', flash).addEventListener('click', () => flash.remove());
        setTimeout(() => flash.remove(), 9000);
    });

    /* ---------- scroll reveal ---------- */
    const revealItems = $$('.reveal');
    if ('IntersectionObserver' in window) {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (entry.isIntersecting) { entry.target.classList.add('in'); observer.unobserve(entry.target); }
            });
        }, { threshold: 0.15 });
        revealItems.forEach((item) => observer.observe(item));
    } else {
        revealItems.forEach((item) => item.classList.add('in'));
    }

    /* ---------- show / hide password ---------- */
    $$('[data-toggle-password]').forEach((button) => {
        button.addEventListener('click', () => {
            const input = $('input', button.parentElement);
            const show = input.type === 'password';
            input.type = show ? 'text' : 'password';
            button.textContent = show ? 'Hide' : 'Show';
        });
    });

    /* ---------- password strength + match (register page) ---------- */
    const password = $('#password');
    if (password) {
        const bar = $('#meterBar');
        const confirm = $('#confirmPassword');
        const hint = $('#matchHint');

        const checkPassword = () => {
            const value = password.value;
            const rules = {
                length: value.length >= 8,
                letter: /[A-Za-z]/.test(value),
                number: /\d/.test(value),
            };
            let score = Object.values(rules).filter(Boolean).length;
            if (value.length >= 12 && /[^A-Za-z0-9]/.test(value)) score += 1;
            $$('#rules li').forEach((li) => li.classList.toggle('ok', rules[li.dataset.rule]));
            bar.style.width = (score / 4 * 100) + '%';
            bar.style.background = score <= 1 ? 'var(--danger)' : score <= 3 ? 'var(--accent)' : 'var(--ok)';
            checkMatch();
        };
        const checkMatch = () => {
            if (!confirm.value) { hint.textContent = ''; hint.className = 'hint'; return; }
            const same = confirm.value === password.value;
            hint.textContent = same ? 'Passwords match' : 'Passwords do not match yet';
            hint.className = 'hint ' + (same ? 'good' : 'bad');
        };
        password.addEventListener('input', checkPassword);
        confirm.addEventListener('input', checkMatch);
    }

    /* ---------- dialogs ---------- */
    $$('[data-open-dialog]').forEach((button) => {
        button.addEventListener('click', () => $('#' + button.dataset.openDialog).showModal());
    });
    $$('[data-close-dialog]').forEach((button) => {
        button.addEventListener('click', () => button.closest('dialog').close());
    });

    /* ---------- delete account: button unlocks only when DELETE is typed ---------- */
    const confirmText = $('#confirmText');
    if (confirmText) {
        confirmText.addEventListener('input', () => {
            $('#confirmDelete').disabled = confirmText.value.trim() !== 'DELETE';
        });
    }

    /* ---------- location consent switch (settings page) ---------- */
    $$('[data-consent-toggle]').forEach((toggle) => {
        toggle.addEventListener('change', async () => {
            const wanted = toggle.checked;
            toggle.disabled = true;
            const { ok, data } = await postJSON(toggle.dataset.url, {
                consent_type: toggle.dataset.consentToggle,
                granted: wanted,
            });
            toggle.disabled = false;
            if (!ok) {
                toggle.checked = !wanted;
                toast(data.message || 'Could not save your choice.', 'error');
                return;
            }
            toast(data.message);
            $$('[data-action="use-location"]').forEach((button) => { button.dataset.consented = String(wanted); });
            if (!wanted) $$('[data-location-text]').forEach((el) => { el.textContent = 'No location is saved.'; });
        });
    });

    /* ---------- "Use my location": asks for consent first, collects only on click ---------- */
    const consentDialog = $('#consentDialog');

    function getPosition() {
        return new Promise((resolve, reject) => {
            if (!navigator.geolocation) { reject(new Error('Your browser does not support location.')); return; }
            navigator.geolocation.getCurrentPosition(resolve, reject, { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 });
        });
    }

    function askConsent() {
        return new Promise((resolve) => {
            consentDialog.addEventListener('close', () => resolve(consentDialog.returnValue === 'allow'), { once: true });
            consentDialog.returnValue = '';
            consentDialog.showModal();
        });
    }

    $$('[data-action="use-location"]').forEach((button) => {
        button.addEventListener('click', async () => {
            const label = button.textContent;
            try {
                if (button.dataset.consented !== 'true') {
                    if (!consentDialog || !(await askConsent())) return;
                    const consent = await postJSON(button.dataset.consentUrl, { consent_type: 'location', granted: true });
                    if (!consent.ok) { toast(consent.data.message || 'Could not save consent.', 'error'); return; }
                    $$('[data-action="use-location"]').forEach((b) => { b.dataset.consented = 'true'; });
                    const toggle = $('[data-consent-toggle="location"]');
                    if (toggle) toggle.checked = true;
                    const badge = $('#locationBadge');
                    if (badge) { badge.textContent = 'Consent given'; badge.className = 'badge badge-ok'; }
                }

                button.disabled = true;
                button.textContent = 'Finding you…';
                const position = await getPosition();
                const result = await postJSON(button.dataset.locationUrl, {
                    latitude: position.coords.latitude,
                    longitude: position.coords.longitude,
                });
                if (!result.ok) { toast(result.data.message || 'Could not save your location.', 'error'); return; }
                $$('[data-location-text]').forEach((el) => {
                    el.textContent = 'Last shared: ' + result.data.latitude + ', ' + result.data.longitude + ' (rounded)';
                });
                toast(result.data.message);
            } catch (error) {
                toast(error.code === 1 ? 'Location permission was denied in your browser.' : (error.message || 'Could not get your location.'), 'error');
            } finally {
                button.disabled = false;
                button.textContent = label;
            }
        });
    });
})();
