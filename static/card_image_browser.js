(function () {
    function parseImageItems(browser) {
        try {
            const items = JSON.parse(browser.dataset.cardImages || "[]");
            return Array.isArray(items)
                ? items.filter((item) => item && item.src)
                : [];
        } catch {
            return [];
        }
    }

    function imageLabel(item, index) {
        return item.label || `Image ${index + 1}`;
    }

    function updateBrowserState(state) {
        const { browser, mainImage, items, index } = state;
        if (!items.length) return;
        const selected = items[index];
        mainImage.src = selected.src;
        mainImage.alt = `${browser.dataset.cardImageAlt || "Card"} — ${imageLabel(selected, index)}`;
        browser.dataset.cardImageIndex = String(index);
        const cropLink = browser.closest(".card-editor-media")
            ?.querySelector("[data-card-crop-link]");
        if (cropLink && selected.path) {
            const cropUrl = new URL(cropLink.href, window.location.href);
            cropUrl.searchParams.set("image_path", selected.path);
            cropUrl.searchParams.set("image_slot", selected.slot);
            cropLink.href = `${cropUrl.pathname}${cropUrl.search}${cropUrl.hash}`;
        }
        if (state.counter) {
            state.counter.textContent = `${index + 1} / ${items.length} · ${imageLabel(selected, index)}`;
        }
        state.thumbnails?.querySelectorAll("[data-card-image-index]")
            .forEach((button) => {
                const active = Number(button.dataset.cardImageIndex) === index;
                button.classList.toggle("is-active", active);
                button.setAttribute("aria-current", String(active));
            });
        state.previousButton?.setAttribute(
            "aria-label",
            `Previous image, ${imageLabel(items[(index - 1 + items.length) % items.length], (index - 1 + items.length) % items.length)}`
        );
        state.nextButton?.setAttribute(
            "aria-label",
            `Next image, ${imageLabel(items[(index + 1) % items.length], (index + 1) % items.length)}`
        );
    }

    function showImage(state, index) {
        if (!state.items.length) return;
        state.index = (index + state.items.length) % state.items.length;
        updateBrowserState(state);
    }

    function makeControl(label, direction, state) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = `card-image-browser-control is-${direction}`;
        button.dataset.cardImageNavigate = direction;
        button.setAttribute("aria-label", label);
        button.textContent = direction === "previous" ? "‹" : "›";
        button.addEventListener("click", (event) => {
            event.preventDefault();
            event.stopPropagation();
            showImage(state, state.index + (direction === "next" ? 1 : -1));
        });
        return button;
    }

    function buildBrowserControls(state) {
        const { browser, stage, items } = state;
        stage.querySelector("[data-card-image-controls]")?.remove();
        state.thumbnails?.remove();
        state.counter?.remove();
        state.previousButton = null;
        state.nextButton = null;
        state.thumbnails = null;
        state.counter = null;
        if (items.length <= 1) return;

        const controls = document.createElement("div");
        controls.className = "card-image-browser-controls";
        controls.dataset.cardImageControls = "";
        state.previousButton = makeControl("Previous image", "previous", state);
        state.nextButton = makeControl("Next image", "next", state);
        controls.append(state.previousButton, state.nextButton);
        stage.append(controls);

        state.counter = document.createElement("span");
        state.counter.className = "card-image-browser-counter";
        state.counter.setAttribute("aria-live", "polite");
        state.counter.setAttribute("aria-atomic", "true");
        browser.append(state.counter);

        state.thumbnails = document.createElement("div");
        state.thumbnails.className = "card-image-browser-thumbnails";
        state.thumbnails.setAttribute("role", "group");
        state.thumbnails.setAttribute("aria-label", "Choose card image");
        items.forEach((item, index) => {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "card-image-browser-thumbnail";
            button.dataset.cardImageIndex = String(index);
            button.setAttribute("aria-label", `Show ${imageLabel(item, index)}`);
            button.addEventListener("click", (event) => {
                event.preventDefault();
                event.stopPropagation();
                showImage(state, index);
            });

            const thumbnail = document.createElement("img");
            thumbnail.src = item.src;
            thumbnail.alt = "";
            thumbnail.loading = "lazy";
            thumbnail.decoding = "async";
            thumbnail.setAttribute("aria-hidden", "true");
            button.append(thumbnail);
            state.thumbnails.append(button);
        });
        browser.append(state.thumbnails);
    }

    function updateCardImageBrowser(browser, imageItems) {
        const items = Array.isArray(imageItems)
            ? imageItems.filter((item) => item && item.src)
            : [];
        let state = browser.cardImageBrowserState;
        if (!state) {
            const mainImage = browser.querySelector("[data-card-image]");
            if (!mainImage) return;
            const stage = document.createElement("div");
            stage.className = "card-image-browser-stage";
            browser.insertBefore(stage, mainImage);
            stage.append(mainImage);
            state = {
                browser,
                stage,
                mainImage,
                items: [],
                index: 0,
                startX: null,
                suppressClick: false,
                previousButton: null,
                nextButton: null,
                thumbnails: null,
                counter: null
            };
            browser.cardImageBrowserState = state;
            stage.tabIndex = 0;
            stage.addEventListener("keydown", (event) => {
                if (event.key === "ArrowLeft") {
                    event.preventDefault();
                    showImage(state, state.index - 1);
                } else if (event.key === "ArrowRight") {
                    event.preventDefault();
                    showImage(state, state.index + 1);
                }
            });
            stage.addEventListener("pointerdown", (event) => {
                if (event.pointerType === "touch") state.startX = event.clientX;
            }, { passive: true });
            stage.addEventListener("pointerup", (event) => {
                if (state.startX === null) return;
                const delta = event.clientX - state.startX;
                state.startX = null;
                if (Math.abs(delta) < 40) return;
                state.suppressClick = true;
                showImage(state, state.index + (delta < 0 ? 1 : -1));
                window.setTimeout(() => {
                    state.suppressClick = false;
                }, 0);
            }, { passive: true });
            stage.addEventListener("click", (event) => {
                if (!state.suppressClick) return;
                event.preventDefault();
                event.stopPropagation();
                state.suppressClick = false;
            });
        }

        state.items = items;
        state.index = Math.min(state.index, Math.max(0, items.length - 1));
        browser.dataset.cardImages = JSON.stringify(items);
        if (!items.length) {
            state.mainImage.removeAttribute("src");
            state.mainImage.hidden = true;
            buildBrowserControls(state);
            return;
        }
        state.mainImage.hidden = false;
        buildBrowserControls(state);
        updateBrowserState(state);
    }

    function initializeCardImageBrowsers(root = document) {
        const browsers = [];
        if (root.matches?.("[data-card-image-browser]")) browsers.push(root);
        browsers.push(...root.querySelectorAll("[data-card-image-browser]"));
        browsers.forEach((browser) => {
            let items = parseImageItems(browser);
            if (!items.length) {
                const image = browser.querySelector("[data-card-image]");
                if (image?.getAttribute("src")) {
                    items = [{
                        label: "Front",
                        kind: "front",
                        src: image.getAttribute("src")
                    }];
                }
            }
            updateCardImageBrowser(browser, items);
        });
    }

    window.initializeCardImageBrowsers = initializeCardImageBrowsers;
    window.updateCardImageBrowser = updateCardImageBrowser;

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", () => {
            initializeCardImageBrowsers(document);
        });
    } else {
        initializeCardImageBrowsers(document);
    }
})();
