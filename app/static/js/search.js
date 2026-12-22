(() => {
    'use strict';

    /** One search box with live suggestions. Works with static/js/search.js markup in _searchbar.html. */
    class SearchSuggest {
        constructor(form) {
            this.form = form;
            this.input = form.querySelector('[data-search-input]');
            this.list = form.querySelector('.suggest-list');
            this.items = [];
            this.active = -1;
            this.timer = null;
            this.controller = null;
            this.url = '/api/search/suggestions';
            this.bind();
        }

        bind() {
            this.input.addEventListener('input', () => this.schedule());
            this.input.addEventListener('focus', () => this.schedule(0));
            this.input.addEventListener('keydown', (event) => this.onKey(event));
            document.addEventListener('click', (event) => { if (!this.form.contains(event.target)) this.close(); });
        }

        schedule(delay = 180) {              // debounce: wait until the user pauses typing
            clearTimeout(this.timer);
            this.timer = setTimeout(() => this.load(), delay);
        }

        async load() {
            const text = this.input.value.trim();
            if (this.controller) this.controller.abort();   // drop the slower, older request
            this.controller = new AbortController();
            try {
                const response = await fetch(this.url + '?q=' + encodeURIComponent(text),
                    { signal: this.controller.signal, credentials: 'same-origin' });
                if (!response.ok) throw new Error('bad response');
                const data = await response.json();
                this.render(data.suggestions, text, data.popular);
            } catch (error) {
                if (error.name !== 'AbortError') this.close();
            }
        }

        highlight(label, text) {              // <mark> around the typed part, built without innerHTML
            const fragment = document.createDocumentFragment();
            const at = text ? label.toLowerCase().indexOf(text.toLowerCase()) : -1;
            if (at < 0) { fragment.append(label); return fragment; }
            const mark = document.createElement('mark');
            mark.textContent = label.slice(at, at + text.length);
            fragment.append(label.slice(0, at), mark, label.slice(at + text.length));
            return fragment;
        }

        render(items, text, popular) {
            this.items = items;
            this.active = -1;
            this.list.replaceChildren();
            if (popular && items.length) {
                const head = document.createElement('li');
                head.className = 'suggest-head';
                head.setAttribute('role', 'presentation');
                head.textContent = 'Popular services';
                this.list.append(head);
            }
            if (!items.length) {
                const none = document.createElement('li');
                none.className = 'suggest-none';
                none.setAttribute('role', 'presentation');
                none.textContent = 'No suggestions. Press Enter to search anyway.';
                this.list.append(none);
            }
            items.forEach((item, index) => {
                const li = document.createElement('li');
                li.className = 'suggest-item';
                li.id = this.list.id + '-' + index;
                li.setAttribute('role', 'option');
                const icon = document.createElement('span');
                icon.className = 'suggest-icon';
                icon.textContent = item.icon;
                const label = document.createElement('span');
                label.className = 'suggest-label';
                label.append(this.highlight(item.label, text));
                const hint = document.createElement('small');
                hint.textContent = item.hint;
                li.append(icon, label, hint);
                li.addEventListener('mousedown', (event) => { event.preventDefault(); this.choose(index); });
                this.list.append(li);
            });
            this.open();
        }

        open() { this.list.hidden = false; this.input.setAttribute('aria-expanded', 'true'); }

        close() {
            this.list.hidden = true;
            this.active = -1;
            this.input.setAttribute('aria-expanded', 'false');
            this.input.removeAttribute('aria-activedescendant');
        }

        move(step) {
            if (!this.items.length) return;
            this.active = (this.active + step + this.items.length) % this.items.length;
            const nodes = this.list.querySelectorAll('.suggest-item');
            nodes.forEach((node, i) => node.classList.toggle('active', i === this.active));
            this.input.setAttribute('aria-activedescendant', nodes[this.active].id);
            nodes[this.active].scrollIntoView({ block: 'nearest' });
        }

        choose(index) {
            this.input.value = this.items[index].label;
            this.close();
            this.form.requestSubmit();
        }

        onKey(event) {
            if (event.key === 'ArrowDown') { event.preventDefault(); this.list.hidden ? this.load() : this.move(1); }
            else if (event.key === 'ArrowUp') { event.preventDefault(); this.move(-1); }
            else if (event.key === 'Escape') { this.close(); }
            else if (event.key === 'Enter' && this.active >= 0 && !this.list.hidden) {
                event.preventDefault();
                this.choose(this.active);
            }
        }
    }

    document.querySelectorAll('[data-search-form]').forEach((form) => new SearchSuggest(form));
})();
