(() => {
    const button = document.getElementById("locateProviders");

    if (!button) {
        return;
    }

    const status = document.getElementById("nearbyStatus");
    const results = document.getElementById("nearbyResults");
    const radius = document.getElementById("nearbyRadius");
    const query = document.getElementById("nearbyQuery");

    async function search() {
        status.textContent = "Searching nearby providers...";
        results.replaceChildren();

        button.disabled = true;

        try {
            const url = new URL("/providers/nearby", window.location.origin);

            url.search = new URLSearchParams({
                radius: radius.value,
                q: query.value.trim()
            });

            const response = await fetch(url);
            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.message || data.error || "Search failed."
                );
            }

            show(data.providers || []);

        } catch (error) {
            status.textContent = error.message;

        } finally {
            button.disabled = false;
        }
    }

    function show(items) {
        results.replaceChildren();

        if (!items.length) {
            status.textContent =
                "No verified providers were found in this radius.";
            return;
        }

        status.textContent =
            `Found ${items.length} provider(s), nearest first.`;

        items.forEach(provider => {
            const card = document.createElement("article");
            card.className = "card pcard";

            const link = document.createElement("a");
            link.href = `/provider/${encodeURIComponent(provider.id)}`;
            link.textContent = provider.name;

            const detail = document.createElement("p");
            detail.textContent =
                `${provider.category} · ${provider.location || "Location not specified"} · ${provider.distance_km} km away`;

            card.append(link, detail);
            results.append(card);
        });
    }

    button.addEventListener("click", search);

    radius.addEventListener("change", search);

    query.addEventListener("keydown", event => {
        if (event.key === "Enter") {
            search();
        }
    });
})();