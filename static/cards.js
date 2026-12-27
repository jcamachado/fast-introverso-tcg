let cardCheckboxes = Array.from(document.querySelectorAll(".select-checkbox"));
const shareGridButton = document.getElementById("shareGridButton");
const shareGridLabel = document.getElementById("shareGridLabel");
const gridDescriptionInput = document.getElementById("gridDescriptionInput");
const gridStyleSelect = document.getElementById("gridStyleSelect");
const gridDescriptionModal = document.getElementById("gridDescriptionModal");
const gridDescriptionForm = document.getElementById("gridDescriptionForm");
const deleteSelectedButton = document.getElementById("deleteSelectedButton");
const deleteSelectedForm = document.getElementById("deleteSelectedForm");
const deleteSelectedIdsInput = document.getElementById("deleteSelectedIds");
const selectedSummary = document.getElementById("selectedSummary");
const actionStatus = document.getElementById("cardActionStatus");
const selectAllCardsButton = document.getElementById("selectAllCardsButton");
const selectAllCardsLabel = document.getElementById("selectAllCardsLabel");
const bulkEditCardsButton = document.getElementById("bulkEditCardsButton");
const bulkEditCardsModal = document.getElementById("bulkEditCardsModal");
const bulkEditCardsForm = document.getElementById("bulkEditCardsForm");
const bulkEditCardsCount = document.getElementById("bulkEditCardsCount");
const bulkEditCondition = document.getElementById("bulkEditCondition");
const bulkEditValue = document.getElementById("bulkEditValue");
const bulkEditGroup = document.getElementById("bulkEditGroup");
const bulkEditStatus = document.getElementById("bulkEditStatus");
const bulkEditSubmitButton = document.getElementById("bulkEditSubmitButton");
const groupOperationFeedback = document.getElementById("groupOperationFeedback");
const addSelectedToGroupButton = document.getElementById("addSelectedToGroupButton");
const addSelectedToGroupModal = document.getElementById("addSelectedToGroupModal");
const addSelectedToGroupForm = document.getElementById("addSelectedToGroupForm");
const addToGroupSelectedIds = document.getElementById("addToGroupSelectedIds");
const addToGroupId = document.getElementById("addToGroupId");
const addToGroupName = document.getElementById("addToGroupName");
const addToGroupOptions = document.getElementById("addToGroupOptions");
const confirmAddToGroupButton = document.getElementById("confirmAddToGroupButton");
const addToGroupError = document.getElementById("addToGroupError");
const cardGrid = document.getElementById("cardGrid");
const cardsEmptyState = document.getElementById("cardsEmptyState");
const cardTypeFilterEmpty = document.getElementById("cardTypeFilterEmpty");
const cardTypeFilters = Array.from(
    document.querySelectorAll("[data-card-type-filter]")
);
const priceFilterOperator = document.getElementById("priceFilterOperator");
const priceFilterValue = document.getElementById("priceFilterValue");
const cardNameSearch = document.getElementById("cardNameSearch");
const pokemonRegionFilter = document.getElementById("pokemonRegionFilter");
const hideZeroQuantityFilter = document.getElementById("hideZeroQuantityFilter");
const CARD_IMAGE_BATCH_SIZE = 25;

function saveCardListFilters() {
    try {
        sessionStorage.setItem("cardListFilters", JSON.stringify({
            priceOperator: priceFilterOperator.value,
            priceValue: priceFilterValue.value,
            nameQuery: cardNameSearch.value,
            region: pokemonRegionFilter.value
        }));
    } catch {
        return;
    }
}

function restoreCardListFilters() {
    let saved = null;
    try {
        saved = JSON.parse(sessionStorage.getItem("cardListFilters") || "null");
        sessionStorage.removeItem("cardListFilters");
    } catch {
        return;
    }
    if (!saved) return;
    if (["=", ">", "<"].includes(saved.priceOperator)) {
        priceFilterOperator.value = saved.priceOperator;
    }
    if (typeof saved.priceValue === "string") {
        priceFilterValue.value = saved.priceValue;
    }
    if (typeof saved.nameQuery === "string") {
        cardNameSearch.value = saved.nameQuery;
    }
    if (
        typeof saved.region === "string"
        && Array.from(pokemonRegionFilter.options)
            .some((option) => option.value === saved.region)
    ) {
        pokemonRegionFilter.value = saved.region;
    }
}

restoreCardListFilters();
const cardEditorModal = document.getElementById("cardEditorModal");
const cardEditorModalTitle = document.getElementById("cardEditorModalTitle");
const cardEditorModalStatus = document.getElementById("cardEditorModalStatus");
const cardEditorModalContent = document.getElementById("cardEditorModalContent");
const cardViewShareButton = document.getElementById("cardViewShareButton");
let gridDownloadRunning = false;
let gridDownloadDots = 0;
let gridDownloadTimer = null;
let cardEditorRequestId = 0;
let gridCardSelectionOverride = null;
let showGridModalAfterViewClose = false;
const lazyScriptPromises = new Map();

function loadScriptOnce(source) {
    if (lazyScriptPromises.has(source)) return lazyScriptPromises.get(source);
    const promise = new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = source;
        script.async = true;
        script.onload = resolve;
        script.onerror = () => {
            lazyScriptPromises.delete(source);
            reject(new Error(`Could not load ${source}.`));
        };
        document.head.append(script);
    });
    lazyScriptPromises.set(source, promise);
    return promise;
}

const cardLanguageFlagPaths = {
    "pt-br": "/static/template-imgs/flags/pt-br.png",
    portuguese: "/static/template-imgs/flags/pt-br.png",
    "português (brasil)": "/static/template-imgs/flags/pt-br.png",
    en: "/static/template-imgs/flags/en-us.png",
    "en-us": "/static/template-imgs/flags/en-us.png",
    english: "/static/template-imgs/flags/en-us.png",
    ja: "/static/template-imgs/flags/jp.png",
    jp: "/static/template-imgs/flags/jp.png",
    japanese: "/static/template-imgs/flags/jp.png",
    "日本語": "/static/template-imgs/flags/jp.png",
    fr: "/static/template-imgs/flags/fr.png",
    french: "/static/template-imgs/flags/fr.png",
    "français": "/static/template-imgs/flags/fr.png",
    de: "/static/template-imgs/flags/de.png",
    german: "/static/template-imgs/flags/de.png",
    deutsch: "/static/template-imgs/flags/de.png",
    it: "/static/template-imgs/flags/it.png",
    italian: "/static/template-imgs/flags/it.png",
    italiano: "/static/template-imgs/flags/it.png"
};
const cardLanguageFlagEmojis = {
    es: "🇪🇸",
    spanish: "🇪🇸",
    "español": "🇪🇸",
    ko: "🇰🇷",
    korean: "🇰🇷",
    "한국어": "🇰🇷",
    zh: "🇨🇳",
    chinese: "🇨🇳",
    "中文": "🇨🇳"
};

const feedbackParams = [
    "group_created",
    "group_updated",
    "group_error",
    "group_edit_error",
    "bulk_added",
    "bulk_ignored",
    "bulk_error"
];
const currentUrl = new URL(window.location.href);
if (feedbackParams.some((parameter) => currentUrl.searchParams.has(parameter))) {
    feedbackParams.forEach((parameter) => currentUrl.searchParams.delete(parameter));
    window.history.replaceState(
        {},
        document.title,
        `${currentUrl.pathname}${currentUrl.search}${currentUrl.hash}`
    );
}

if (groupOperationFeedback) {
    window.setTimeout(() => {
        groupOperationFeedback.classList.add("is-fading");
        window.setTimeout(() => groupOperationFeedback.remove(), 350);
    }, 5000);
}

function selectedCards() {
    return cardCheckboxes
        .filter((checkbox) => checkbox.checked)
        .map((checkbox) => checkbox.closest(".card-item"));
}

function selectedCardIds() {
    return cardCheckboxes
        .filter((checkbox) => checkbox.checked)
        .map((checkbox) => checkbox.dataset.id);
}

function isPortugueseCardLanguage(language) {
    const normalized = String(language || "")
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .trim()
        .toLowerCase()
        .replace(/_/g, "-")
        .replace(/\s+/g, " ");
    return new Set([
        "pt",
        "pt-br",
        "portuguese",
        "portugues",
        "portuguese (brazil)",
        "portugues (brasil)",
        "brazilian portuguese"
    ]).has(normalized);
}

function updateSelectionActions() {
    const count = selectedCards().length;
    const allSelected = cardCheckboxes.length > 0 && count === cardCheckboxes.length;
    const selectionAction = allSelected ? "Deselect" : "Select";
    selectedSummary.textContent =
        `${count} card${count === 1 ? "" : "s"} selected`;
    selectAllCardsButton.disabled = cardCheckboxes.length === 0;
    selectAllCardsLabel.textContent = `${selectionAction} All`;
    selectAllCardsButton.title = `${selectionAction} all cards currently shown`;
    selectAllCardsButton.setAttribute(
        "aria-label",
        `${selectionAction} all cards currently shown`
    );
    shareGridButton.disabled = count === 0 || gridDownloadRunning;
    bulkEditCardsButton.hidden = count === 0;
    addSelectedToGroupButton.hidden = count === 0;
    deleteSelectedButton.hidden = count === 0;
    shareGridLabel.textContent = gridDownloadRunning
        ? `Preparing share${".".repeat(gridDownloadDots)}`
        : count
            ? `Share (${count})`
            : "Share";
}

function applyCardTypeFilter() {
    const selectedTypes = new Set(
        cardTypeFilters
            .filter((checkbox) => checkbox.checked)
            .map((checkbox) => checkbox.value)
    );
    const rawPrice = priceFilterValue.value.trim();
    const targetPrice = rawPrice ? Number(rawPrice) : null;
    const operator = priceFilterOperator.value;
    const selectedRegion = pokemonRegionFilter.value;
    const hideZeroQuantity = hideZeroQuantityFilter.checked;
    const nameQuery = cardNameSearch.value.trim().toLocaleLowerCase();
    let visibleCount = 0;
    for (const card of cardGrid.querySelectorAll(".card-item")) {
        const price = Number(card.dataset.cardValue);
        const quantity = Number(
            card.querySelector("[data-card-quantity]")?.textContent
            ?? card.dataset.cardQuantity
        );
        const matchesQuantity = !hideZeroQuantity || quantity > 0;
        const matchesPrice = targetPrice === null
            || (
                Number.isFinite(price)
                && (
                    (operator === "=" && Math.abs(price - targetPrice) < 0.005)
                    || (operator === ">" && price > targetPrice)
                    || (operator === "<" && price < targetPrice)
                )
            );
        const matchesRegion = !selectedRegion
            || (
                card.dataset.cardType === "pokemon"
                && card.dataset.cardRegion === selectedRegion
            );
        const searchableName = [
            card.dataset.cardName,
            card.dataset.cardOriginalName
        ].filter(Boolean).join(" ").toLocaleLowerCase();
        const matchesName = !nameQuery || searchableName.includes(nameQuery);
        const hidden = !selectedTypes.has(card.dataset.cardType)
            || !matchesPrice
            || !matchesRegion
            || !matchesName
            || !matchesQuantity;
        card.hidden = hidden;
        if (hidden) {
            const checkbox = card.querySelector(".select-checkbox");
            if (checkbox) checkbox.checked = false;
        } else {
            visibleCount += 1;
        }
    }

    cardCheckboxes = Array.from(
        cardGrid.querySelectorAll(".select-checkbox")
    ).filter((checkbox) => !checkbox.closest(".card-item")?.hidden);

    const hasCards = cardGrid.querySelector(".card-item") !== null;
    cardsEmptyState.hidden = hasCards || visibleCount > 0;
    if (cardTypeFilterEmpty) {
        cardTypeFilterEmpty.hidden = visibleCount > 0 || !hasCards;
    }
    updateSelectionActions();
}

function attachCardImages(cardElement, imageItems) {
    cardElement.dataset.gridImage = "";
    if (!Array.isArray(imageItems) || !imageItems.length) {
        const placeholder = cardElement.querySelector("[data-card-placeholder]");
        if (placeholder) placeholder.textContent = "No Image";
        return;
    }

    const frontImage = imageItems.find((item) => item?.slot === "front");
    if (frontImage?.src) cardElement.dataset.gridImage = frontImage.src;

    const browser = document.createElement("div");
    browser.className = "card-image-browser card-list-image-browser";
    browser.dataset.cardImageBrowser = "";
    browser.dataset.cardImages = JSON.stringify(imageItems);
    browser.dataset.cardImageAlt = cardElement.dataset.cardName || "Card";
    browser.setAttribute(
        "aria-label",
        `Images for ${cardElement.dataset.cardName || "card"}`
    );

    const image = document.createElement("img");
    image.dataset.cardImage = "";
    image.alt = "";
    image.loading = Number(cardElement.dataset.cardPosition) < 4
        ? "eager"
        : "lazy";
    image.decoding = "async";
    image.fetchPriority = Number(cardElement.dataset.cardPosition) < 4
        ? "high"
        : "low";
    browser.append(image);

    cardElement.querySelector("[data-card-placeholder]")?.replaceWith(browser);
    window.initializeCardImageBrowsers?.(browser);
}

async function loadCardImageBatch(batch, start) {
    try {
        const response = await fetch("/api/cards/images", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                card_ids: batch.map((card) => Number(card.dataset.id))
            })
        });
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.detail || "Could not load card images.");
        }
        for (const card of batch) {
            attachCardImages(card, result.images?.[card.dataset.id] || []);
        }
    } catch (error) {
        batch.forEach((card) => {
            const placeholder = card.querySelector("[data-card-placeholder]");
            if (placeholder) placeholder.textContent = "Image unavailable";
        });
        console.error(
            `Could not load card images ${start}–${start + batch.length - 1}.`,
            error
        );
    }
}

function loadCardImagesInBatches() {
    const cards = Array.from(cardGrid.querySelectorAll(".card-item"));
    if (!cards.length) return;

    const requestedBatches = new Set();
    let observer = null;
    function requestBatchForCard(card) {
        const position = Number(card.dataset.cardPosition);
        const start = Math.floor(position / CARD_IMAGE_BATCH_SIZE)
            * CARD_IMAGE_BATCH_SIZE;
        if (requestedBatches.has(start)) return;
        requestedBatches.add(start);

        const batch = cards.filter((candidate) => {
            const cardPosition = Number(candidate.dataset.cardPosition);
            return cardPosition >= start
                && cardPosition < start + CARD_IMAGE_BATCH_SIZE;
        });
        batch.forEach((candidate) => observer?.unobserve(candidate));
        void loadCardImageBatch(batch, start);
    }

    if (!("IntersectionObserver" in window)) {
        const loadNearCards = () => {
            for (const card of cards) {
                const bounds = card.getBoundingClientRect();
                if (
                    bounds.top <= window.innerHeight + 400
                    && bounds.bottom >= -400
                ) {
                    requestBatchForCard(card);
                }
            }
        }

        window.addEventListener("scroll", loadNearCards, { passive: true });
        window.addEventListener("resize", loadNearCards);
        loadNearCards();
        return;
    }

    observer = new IntersectionObserver((entries) => {
        for (const entry of entries) {
            if (entry.isIntersecting) requestBatchForCard(entry.target);
        }
    }, {
        rootMargin: "400px 0px",
        threshold: 0
    });
    cards.forEach((card) => observer.observe(card));
}

function updateGroupPickerSelection() {
    const option = Array.from(addToGroupOptions.options).find(
        (candidate) => candidate.value === addToGroupName.value
    );
    addToGroupId.value = option ? option.dataset.groupId : "";
    confirmAddToGroupButton.disabled = !addToGroupId.value;
}

async function addSelectedCardsToGroup(event) {
    event.preventDefault();
    const ids = selectedCardIds();
    if (!ids.length || !addToGroupId.value) return;

    addToGroupSelectedIds.value = ids.join(",");
    confirmAddToGroupButton.disabled = true;
    addToGroupError.hidden = true;

    try {
        const response = await fetch(addSelectedToGroupForm.action, {
            method: "POST",
            body: new FormData(addSelectedToGroupForm),
            headers: { Accept: "application/json" }
        });
        let result;
        try {
            result = await response.json();
        } catch {
            throw new Error("The server returned an invalid response.");
        }
        if (!response.ok) {
            throw new Error(result.detail || "Could not add the selected cards to the group.");
        }

        const cardsToUpdate = selectedCards();
        const currentGroupId = cardGrid.dataset.currentGroupId;
        const shouldRemoveCards = cardGrid.dataset.showUngrouped === "true"
            || (currentGroupId && currentGroupId !== String(result.group_id));
        cardsToUpdate.forEach((cardElement) => {
            const checkbox = cardElement.querySelector(".select-checkbox");
            checkbox.checked = false;
            if (shouldRemoveCards) {
                cardElement.remove();
            }
        });
        applyCardTypeFilter();
        setActionStatus("Selected cards added to group.", "success");
        window.bootstrap.Modal.getOrCreateInstance(addSelectedToGroupModal).hide();
    } catch (error) {
        console.error(error);
        addToGroupError.textContent = error.message;
        addToGroupError.hidden = false;
        confirmAddToGroupButton.disabled = !addToGroupId.value;
    }
}

async function bulkEditSelectedCards(event) {
    event.preventDefault();
    const ids = selectedCardIds().map(Number);
    if (!ids.length) return;

    const payload = { card_ids: ids };
    const condition = bulkEditCondition.value.trim();
    const value = bulkEditValue.value.trim();
    const groupId = bulkEditGroup.value;
    if (condition) payload.condition = condition;
    if (value) payload.value = Number(value);
    if (groupId) payload.group_id = Number(groupId);
    if (!condition && !value && !groupId) {
        bulkEditStatus.textContent = "Choose a condition, enter a price, or select a group to update.";
        return;
    }

    bulkEditSubmitButton.disabled = true;
    bulkEditStatus.textContent = "Updating selected cards…";
    bulkEditStatus.classList.remove("text-danger");
    bulkEditStatus.classList.add("text-muted");
    try {
        const response = await fetch("/api/cards/bulk", {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.detail || "Could not update the selected cards.");
        }

        for (const cardId of result.card_ids) {
            const card = findCardItem(cardId);
            if (!card) continue;
            if (result.group_id !== null && result.group_id !== undefined) {
                const currentGroupId = cardGrid.dataset.currentGroupId;
                const shouldRemoveCard = cardGrid.dataset.showUngrouped === "true"
                    || (currentGroupId && String(result.group_id) !== currentGroupId);
                card.dataset.cardGroupId = String(result.group_id);
                const checkbox = card.querySelector(".select-checkbox");
                if (checkbox) checkbox.checked = false;
                if (shouldRemoveCard) card.remove();
            }
            if (result.condition !== null) {
                card.dataset.cardCondition = result.condition;
            }
            if (result.value !== null) {
                card.dataset.cardValue = String(result.value);
                const quantity = Number(
                    card.querySelector("[data-card-quantity]")?.textContent || 0
                );
                window.dispatchEvent(new CustomEvent("card-edit-saved", {
                    detail: {
                        id: String(cardId),
                        quantity,
                        value: result.value
                    }
                }));
            }
        }

        if (result.group_id !== null && result.group_id !== undefined) {
            applyCardTypeFilter();
        }
        setActionStatus(
            `Updated ${result.count} selected card${result.count === 1 ? "" : "s"}.`,
            "success"
        );
        bulkEditCardsForm.reset();
        window.bootstrap.Modal.getOrCreateInstance(bulkEditCardsModal).hide();
    } catch (error) {
        bulkEditStatus.textContent = error.message;
        bulkEditStatus.classList.remove("text-muted");
        bulkEditStatus.classList.add("text-danger");
    } finally {
        bulkEditSubmitButton.disabled = false;
    }
}

function startGridDownloadAnimation(cardCount) {
    const updateProgress = () => {
        const dots = ".".repeat(gridDownloadDots);
        shareGridLabel.textContent = `Preparing share${dots}`;
        setActionStatus(`Preparing a grid of ${cardCount} cards${dots}`, "info");
    };

    gridDownloadDots = 1;
    updateProgress();
    gridDownloadTimer = window.setInterval(() => {
        gridDownloadDots = (gridDownloadDots + 1) % 4;
        updateProgress();
    }, 500);
}

function stopGridDownloadAnimation() {
    if (gridDownloadTimer !== null) {
        window.clearInterval(gridDownloadTimer);
        gridDownloadTimer = null;
    }
    gridDownloadDots = 0;
}

function setActionStatus(message, type) {
    actionStatus.textContent = message;
    actionStatus.className = `alert alert-${type} mt-3`;
}

function loadGridImage(source, existingImage = null) {
    if (!source) return Promise.resolve(null);
    const imagePromise = existingImage
        && existingImage.complete
        && existingImage.naturalWidth > 0
        ? Promise.resolve(existingImage)
        : new Promise((resolve) => {
            const image = new Image();
            image.onload = () => resolve(image);
            image.onerror = () => resolve(null);
            image.src = source;
        });
    return imagePromise.then(async (image) => {
        if (!image) return null;
        if (typeof image.decode === "function") {
            try {
                await image.decode();
            } catch (error) {
                console.warn("Unable to decode a grid image before drawing it.", error);
            }
        }
        if (typeof createImageBitmap !== "function") return image;
        try {
            return await createImageBitmap(image);
        } catch (error) {
            console.warn(
                "Unable to create a bitmap for a grid image; using the loaded image.",
                error
            );
            return image;
        }
    });
}

function releaseGridImage(image) {
    if (image && typeof image.close === "function") image.close();
}

function getGridImageDimensions(image) {
    return {
        width: image.naturalWidth || image.width,
        height: image.naturalHeight || image.height
    };
}

function drawPlaceholder(
    context,
    name,
    x,
    y,
    width,
    height,
    backgroundColor,
    textColor,
    gridLanguage
) {
    context.fillStyle = backgroundColor;
    context.fillRect(x, y, width, height);
    context.fillStyle = textColor;
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.font = "700 16px system-ui, 'Trebuchet MS', sans-serif";
    context.lineJoin = "round";
    context.lineWidth = 2;
    context.strokeStyle = backgroundColor;
    context.strokeText(name, x + width / 2, y + height / 2 - 12, width - 24);
    context.shadowColor = "rgba(35, 48, 69, 0.45)";
    context.shadowBlur = 2;
    context.shadowOffsetY = 2;
    context.fillText(name, x + width / 2, y + height / 2 - 12, width - 24);
    context.shadowColor = "transparent";
    context.shadowBlur = 0;
    context.shadowOffsetY = 0;
    context.font = "14px system-ui, 'Trebuchet MS', sans-serif";
    context.fillText(
        gridLanguage === "en" ? "No image" : "Sem imagem",
        x + width / 2,
        y + height / 2 + 14
    );
}

function wrapCanvasText(context, text, maxWidth) {
    const lines = [];
    let line = "";

    for (const word of String(text).trim().split(/\s+/).filter(Boolean)) {
        if (context.measureText(word).width > maxWidth) {
            if (line) {
                lines.push(line);
                line = "";
            }
            let segment = "";
            for (const character of word) {
                if (segment && context.measureText(segment + character).width > maxWidth) {
                    lines.push(segment);
                    segment = character;
                } else {
                    segment += character;
                }
            }
            line = segment;
            continue;
        }

        const candidate = line ? `${line} ${word}` : word;
        if (line && context.measureText(candidate).width > maxWidth) {
            lines.push(line);
            line = word;
        } else {
            line = candidate;
        }
    }

    if (line) lines.push(line);
    return lines;
}

function drawGlassAvatar(context, image, initials, x, y, size) {
    const centerX = x + size / 2;
    const centerY = y + size / 2;
    const outerRadius = size / 2;
    const innerRadius = outerRadius - 7;

    const frameGradient = context.createLinearGradient(x, y, x + size, y + size);
    frameGradient.addColorStop(0, "#f8fbff");
    frameGradient.addColorStop(0.34, "#b5c5e5");
    frameGradient.addColorStop(0.52, "#ffffff");
    frameGradient.addColorStop(1, "#8da3cf");
    context.beginPath();
    context.arc(centerX, centerY, outerRadius, 0, Math.PI * 2);
    context.fillStyle = frameGradient;
    context.fill();

    context.save();
    context.beginPath();
    context.arc(centerX, centerY, innerRadius, 0, Math.PI * 2);
    context.clip();
    if (image) {
        const { width: imageWidth, height: imageHeight } = getGridImageDimensions(image);
        const diameter = innerRadius * 2;
        const scale = Math.max(
            diameter / imageWidth,
            diameter / imageHeight
        );
        const sourceWidth = diameter / scale;
        const sourceHeight = diameter / scale;
        context.drawImage(
            image,
            (imageWidth - sourceWidth) / 2,
            (imageHeight - sourceHeight) / 2,
            sourceWidth,
            sourceHeight,
            centerX - innerRadius,
            centerY - innerRadius,
            diameter,
            diameter
        );
    } else {
        context.fillStyle = "#e8edff";
        context.fillRect(x, y, size, size);
        context.fillStyle = "#3157d5";
        context.textAlign = "center";
        context.textBaseline = "middle";
        context.font = `700 ${Math.round(size * 0.38)}px system-ui, 'Trebuchet MS', sans-serif`;
        context.fillText(initials || "?", centerX, centerY);
    }

    const glassGradient = context.createLinearGradient(x, y, x + size, y + size);
    glassGradient.addColorStop(0, "rgba(255, 255, 255, 0.52)");
    glassGradient.addColorStop(0.45, "rgba(255, 255, 255, 0.04)");
    glassGradient.addColorStop(1, "rgba(255, 255, 255, 0.16)");
    context.fillStyle = glassGradient;
    context.fillRect(x, y, size, size);

    context.beginPath();
    context.ellipse(
        centerX - size * 0.12,
        centerY - size * 0.24,
        size * 0.31,
        size * 0.12,
        -Math.PI / 10,
        0,
        Math.PI * 2
    );
    context.fillStyle = "rgba(255, 255, 255, 0.55)";
    context.fill();
    context.restore();

    context.beginPath();
    context.arc(centerX, centerY, outerRadius - 0.5, 0, Math.PI * 2);
    context.strokeStyle = "rgba(255, 255, 255, 0.9)";
    context.lineWidth = 1;
    context.stroke();
}

function layoutGridHeader(context, width, header, sideBorderWidth, scale) {
    const padding = sideBorderWidth + Math.round(18 * scale);
    const descriptionFontSize = Math.max(1, Math.round(34 * scale));
    const avatarSize = Math.max(1, Math.round(98 * scale));
    const textX = padding + avatarSize + Math.round(16 * scale);
    const horizontalScale = 1.1;
    const textWidth = Math.max(1, (width - textX - padding) / horizontalScale);
    const descriptionLineHeight = Math.round(descriptionFontSize * 1.25);
    const descriptionLines = [];
    if (header.description) {
        context.font = `700 ${descriptionFontSize}px system-ui, 'Trebuchet MS', sans-serif`;
        descriptionLines.push(...wrapCanvasText(context, header.description, textWidth));
    }

    const details = [];
    const english = header.gridLanguage === "en";
    if (header.storeName) {
        details.push(
            `${english ? "Store" : "Lojinha"}: ${header.storeName}`
        );
    }
    if (header.instagramHandle) details.push(`Instagram: @${header.instagramHandle}`);
    if (header.xHandle) details.push(`X: @${header.xHandle}`);

    const detailFontSize = Math.max(24, Math.round(descriptionFontSize * 0.72));
    const detailLineHeight = Math.round(detailFontSize * 1.3);
    context.font = `${detailFontSize}px system-ui, 'Trebuchet MS', sans-serif`;
    const detailLines = details.flatMap((detail) =>
        wrapCanvasText(context, detail, textWidth)
    );
    const descriptionHeight = descriptionLines.length * descriptionLineHeight;
    const detailSpacing = descriptionLines.length && detailLines.length
        ? Math.round(16 * scale)
        : 0;
    const textHeight = descriptionHeight + detailSpacing + detailLines.length * detailLineHeight;
    const headerHeight = padding + Math.max(avatarSize, textHeight) + padding;

    return {
        padding,
        avatarSize,
        textX,
        horizontalScale,
        descriptionFontSize,
        descriptionLineHeight,
        detailSpacing,
        descriptionLines,
        detailLines,
        headerHeight
    };
}

function drawGridHeader(context, header, layout, avatar) {
    let textY = layout.padding;
    context.fillStyle = header.textColor;
    context.textAlign = "left";
    context.textBaseline = "top";
    context.font = `700 ${layout.descriptionFontSize}px system-ui, 'Trebuchet MS', sans-serif`;
    context.lineJoin = "round";
    context.lineWidth = Math.max(2, Math.round(layout.descriptionFontSize * 0.045));
    context.strokeStyle = "#f4f6fa";
    context.shadowColor = "rgba(35, 48, 69, 0.42)";
    context.shadowBlur = Math.max(2, Math.round(layout.descriptionFontSize * 0.07));
    context.shadowOffsetX = 2;
    context.shadowOffsetY = 3;
    context.save();
    context.translate(layout.textX, 0);
    context.scale(layout.horizontalScale, 1);
    for (const line of layout.descriptionLines) {
        context.strokeText(line, 0, textY);
        context.fillText(line, 0, textY);
        textY += layout.descriptionLineHeight;
    }
    context.shadowColor = "rgba(35, 48, 69, 0.3)";
    context.shadowBlur = 2;
    context.shadowOffsetX = 1;
    context.shadowOffsetY = 2;
    textY += layout.detailSpacing;

    const detailFontSize = Math.max(24, Math.round(layout.descriptionFontSize * 0.72));
    const detailLineHeight = Math.round(detailFontSize * 1.3);
    context.font = `${detailFontSize}px system-ui, 'Trebuchet MS', sans-serif`;
    context.lineWidth = 1;
    for (const line of layout.detailLines) {
        context.strokeText(line, 0, textY);
        context.fillText(line, 0, textY);
        textY += detailLineHeight;
    }
    context.shadowColor = "transparent";
    context.shadowBlur = 0;
    context.shadowOffsetX = 0;
    context.shadowOffsetY = 0;
    context.restore();

    drawGlassAvatar(
        context,
        avatar,
        header.profileName.trim().charAt(0).toUpperCase(),
        layout.padding,
        layout.padding,
        layout.avatarSize
    );
}

function drawGridCard(context, card, index, layout) {
    const x =
        layout.sideBorderWidth + layout.cardGridOffsetX + layout.gap
        + (index % layout.columns) * (layout.cellWidth + layout.gap);
    const y =
        layout.headerHeight + layout.gap
        + Math.floor(index / layout.columns) * (layout.cellHeight + layout.gap);
    const cardImageHeight = layout.cardImageHeight || layout.cellHeight;
    const isZeroQuantity = card.quantity === 0;
    context.save();
    if (isZeroQuantity) context.globalAlpha = 0.3;
    context.fillStyle = layout.groupColor || "#f4f6fb";
    context.shadowColor = "rgba(35, 48, 69, 0.28)";
    context.shadowBlur = Math.max(4, Math.round(12 * (layout.cellWidth / 320)));
    context.shadowOffsetX = 2;
    context.shadowOffsetY = Math.max(3, Math.round(7 * (layout.cellWidth / 320)));
    context.fillRect(x, y, layout.cellWidth, layout.cellHeight);
    context.shadowColor = "transparent";
    context.shadowBlur = 0;
    context.shadowOffsetX = 0;
    context.shadowOffsetY = 0;
    if (card.image) {
        const { width: imageWidth, height: imageHeight } = getGridImageDimensions(card.image);
        const scale = Math.min(
            layout.cellWidth / imageWidth,
            cardImageHeight / imageHeight
        );
        const width = imageWidth * scale;
        const height = imageHeight * scale;
        context.drawImage(
            card.image,
            x + (layout.cellWidth - width) / 2,
            y + (cardImageHeight - height) / 2,
            width,
            height
        );
    } else {
        drawPlaceholder(
            context,
            card.name,
            x,
            y,
            layout.cellWidth,
            cardImageHeight,
            layout.groupColor || "#eef1f7",
            layout.groupTextColor || "#6c7484",
            layout.gridLanguage
        );
    }
    drawCardFrame(
        context,
        x,
        y,
        layout.cellWidth,
        cardImageHeight,
        layout.cardBorderWidth,
        layout.frameStyle,
        index
    );
    if (layout.crackStyle) {
        drawGridStyleCracks(
            context,
            x,
            y,
            layout.cellWidth,
            cardImageHeight,
            layout.cardBorderWidth,
            index + 1,
            layout.crackStyle
        );
    }
    context.restore();
    if (layout.showCardDetails && layout.plaqueStyle.enabled) {
        drawPlaque(
            context,
            x,
            y + cardImageHeight,
            layout.cellWidth,
            layout.cellHeight - cardImageHeight,
            layout.cellWidth / 320,
            layout.plaqueStyle
        );
    }

    if (isZeroQuantity) {
        const zeroQuantityWatermarkSize = cardImageHeight * 0.4;
        context.save();
        context.globalAlpha = 0.5;
        drawGlassAvatar(
            context,
            layout.avatar,
            layout.profileInitial,
            x + (layout.cellWidth - zeroQuantityWatermarkSize) / 2,
            y + (cardImageHeight - zeroQuantityWatermarkSize) / 2,
            zeroQuantityWatermarkSize
        );
        context.restore();
    } else {
        const conditionFontSize = gridConditionFontSize(layout);
        const overlaySize = Math.round(conditionFontSize * 0.9);
        const portraitSize = Math.min(
            overlaySize,
            layout.cellWidth - 2 * layout.cardBorderWidth - 8,
            cardImageHeight - 2 * layout.cardBorderWidth - 8
        );
        const portraitInset = Math.min(
            8,
            Math.floor((layout.cellWidth - 2 * layout.cardBorderWidth - portraitSize) / 2)
        );
        const watermarkX =
            x + layout.cellWidth - layout.cardBorderWidth - portraitSize - portraitInset;
        const watermarkY = y + layout.cardBorderWidth + portraitInset;
        context.save();
        context.globalAlpha = 0.3;
        drawGlassAvatar(
            context,
            layout.avatar,
            layout.profileInitial,
            watermarkX,
            watermarkY,
            portraitSize
        );
        context.restore();

        if (card.quantity > 1) {
            context.save();
            context.font = `bold ${overlaySize}px system-ui, 'Trebuchet MS', sans-serif`;
            context.textAlign = "center";
            context.textBaseline = "top";
            context.lineJoin = "round";
            context.lineWidth = Math.max(2, Math.round(conditionFontSize * 0.1));
            context.strokeStyle = "#ffffff";
            context.shadowColor = "rgba(17, 24, 39, 0.72)";
            context.shadowBlur = Math.max(2, Math.round(conditionFontSize * 0.08));
            context.shadowOffsetY = Math.max(2, Math.round(conditionFontSize * 0.08));
            context.strokeText(
                `x${card.quantity}`,
                watermarkX + portraitSize / 2,
                watermarkY + portraitSize + 2
            );
            context.fillStyle = "#dc2626";
            context.fillText(
                `x${card.quantity}`,
                watermarkX + portraitSize / 2,
                watermarkY + portraitSize + 2
            );
            context.restore();
        }
    }
    drawGridConditionMark(context, card.condition, x, y, layout);
    drawGridCardDetails(context, card, x, y, layout);
    if (
        layout.showCardDetails
        && layout.particleEffects.enabled
        && layout.particleEffects.cardDust.enabled
    ) {
        drawGoldenDust(
            context,
            x,
            y,
            layout.cellWidth,
            layout.cellHeight,
            layout,
            card.dustSeed,
            layout.particleEffects.cardDust
        );
    }
}

function createGridCanvas(
    cardCount,
    header,
    avatar,
    showCardDetails = false,
    sourceCellWidths = [],
    headerDustSeed = 1,
    gridStyleName = "sandy_group"
) {
    const columns = Math.ceil(Math.sqrt(cardCount));
    const rows = Math.ceil(cardCount / columns);
    const renderStyle = resolveCardGridStyle(
        gridStyleName,
        shareGridButton.dataset.gridBackgroundColor,
        shareGridButton.dataset.gridTextColor
    );
    const frameStyle = renderStyle.frame;
    const plaqueStyle = renderStyle.plaque;
    const particleEffects = renderStyle.particles;
    const gap = 24;
    const sideBorderWidth = frameStyle.type === "none"
        ? 0
        : Math.max(1, Math.round(frameStyle.sideBorderRatio * 320));
    const maxDimension = 16_000;
    const maxCanvasPixels = 60_000_000;
    const cardHeightRatio = 1.4;
    const detailsHeightRatio = showCardDetails ? plaqueStyle.heightRatio : 0;
    const cellHeightRatio = cardHeightRatio + detailsHeightRatio;
    const targetCellWidth = Math.min(4096, Math.max(320, ...sourceCellWidths));
    let cellWidth = Math.floor(Math.min(
        targetCellWidth,
        (maxDimension - 2 * sideBorderWidth - gap * (columns + 1)) / columns,
        (maxDimension - gap * (rows + 1)) / rows / cellHeightRatio
    ));
    if (cellWidth < 48) {
        throw new Error("Too many cards for one grid. Select fewer cards and try again.");
    }

    const canvas = document.createElement("canvas");
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Unable to create the grid canvas.");

    const groupColor = renderStyle.cardBackground;
    const groupTextColor = renderStyle.cardTextColor;
    const styledHeader = {
        ...header,
        textColor: renderStyle.headerTextColor || "#1f2937"
    };
    let headerLayout;
    let cellHeight;
    while (true) {
        const cardGridWidth = columns * cellWidth + (columns + 1) * gap;
        canvas.width = cardGridWidth + 2 * sideBorderWidth;
        headerLayout = layoutGridHeader(
            context,
            canvas.width,
            styledHeader,
            sideBorderWidth,
            cellWidth / 320
        );
        const cardImageHeight = Math.round(cellWidth * cardHeightRatio);
        const detailsHeight = Math.round(cellWidth * detailsHeightRatio);
        cellHeight = cardImageHeight + detailsHeight;
        const totalHeight =
            headerLayout.headerHeight + rows * cellHeight + (rows + 1) * gap;
        const totalWidth = cardGridWidth + 2 * sideBorderWidth;
        if (
            totalHeight <= maxDimension
            && totalWidth * totalHeight <= maxCanvasPixels
        ) {
            break;
        }

        const availableCellHeight = Math.floor(
            (maxDimension - headerLayout.headerHeight - (rows + 1) * gap) / rows
        );
        const pixelScale = Math.sqrt(
            maxCanvasPixels / (totalWidth * totalHeight)
        );
        const nextCellWidth = Math.min(
            cellWidth - 1,
            Math.floor(availableCellHeight / cellHeightRatio),
            Math.floor(cellWidth * pixelScale)
        );
        if (nextCellWidth < 48) {
            throw new Error("Too many cards for one grid. Select fewer cards and try again.");
        }
        cellWidth = nextCellWidth;
    }

    const headerHeight = headerLayout.headerHeight;
    const cardGridWidth = columns * cellWidth + (columns + 1) * gap;
    const cardGridOffsetX = Math.floor(
        (canvas.width - 2 * sideBorderWidth - cardGridWidth) / 2
    );
    canvas.height = headerHeight + rows * cellHeight + (rows + 1) * gap;
    context.imageSmoothingEnabled = true;
    context.imageSmoothingQuality = "high";
    const backdrop = context.createLinearGradient(0, 0, 0, canvas.height);
    backdrop.addColorStop(0, renderStyle.pageTop);
    backdrop.addColorStop(1, renderStyle.pageBottom);
    context.fillStyle = backdrop;
    context.fillRect(0, 0, canvas.width, canvas.height);
    if (
        showCardDetails
        && particleEffects.enabled
        && particleEffects.headerFlow.enabled
    ) {
        drawHeaderGoldenFlow(
            context,
            canvas.width,
            headerHeight,
            cellWidth / 320,
            headerDustSeed,
            particleEffects.headerFlow
        );
    }
    drawGridHeader(context, styledHeader, headerLayout, avatar);

    drawGridSideBorders(
        context,
        canvas.width,
        canvas.height,
        sideBorderWidth,
        frameStyle
    );
    if (renderStyle.cracks) {
        drawGridStyleCracks(
            context,
            0,
            0,
            sideBorderWidth,
            canvas.height,
            sideBorderWidth,
            headerDustSeed + 17,
            renderStyle.cracks
        );
        drawGridStyleCracks(
            context,
            canvas.width - sideBorderWidth,
            0,
            sideBorderWidth,
            canvas.height,
            sideBorderWidth,
            headerDustSeed + 29,
            renderStyle.cracks
        );
    }

    const layout = {
        columns,
        cellWidth,
        cellHeight,
        cardImageHeight: Math.round(cellWidth * cardHeightRatio),
        cardBorderWidth: frameStyle.type === "none"
            ? 0
            : Math.max(1, Math.round(frameStyle.widthRatio * cellWidth)),
        showCardDetails,
        frameStyle,
        gridStyle: renderStyle.name,
        crackStyle: renderStyle.cracks,
        plaqueStyle,
        particleEffects,
        gap,
        sideBorderWidth,
        cardGridOffsetX,
        headerHeight,
        groupColor,
        groupTextColor,
        gridLanguage: styledHeader.gridLanguage === "en" ? "en" : "pt-BR",
        avatar,
        profileInitial: styledHeader.profileName.trim().charAt(0).toUpperCase()
    };
    return {
        canvas,
        columns,
        rows,
        drawCard: (card, index) => drawGridCard(context, card, index, layout)
    };
}

function downloadGridBlob(blob, filename = "selected-cards-grid.png", showFallback = false) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    if (showFallback) {
        const fallbackLink = document.createElement("a");
        fallbackLink.href = url;
        fallbackLink.download = filename;
        fallbackLink.className = "alert-link ms-2";
        fallbackLink.textContent = "Download grid";
        fallbackLink.addEventListener(
            "click",
            () => window.setTimeout(() => URL.revokeObjectURL(url), 60_000),
            { once: true }
        );
        actionStatus.append(" ", fallbackLink);
        window.setTimeout(() => URL.revokeObjectURL(url), 5 * 60 * 1000);
    } else {
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
}

function downloadCanvas(canvas) {
    return new Promise((resolve, reject) => {
        canvas.toBlob((blob) => {
            if (!blob) {
                reject(new Error("Unable to create the selected-card grid."));
                return;
            }

            downloadGridBlob(blob);
            resolve();
        }, "image/png");
    });
}

async function downloadServerGrid(selected) {
    const response = await fetch("/api/cards/grid", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            card_ids: selected.map((element) => Number(element.dataset.id)),
            group_id: shareGridButton.dataset.gridGroupId
                ? Number(shareGridButton.dataset.gridGroupId)
                : null,
            description: gridDescriptionInput.value.trim(),
            grid_style: gridStyleSelect.value
        })
    });
    if (!response.ok) {
        let errorMessage = `Backend grid generation failed (${response.status}).`;
        try {
            const errorPayload = await response.json();
            if (typeof errorPayload.detail === "string") {
                errorMessage = errorPayload.detail;
            } else if (Array.isArray(errorPayload.detail)) {
                errorMessage = errorPayload.detail
                    .map((issue) => issue.msg)
                    .filter(Boolean)
                    .join(" ");
            }
        } catch (error) {
            console.warn("Unable to read the backend grid error response.", error);
        }
        throw new Error(errorMessage);
    }

    if (!response.headers.get("content-type")?.startsWith("image/png")) {
        throw new Error("The backend returned an unexpected grid format.");
    }

    const blob = await response.blob();
    if (!blob.size) throw new Error("The backend returned an empty grid image.");
    return {
        blob,
        columns: Number(response.headers.get("X-Grid-Columns")),
        rows: Number(response.headers.get("X-Grid-Rows")),
        failedImageCount: Number(response.headers.get("X-Grid-Failed-Images")) || 0
    };
}

async function downloadSelectedGrid(event) {
    event?.preventDefault();
    const selected = gridCardSelectionOverride
        ? gridCardSelectionOverride.map(findCardItem).filter(Boolean)
        : selectedCards();
    if (!selected.length || gridDownloadRunning) return;

    gridDownloadRunning = true;
    updateSelectionActions();
    startGridDownloadAnimation(selected.length);
    window.bootstrap.Modal.getOrCreateInstance(gridDescriptionModal).hide();

        let avatar = null;
        let cardImages = [];
        let setLogoImages = [];
        try {
        const cards = selected.map((element, index) => ({
            name: isPortugueseCardLanguage(element.dataset.cardLanguage)
                ? ""
                : element.dataset.cardName,
            displayName: element.dataset.cardName,
            number: formatCardSetNumber(
                element.dataset.cardNumber,
                element.dataset.cardSetTotal
            ),
            holoType: element.dataset.cardHoloType || "",
            holoPattern: element.dataset.cardHoloPattern || "",
            price: Number(element.dataset.cardValue),
            quantity: Number(element.dataset.cardQuantity),
            condition: element.dataset.cardCondition,
            dustSeed: Number(element.dataset.id) || index + 1,
            imageSource: element.dataset.gridImage,
            imageElement: (
                !element.querySelector("[data-card-image-browser]")
                || element.querySelector("[data-card-image-browser]")
                    .dataset.cardImageIndex === "0"
            )
                ? element.querySelector("[data-card-image]")
                : null,
            setLogoSource: element.dataset.cardSetLogo || element.dataset.cardSetIcon || "",
            language: element.dataset.cardLanguage || ""
        }));
        if (cards.length > 10_000) {
            throw new Error("Grid generation supports at most 10,000 cards.");
        }
        if (cards.length > 25) {
            const result = await downloadServerGrid(selected);
            setActionStatus(
                `Backend grid ready (${result.rows} x ${result.columns}) for ${cards.length} cards.`
                    + " If download does not start, use the link."
                    + (result.failedImageCount
                        ? ` ${result.failedImageCount} card image${result.failedImageCount === 1 ? "" : "s"} could not be loaded.`
                        : ""),
                result.failedImageCount ? "warning" : "success"
            );
            downloadGridBlob(result.blob, "selected-cards-grid.png", true);
            return;
        }

            const header = {
            description: gridDescriptionInput.value.trim(),
            gridLanguage: shareGridButton.dataset.gridLanguage || "pt-BR",
            storeName: shareGridButton.dataset.gridStoreName || "",
            instagramHandle: shareGridButton.dataset.gridInstagram || "",
            xHandle: shareGridButton.dataset.gridX || "",
            profileName: shareGridButton.dataset.gridProfileName || ""
        };
        const gridEffectsPromise = cards.length <= 25
            ? loadScriptOnce("/static/grid_effects.js?v=6")
            : Promise.resolve();
        avatar = await loadGridImage(shareGridButton.dataset.gridAvatar);
            cardImages = await Promise.all(
                cards.map((card) => loadGridImage(card.imageSource, card.imageElement))
            );
            const setLogoSources = [...new Set(
                cards.map((card) => card.setLogoSource).filter(Boolean)
            )];
            const setLogoEntries = await Promise.all(
                setLogoSources.map(async (source) => [
                    source,
                    await loadGridImage(source)
                ])
            );
            const setLogoBySource = new Map(setLogoEntries);
            setLogoImages = setLogoEntries
                .map(([, image]) => image)
                .filter(Boolean);
            cards.forEach((card) => {
                card.setLogo = setLogoBySource.get(card.setLogoSource) || null;
            });
            await gridEffectsPromise;
        const sourceCellWidths = cardImages
            .filter(Boolean)
            .map((image) => getGridImageDimensions(image).width);
        const headerDustSeed = cards.reduce(
            (seed, card) => (seed + card.dustSeed) >>> 0,
            0
        );
            const { canvas, columns, rows, drawCard } = createGridCanvas(
                cards.length,
                header,
                avatar,
                cards.length <= 25,
                sourceCellWidths,
                headerDustSeed,
                gridStyleSelect.value
            );
        let failedImageCount = cardImages.filter(
            (image, index) => cards[index].imageSource && !image
        ).length;
        const batchSize = 100;
        for (let batchStart = 0; batchStart < cards.length; batchStart += batchSize) {
            const batchEnd = Math.min(batchStart + batchSize, cards.length);
            for (let index = batchStart; index < batchEnd; index += 1) {
                const card = cards[index];
                drawCard(
                    {
                        name: card.name,
                        displayName: card.displayName,
                        number: card.number,
                        holoType: card.holoType,
                        holoPattern: card.holoPattern,
                        price: card.price,
                        image: cardImages[index],
                        quantity: card.quantity,
                        condition: card.condition,
                        setLogo: card.setLogo,
                        dustSeed: card.dustSeed
                    },
                    index
                );
            }

            if (cards.length > 100) {
                setActionStatus(
                    `Adding cards to grid: ${batchEnd} of ${cards.length}...`,
                    "info"
                );
                await new Promise((resolve) => window.setTimeout(resolve, 0));
            }
        }
        releaseGridImage(avatar);
        avatar = null;
        await downloadCanvas(canvas);
        setActionStatus(
            `Downloaded a ${rows} x ${columns} grid of ${cards.length} cards.`
                + (failedImageCount
                    ? ` ${failedImageCount} card image${failedImageCount === 1 ? "" : "s"} could not be loaded.`
                    : ""),
            failedImageCount ? "warning" : "success"
        );
    } catch (error) {
        console.error(error);
        setActionStatus(error.message, "danger");
    } finally {
        releaseGridImage(avatar);
        cardImages.forEach(releaseGridImage);
        setLogoImages.forEach(releaseGridImage);
        stopGridDownloadAnimation();
        gridDownloadRunning = false;
        gridCardSelectionOverride = null;
        updateSelectionActions();
    }
}

async function deleteCardFromList(event) {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.action.includes("/cards/delete/")) {
        return;
    }
    if (event.defaultPrevented) return;

    event.preventDefault();
    const cardElement = form.closest(".card-item");
    const deleteButton = form.querySelector('button[type="submit"]');
    if (!cardElement || !deleteButton) return;

    deleteButton.disabled = true;
    try {
        const response = await fetch(form.action, {
            method: "POST",
            headers: { Accept: "application/json" }
        });
        let result;
        try {
            result = await response.json();
        } catch {
            throw new Error("The server returned an invalid response.");
        }
        if (!response.ok) {
            throw new Error(result.detail || "Could not delete card.");
        }
        if (String(result.deleted_id) !== cardElement.dataset.id) {
            throw new Error("The server returned an invalid response.");
        }

        cardElement.remove();
        applyCardTypeFilter();
        setActionStatus("Card deleted.", "success");
    } catch (error) {
        console.error(error);
        setActionStatus(error.message, "danger");
    } finally {
        if (deleteButton.isConnected) deleteButton.disabled = false;
    }
}

function setCardEditorStatus(message = "", type = "info") {
    cardEditorModalStatus.textContent = message;
    cardEditorModalStatus.className = message
        ? `alert alert-${type}`
        : "alert d-none";
}

function findCardItem(cardId) {
    return Array.from(cardGrid.querySelectorAll(".card-item")).find(
        (card) => card.dataset.id === String(cardId)
    );
}

const KNOWN_ENERGY_TYPES = [
    "Colorless", "Grass", "Fire", "Water", "Lightning",
    "Psychic", "Fighting", "Darkness", "Metal", "Fairy", "Dragon"
];

function renderCardEnergyIcons(container, energyTypes) {
    container.replaceChildren();
    for (const energyType of energyTypes) {
        if (energyType === "Rainbow") {
            for (const iconPath of ["rainbow1.png", "rainbow2.png"]) {
                const image = document.createElement("img");
                image.className = "energy-type-icon energy-type-icon-rainbow";
                image.src = `/static/template-imgs/energy-imgs/20px/${iconPath}`;
                image.alt = "Rainbow Energy";
                image.title = "Rainbow Energy";
                container.append(image);
            }
        } else if (KNOWN_ENERGY_TYPES.includes(energyType)) {
            const image = document.createElement("img");
            image.className = "energy-type-icon";
            image.src = `/static/template-imgs/energy-imgs/25px/${energyType.toLowerCase()}.png`;
            image.alt = `${energyType} Energy`;
            image.title = `${energyType} Energy`;
            container.append(image);
        }
    }
}

function formatCardSetNumber(number, displayTotal) {
    const numberInSet = String(number ?? "").trim();
    if (!numberInSet) return "";
    if (displayTotal === null || displayTotal === undefined || displayTotal === "") {
        return numberInSet;
    }
    return `${numberInSet}/${displayTotal}`;
}

function compareCardText(left, right) {
    const locale = document.documentElement.lang === "pt-BR" ? "pt-BR" : "en";
    return left.localeCompare(right, locale, { sensitivity: "base" });
}

function reorderCardItems() {
    const sortBy = cardGrid.dataset.sortBy;
    if (sortBy === "color") return;
    const descending = cardGrid.dataset.sortOrder === "desc";
    const cards = Array.from(cardGrid.querySelectorAll(".card-item"));
    const compareNullableText = (left, right, direction = 1) => {
        if (!left && !right) return 0;
        if (!left) return 1;
        if (!right) return -1;
        return compareCardText(left, right) * direction;
    };

    cards.sort((left, right) => {
        let comparison = 0;
        if (sortBy === "quantity" || sortBy === "price") {
            const key = sortBy === "price" ? "cardValue" : "cardQuantity";
            comparison = Number(left.dataset[key]) - Number(right.dataset[key]);
        } else if (sortBy === "pokedex") {
            const leftPokedexId = left.dataset.cardPokedexId
                ? Number(left.dataset.cardPokedexId)
                : null;
            const rightPokedexId = right.dataset.cardPokedexId
                ? Number(right.dataset.cardPokedexId)
                : null;
            if (leftPokedexId === null && rightPokedexId !== null) return 1;
            if (leftPokedexId !== null && rightPokedexId === null) return -1;
            comparison = (leftPokedexId ?? 0) - (rightPokedexId ?? 0);
        } else if (sortBy === "collection") {
            comparison = compareNullableText(
                left.dataset.cardCollection,
                right.dataset.cardCollection,
                descending ? -1 : 1,
            );
            if (comparison) return comparison;
            comparison = compareNullableText(
                left.dataset.cardCollectionNumber,
                right.dataset.cardCollectionNumber,
                descending ? -1 : 1,
            );
            if (comparison) return comparison;
        } else {
            comparison = compareCardText(left.dataset.cardName, right.dataset.cardName);
        }

        if (comparison && descending && sortBy !== "collection") {
            comparison *= -1;
        }
        return comparison || compareCardText(
            left.dataset.cardOriginalName,
            right.dataset.cardOriginalName,
        );
    });
    cards.forEach((card) => cardGrid.appendChild(card));
}

function updateCardListItem(cardElement, updatedCard) {
    const displayName = updatedCard.display_name || updatedCard.name;
    const updatedId = String(updatedCard.id);
    cardElement.dataset.id = updatedId;
    cardElement.dataset.cardName = displayName;
    cardElement.dataset.cardOriginalName = updatedCard.name;
    cardElement.dataset.cardLanguage = updatedCard.language || "";
    cardElement.dataset.cardHoloType = updatedCard.holo_type || "";
    cardElement.dataset.cardHoloPattern = updatedCard.holo_pattern || "";
    const updatedEnergyTypes = (updatedCard.energy_types || [])
        .filter((energyType) => typeof energyType === "string");
    cardElement.dataset.cardEnergyTypes = updatedEnergyTypes.join(",");
    const energyIcons = cardElement.querySelector("[data-card-energy-types]");
    if (energyIcons) renderCardEnergyIcons(energyIcons, updatedEnergyTypes);
    cardElement.dataset.cardCollection = updatedCard.collection_name || "";
    const setArtwork = updatedCard.set_image_urls || {};
    cardElement.dataset.cardSetLogo = setArtwork.logo || "";
    cardElement.dataset.cardSetIcon = setArtwork.icon || "";
    const setArtworkWrapper = cardElement.querySelector(
        "[data-card-set-artwork-inline]"
    );
    if (setArtworkWrapper) {
        const logoImage = setArtworkWrapper.querySelector("[data-card-set-logo]");
        const iconImage = setArtworkWrapper.querySelector("[data-card-set-icon]");
        if (logoImage) {
            logoImage.hidden = !setArtwork.logo;
            if (setArtwork.logo) logoImage.src = setArtwork.logo;
            else logoImage.removeAttribute("src");
        }
        if (iconImage) {
            iconImage.hidden = !setArtwork.icon;
            if (setArtwork.icon) iconImage.src = setArtwork.icon;
            else iconImage.removeAttribute("src");
        }
        setArtworkWrapper.hidden = !setArtwork.logo && !setArtwork.icon;
    }
    cardElement.dataset.cardNumber = updatedCard.number || "";
    cardElement.dataset.cardSetTotal = updatedCard.set_display_total ?? "";
    cardElement.dataset.cardCollectionNumber = updatedCard.collection_number || "";
    cardElement.dataset.cardQuantity = String(updatedCard.quantity);
    cardElement.dataset.cardValue = String(updatedCard.value);
    cardElement.dataset.cardCondition = updatedCard.condition || "";
    cardElement.dataset.cardRegion = updatedCard.origin_region_name || "";
    cardElement.dataset.cardPokedexId = updatedCard.pokedex_id ?? "";
    cardElement.dataset.cardGroupId = updatedCard.group ? String(updatedCard.group.id) : "";
    cardElement.dataset.cardType = updatedCard.card_type;
    const typeBadge = cardElement.querySelector("[data-card-type-badge]");
    if (typeBadge) {
        typeBadge.textContent = updatedCard.card_type === "pokemon"
            ? "Pokémon"
            : updatedCard.card_type.charAt(0).toUpperCase()
                + updatedCard.card_type.slice(1);
    }

    const nameInput = cardElement.querySelector("[data-card-name-edit]");
    if (nameInput) nameInput.value = displayName;
    const checkbox = cardElement.querySelector(".select-checkbox");
    checkbox.dataset.id = updatedId;
    checkbox.setAttribute("aria-label", `Select ${displayName}`);
    const editLink = cardElement.querySelector(".card-icon-action[href*='/cards/edit/']");
    if (editLink) {
        editLink.href = `/cards/edit/${updatedId}`;
        editLink.title = `Edit ${displayName}`;
        editLink.setAttribute("aria-label", `Edit ${displayName}`);
    }
    const deleteForm = cardElement.querySelector('form[action*="/cards/delete/"]');
    if (deleteForm) deleteForm.action = `/cards/delete/${updatedId}`;
    const deleteButton = cardElement.querySelector('form button[type="submit"]');
    if (deleteButton) {
        deleteButton.title = `Delete ${displayName}`;
        deleteButton.setAttribute("aria-label", `Delete ${displayName}`);
    }

    const collectionField = cardElement.querySelector(
        '[data-card-field="collection"]'
    );
    if (collectionField) {
        collectionField.textContent = updatedCard.collection_name || "N/A";
    }
    const displayNumber = cardElement.querySelector("[data-card-display-number]");
    if (displayNumber) {
        displayNumber.textContent = formatCardSetNumber(
            updatedCard.number,
            updatedCard.set_display_total
        );
        displayNumber.hidden = !updatedCard.number;
    }

    const languageTag = cardElement.querySelector("[data-card-language-tag]");
    if (languageTag) {
        const language = updatedCard.language || "";
        const flag = cardLanguageFlagPaths[language.trim().toLowerCase()];
        const emoji = cardLanguageFlagEmojis[language.trim().toLowerCase()];
        languageTag.hidden = !flag && !emoji;
        if (flag || emoji) {
            languageTag.setAttribute("role", "img");
            languageTag.setAttribute("aria-label", `Card language: ${language}`);
        } else {
            languageTag.removeAttribute("role");
            languageTag.removeAttribute("aria-label");
        }
        const image = languageTag.querySelector("[data-language-flag]");
        const emojiElement = languageTag.querySelector("[data-language-emoji]");
        if (flag && image) {
            image.src = flag;
            image.hidden = false;
        } else if (image) {
            image.removeAttribute("src");
            image.hidden = true;
        }
        if (emojiElement) {
            emojiElement.textContent = emoji || "";
            emojiElement.hidden = Boolean(flag) || !emoji;
        }
    }

    cardElement.querySelector("[data-card-quantity]").textContent =
        String(updatedCard.quantity);

    const updatedImageItems = Array.isArray(updatedCard.image_items)
        ? updatedCard.image_items
        : [];
    let imageBrowser = cardElement.querySelector("[data-card-image-browser]");
    if (updatedImageItems.length) {
        if (!imageBrowser) {
            imageBrowser = document.createElement("div");
            imageBrowser.className = "card-image-browser card-list-image-browser";
            imageBrowser.dataset.cardImageBrowser = "";
            imageBrowser.dataset.cardImageAlt = displayName;
            const image = document.createElement("img");
            image.className = "card-image-browser-main";
            image.dataset.cardImage = "";
            image.loading = "lazy";
            image.decoding = "async";
            imageBrowser.append(image);
            cardElement.querySelector("[data-card-placeholder]")?.remove();
            cardElement.querySelector(".card-heading-row")?.before(imageBrowser);
        }
        imageBrowser.dataset.cardImageAlt = displayName;
        window.updateCardImageBrowser?.(imageBrowser, updatedImageItems);
    } else if (updatedCard.has_image && updatedCard.picture_path) {
        const image = cardElement.querySelector("[data-card-image]");
        if (image) {
            image.src = `/static/${updatedCard.picture_path}?v=${Date.now()}`;
            image.alt = displayName;
        }
    }
    if (updatedCard.has_image && updatedCard.picture_path) {
        cardElement.dataset.gridImage = `/static/${updatedCard.picture_path}`;
    } else {
        cardElement.dataset.gridImage = "";
    }
    const valueInput = cardElement.querySelector("[data-card-value]");
    if (valueInput) {
        const oldValueId = valueInput.id;
        const newValueId = `card-value-${updatedId}`;
        valueInput.id = newValueId;
        const valueLabel = cardElement.querySelector(`label[for="${oldValueId}"]`);
        if (valueLabel) valueLabel.htmlFor = newValueId;
    }

    const currentGroupId = cardGrid.dataset.currentGroupId;
    const hasLeftFilter = cardGrid.dataset.showUngrouped === "true"
        ? Boolean(updatedCard.group)
        : Boolean(currentGroupId && String(updatedCard.group?.id) !== currentGroupId);
    if (hasLeftFilter) {
        cardElement.remove();
    } else {
        reorderCardItems();
    }
    applyCardTypeFilter();
    window.dispatchEvent(new CustomEvent("card-edit-saved", { detail: updatedCard }));
}

function removeDetectCardControlsFromModalHeader() {
    cardEditorModal.querySelector("[data-detect-card-header]")?.remove();
}

function moveDetectCardControlsToModalHeader(form) {
    removeDetectCardControlsFromModalHeader();
    const controls = form.querySelector("#detectCardButton")?.parentElement;
    if (!controls) return;
    controls.dataset.detectCardHeader = "true";
    controls.classList.remove("mb-3");
    controls.classList.add("ms-2");
    cardEditorModalTitle.after(controls);
}

async function loadCardEditor(cardId) {
    const requestId = ++cardEditorRequestId;
    removeDetectCardControlsFromModalHeader();
    cardViewShareButton.hidden = true;
    delete cardViewShareButton.dataset.cardId;
    cardEditorModalTitle.textContent = "Edit card";
    cardEditorModalContent.replaceChildren();
    setCardEditorStatus("Loading card editor...", "info");
    window.bootstrap.Modal.getOrCreateInstance(cardEditorModal).show();

    try {
        const editorScriptPromise = loadScriptOnce("/static/card_editor.js?v=7");
        const response = await fetch(`/cards/edit/${encodeURIComponent(cardId)}`, {
            headers: { Accept: "text/html" }
        });
        if (
            !response.ok ||
            new URL(response.url).pathname !== `/cards/edit/${cardId}`
        ) {
            throw new Error("Could not load the card editor.");
        }
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        const sourceForm = page.querySelector("form");
        if (!sourceForm) throw new Error("Could not load the card editor.");
        if (requestId !== cardEditorRequestId) return;

        await editorScriptPromise;
        if (requestId !== cardEditorRequestId) return;
        const form = document.importNode(sourceForm, true);
        form.action = `/cards/edit/${encodeURIComponent(cardId)}`;
        window.initializeCardImageBrowsers?.(form);
        window.initializeCardEditor?.(form);
        form.addEventListener("submit", (event) => saveCardFromEditor(event, cardId, form));
        form.querySelector('a[href="/cards"]')?.addEventListener("click", (event) => {
            event.preventDefault();
            window.bootstrap.Modal.getOrCreateInstance(cardEditorModal).hide();
        });
        cardEditorModalContent.replaceChildren(form);
        moveDetectCardControlsToModalHeader(form);
        setCardEditorStatus();
    } catch (error) {
        if (requestId === cardEditorRequestId) {
            setCardEditorStatus(error.message, "danger");
        }
    }
}

async function showUpdatedCardDetails(cardId, updatedCard) {
    removeDetectCardControlsFromModalHeader();
    const response = await fetch(`/cards/${encodeURIComponent(cardId)}`, {
        headers: { Accept: "text/html" }
    });
    if (!response.ok) throw new Error("Saved changes, but could not load card details.");
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    const details = page.querySelector("section.surface");
    if (!details) throw new Error("Saved changes, but could not load card details.");

    cardEditorModalTitle.textContent = updatedCard.display_name || updatedCard.name;
    cardEditorModalContent.replaceChildren(document.importNode(details, true));
    window.initializeCardImageBrowsers?.(cardEditorModalContent);
    cardViewShareButton.dataset.cardId = String(cardId);
    cardViewShareButton.hidden = false;
    setCardEditorStatus();
}

async function showCardDetails(cardId, cardName) {
    const requestId = ++cardEditorRequestId;
    removeDetectCardControlsFromModalHeader();
    cardViewShareButton.hidden = true;
    delete cardViewShareButton.dataset.cardId;
    cardEditorModalTitle.textContent = cardName || "Card details";
    cardEditorModalContent.replaceChildren();
    setCardEditorStatus("Loading card details...", "info");
    window.bootstrap.Modal.getOrCreateInstance(cardEditorModal).show();

    try {
        const response = await fetch(`/cards/${encodeURIComponent(cardId)}`, {
            headers: { Accept: "text/html" }
        });
        if (
            !response.ok ||
            new URL(response.url).pathname !== `/cards/${cardId}`
        ) {
            throw new Error("Could not load card details.");
        }
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        const details = page.querySelector("section.surface");
        if (!details) throw new Error("Could not load card details.");
        if (requestId !== cardEditorRequestId) return;

        cardEditorModalTitle.textContent =
            page.querySelector("h1")?.textContent.trim() || cardName || "Card details";
        cardEditorModalContent.replaceChildren(document.importNode(details, true));
        window.initializeCardImageBrowsers?.(cardEditorModalContent);
        cardViewShareButton.dataset.cardId = String(cardId);
        cardViewShareButton.hidden = false;
        setCardEditorStatus();
    } catch (error) {
        if (requestId === cardEditorRequestId) {
            setCardEditorStatus(error.message, "danger");
        }
    }
}

async function saveCardFromEditor(event, cardId, form) {
    event.preventDefault();
    const submitButton = form.querySelector('[type="submit"]');
    if (submitButton) submitButton.disabled = true;
    setCardEditorStatus("Saving card...", "info");

    try {
        const response = await fetch(form.action, {
            method: "POST",
            body: new FormData(form),
            headers: { Accept: "application/json" }
        });
        let updatedCard;
        try {
            updatedCard = await response.json();
        } catch {
            throw new Error("The server returned an invalid response.");
        }
        if (!response.ok) {
            const detail = Array.isArray(updatedCard.detail)
                ? updatedCard.detail[0]?.msg
                : updatedCard.detail;
            throw new Error(detail || "Could not save this card.");
        }
        const updatedId = String(updatedCard.id || "");
        if (!/^\d+$/.test(updatedId)) {
            throw new Error("The server returned an invalid card ID.");
        }

        const cardElement = findCardItem(cardId);
        updatedCard.previous_id = String(cardId);
        if (cardElement) updateCardListItem(cardElement, updatedCard);
        await showUpdatedCardDetails(updatedId, updatedCard);
    } catch (error) {
        setCardEditorStatus(error.message, "danger");
    } finally {
        if (submitButton?.isConnected) submitButton.disabled = false;
    }
}

cardGrid.addEventListener("click", (event) => {
    const cardElement = event.target.closest(".card-item");
    if (!cardElement || !cardGrid.contains(cardElement)) return;
    const viewLink = event.target.closest("[data-card-view]");
    if (viewLink) {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        event.stopPropagation();
        showCardDetails(cardElement.dataset.id, cardElement.dataset.cardName);
        return;
    }
    if (event.target.closest("button, input, select, textarea, form, label")) return;
    const clickedLink = event.target.closest("a");
    if (clickedLink && (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)) {
        return;
    }

    event.preventDefault();
    loadCardEditor(cardElement.dataset.id);
});

cardEditorModalContent.addEventListener("click", (event) => {
    const editLink = event.target.closest('a[href^="/cards/edit/"]');
    if (!editLink) return;
    event.preventDefault();
    loadCardEditor(editLink.href.split("/").pop());
});

cardCheckboxes.forEach((checkbox) => {
    checkbox.addEventListener("change", updateSelectionActions);
});

cardTypeFilters.forEach((checkbox) => {
    checkbox.addEventListener("change", applyCardTypeFilter);
});
priceFilterOperator.addEventListener("change", applyCardTypeFilter);
priceFilterValue.addEventListener("input", applyCardTypeFilter);
cardNameSearch.addEventListener("input", applyCardTypeFilter);
pokemonRegionFilter.addEventListener("change", applyCardTypeFilter);
hideZeroQuantityFilter.addEventListener("change", applyCardTypeFilter);
document.getElementById("cardSortBy")?.form?.addEventListener(
    "submit",
    saveCardListFilters
);

cardGrid.addEventListener("submit", deleteCardFromList);

selectAllCardsButton.addEventListener("click", () => {
    const allSelected = cardCheckboxes.length > 0
        && cardCheckboxes.every((checkbox) => checkbox.checked);
    cardCheckboxes.forEach((checkbox) => {
        checkbox.checked = !allSelected;
    });
    updateSelectionActions();
});

shareGridButton.addEventListener("click", () => {
    gridCardSelectionOverride = null;
});
cardViewShareButton.addEventListener("click", () => {
    const cardId = cardViewShareButton.dataset.cardId;
    if (!cardId) return;
    gridCardSelectionOverride = [cardId];
    showGridModalAfterViewClose = true;
    window.bootstrap.Modal.getOrCreateInstance(cardEditorModal).hide();
});
gridDescriptionForm.addEventListener("submit", downloadSelectedGrid);
cardEditorModal.addEventListener("hidden.bs.modal", () => {
    if (!showGridModalAfterViewClose) return;
    showGridModalAfterViewClose = false;
    window.bootstrap.Modal.getOrCreateInstance(gridDescriptionModal).show();
});

deleteSelectedButton.addEventListener("click", () => {
    const ids = selectedCardIds();
    if (!ids.length) return;

    const cardLabel = ids.length === 1 ? "card" : "cards";
    if (!window.confirm(`Delete ${ids.length} selected ${cardLabel}? This cannot be undone.`)) {
        return;
    }

    deleteSelectedIdsInput.value = ids.join(",");
    deleteSelectedForm.submit();
});

addSelectedToGroupModal.addEventListener("show.bs.modal", () => {
    addToGroupSelectedIds.value = selectedCardIds().join(",");
    addToGroupName.value = "";
    addToGroupId.value = "";
    confirmAddToGroupButton.disabled = true;
    addToGroupError.hidden = true;
});
addToGroupName.addEventListener("input", () => {
    updateGroupPickerSelection();
    addToGroupError.hidden = true;
});
addSelectedToGroupForm.addEventListener("submit", addSelectedCardsToGroup);
gridDescriptionModal.addEventListener("show.bs.modal", () => {
    gridDescriptionInput.value = "";
    gridStyleSelect.value = "sandy_group";
    window.setTimeout(() => gridDescriptionInput.focus(), 0);
});
bulkEditCardsModal.addEventListener("show.bs.modal", () => {
    bulkEditCardsForm.reset();
    bulkEditCardsCount.textContent =
        `${selectedCardIds().length} selected card${selectedCardIds().length === 1 ? "" : "s"}`;
    bulkEditStatus.textContent = "";
    bulkEditStatus.classList.remove("text-danger");
    bulkEditStatus.classList.add("text-muted");
});
bulkEditCardsForm.addEventListener("submit", bulkEditSelectedCards);

applyCardTypeFilter();
void loadCardImagesInBatches();
