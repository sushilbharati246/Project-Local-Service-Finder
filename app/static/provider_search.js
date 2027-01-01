document.addEventListener('DOMContentLoaded', () => {
    const input = document.querySelector('#provider-search-input');
    const suggestionsBox = document.querySelector('#provider-suggestions');
    const form = document.querySelector('#provider-search-form');

    if (!input || !suggestionsBox || !form) return;

    let timer = null;

    function closeSuggestions() {
        suggestionsBox.hidden = true;
        suggestionsBox.replaceChildren();
    }

    function selectSuggestion(value) {
        input.value = value;
        closeSuggestions();
        form.submit();
    }

    function displaySuggestions(items) {
        suggestionsBox.replaceChildren();

        if (!items.length) {
            closeSuggestions();
            return;
        }

        items.forEach(item => {
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'provider-suggestion';

            const value = document.createElement('span');
            value.textContent = item.suggestion;

            const type = document.createElement('span');
            type.className = 'provider-suggestion-type';
            type.textContent = item.suggestion_type;

            button.append(value, type);

            button.addEventListener('click', () => {
                selectSuggestion(item.suggestion);
            });

            suggestionsBox.appendChild(button);
        });

        suggestionsBox.hidden = false;
    }

    input.addEventListener('input', () => {
        clearTimeout(timer);

        const query = input.value.trim();

        if (query.length < 2) {
            closeSuggestions();
            return;
        }

        timer = setTimeout(async () => {
            try {
                const url = new URL(
                    input.dataset.suggestionsUrl,
                    window.location.origin
                );

                url.searchParams.set('q', query);

                const response = await fetch(url, {
                    headers: {
                        'Accept': 'application/json'
                    }
                });

                if (!response.ok) {
                    closeSuggestions();
                    return;
                }

                const items = await response.json();

                // Ignore results if the user has already typed something else.
                if (input.value.trim() === query) {
                    displaySuggestions(items);
                }

            } catch (error) {
                closeSuggestions();
            }

        }, 250);
    });

    document.addEventListener('click', event => {
        if (
            !input.contains(event.target) &&
            !suggestionsBox.contains(event.target)
        ) {
            closeSuggestions();
        }
    });

    input.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            closeSuggestions();
        }
    });
});