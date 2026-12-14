let cardCheckboxes = Array.from(document.querySelectorAll(".select-checkbox"));
const downloadGridButton = document.getElementById("downloadGridButton");
const downloadGridLabel = document.getElementById("downloadGridLabel");
const shareButton = document.getElementById("shareBtn");
const shareForm = document.getElementById("shareForm");
const selectedIdsInput = document.getElementById("selectedIds");
const deleteSelectedButton = document.getElementById("deleteSelectedButton");
const deleteSelectedForm = document.getElementById("deleteSelectedForm");
const deleteSelectedIdsInput = document.getElementById("deleteSelectedIds");
const selectedSummary = document.getElementById("selectedSummary");
const actionStatus = document.getElementById("cardActionStatus");
const selectAllCardsButton = document.getElementById("selectAllCardsButton");
const selectAllCardsLabel = document.getElementById("selectAllCardsLabel");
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
const cardEditorModal = document.getElementById("cardEditorModal");
const cardEditorModalTitle = document.getElementById("cardEditorModalTitle");
const cardEditorModalStatus = document.getElementById("cardEditorModalStatus");
const cardEditorModalContent = document.getElementById("cardEditorModalContent");
let gridDownloadRunning = false;
let gridDownloadDots = 0;
let gridDownloadTimer = null;
let cardEditorRequestId = 0;
const cardLanguageFlagPaths = {
    "pt-br": "/static/flags/pt-br.png",
    portuguese: "/static/flags/pt-br.png",
    "português (brasil)": "/static/flags/pt-br.png",
    en: "/static/flags/en-us.png",
    "en-us": "/static/flags/en-us.png",
    english: "/static/flags/en-us.png",
    ja: "/static/flags/jp.png",
    jp: "/static/flags/jp.png",
    japanese: "/static/flags/jp.png",
    "日本語": "/static/flags/jp.png",
    fr: "/static/flags/fr.png",
    french: "/static/flags/fr.png",
    "français": "/static/flags/fr.png",
    de: "/static/flags/de.png",
    german: "/static/flags/de.png",
    deutsch: "/static/flags/de.png",
    it: "/static/flags/it.png",
    italian: "/static/flags/it.png",
    italiano: "/static/flags/it.png"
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
    downloadGridButton.disabled = count === 0 || gridDownloadRunning;
    shareButton.disabled = count === 0;
    addSelectedToGroupButton.hidden = count === 0;
    deleteSelectedButton.hidden = count === 0;
    downloadGridLabel.textContent = gridDownloadRunning
        ? `Preparing grid${".".repeat(gridDownloadDots)}`
        : count
            ? `Download grid (${count})`
            : "Download grid";
}

function applyCardTypeFilter() {
    const selectedTypes = new Set(
        cardTypeFilters
            .filter((checkbox) => checkbox.checked)
            .map((checkbox) => checkbox.value)
    );
    let visibleCount = 0;
    for (const card of cardGrid.querySelectorAll(".card-item")) {
        const hidden = !selectedTypes.has(card.dataset.cardType);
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

function updateGroupPickerSelection() {
    const option = Array.from(addToGroupOptions.options).find(
        (candidate) => candidate.value === addToGroupName.value
    );
    addToGroupId.value = option ? option.dataset.groupId : "";
    confirmAddToGroupButton.disabled = !addToGroupId.value;
}

function updateCardGroupBadge(cardElement, group) {
    let badge = cardElement.querySelector(".card-group-badge");
    if (!badge) {
        badge = document.createElement("span");
        badge.className = "badge rounded-pill card-group-badge";
        const checkbox = cardElement.querySelector(".select-checkbox");
        checkbox.insertAdjacentElement("afterend", badge);
    }

    badge.textContent = group.group_name;
    badge.title = group.group_name;
    badge.setAttribute("aria-label", `Group: ${group.group_name}`);
    badge.style.backgroundColor = group.group_color;
    badge.style.color = group.group_text_color;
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
            } else {
                updateCardGroupBadge(cardElement, result);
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

function startGridDownloadAnimation(cardCount) {
    const updateProgress = () => {
        const dots = ".".repeat(gridDownloadDots);
        downloadGridLabel.textContent = `Preparing grid${dots}`;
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

function createWoodGradient(context, x, width, reverse = false) {
    const gradient = context.createLinearGradient(x, 0, x + width, 0);
    const colors = reverse
        ? ["#4c2c19", "#75482b", "#a87343", "#694022", "#b78352", "#58341d", "#402516"]
        : ["#402516", "#58341d", "#b78352", "#694022", "#a87343", "#75482b", "#4c2c19"];
    colors.forEach((color, index) => {
        gradient.addColorStop(index / (colors.length - 1), color);
    });
    return gradient;
}

function drawWoodGrain(context, x, y, width, height, horizontal, seed = 0) {
    const grainLength = horizontal ? width : height;
    const thickness = horizontal ? height : width;
    const lineCount = Math.max(4, Math.min(14, Math.round(thickness / 1.8)));
    const lineWidth = Math.max(0.5, thickness * 0.018);

    context.save();
    context.beginPath();
    context.rect(x, y, width, height);
    context.clip();
    context.lineCap = "round";
    for (let index = 0; index < lineCount; index += 1) {
        const position = thickness * (index + 1) / (lineCount + 1);
        const phase = (seed + index * 1.37) * 0.83;
        const amplitude = Math.max(0.55, thickness * (0.055 + (index % 3) * 0.025));
        const segments = 4;
        context.beginPath();
        if (horizontal) context.moveTo(x, y + position);
        else context.moveTo(x + position, y);
        for (let segment = 0; segment < segments; segment += 1) {
            const start = grainLength * segment / segments;
            const end = grainLength * (segment + 1) / segments;
            const bend1 = Math.sin(phase + segment * 1.6) * amplitude;
            const bend2 = Math.cos(phase + segment * 1.9) * amplitude * 0.72;
            const bend3 = Math.sin(phase + (segment + 1) * 1.35) * amplitude * 0.36;
            if (horizontal) {
                context.bezierCurveTo(
                    x + start + grainLength * 0.035,
                    y + position + bend1,
                    x + start + grainLength * 0.19,
                    y + position + bend2,
                    x + end,
                    y + position + bend3
                );
            } else {
                context.bezierCurveTo(
                    x + position + bend1,
                    y + start + grainLength * 0.035,
                    x + position + bend2,
                    y + start + grainLength * 0.19,
                    x + position + bend3,
                    y + end
                );
            }
        }
        context.lineWidth = lineWidth;
        context.strokeStyle = index % 4 === 0
            ? "rgba(43, 23, 12, 0.38)"
            : index % 2 === 0
                ? "rgba(77, 42, 21, 0.24)"
                : "rgba(255, 218, 172, 0.28)";
        context.stroke();
    }

    if (thickness >= 8 && grainLength >= 36) {
        const along = grainLength * (seed % 2 === 0 ? 0.31 : 0.68);
        const centerX = horizontal ? x + along : x + thickness / 2;
        const centerY = horizontal ? y + thickness / 2 : y + along;
        const radiusX = horizontal ? Math.max(4, thickness * 0.72) : Math.max(1.2, thickness * 0.17);
        const radiusY = horizontal ? Math.max(1.2, thickness * 0.17) : Math.max(4, thickness * 0.72);
        for (let ring = 0; ring < 5; ring += 1) {
            context.beginPath();
            context.ellipse(
                centerX,
                centerY,
                radiusX * (1 - ring * 0.17),
                radiusY * (1 - ring * 0.12),
                Math.sin(seed + ring) * 0.12,
                0,
                Math.PI * 2
            );
            context.lineWidth = lineWidth;
            context.strokeStyle = ring % 2 === 0
                ? "rgba(50, 27, 14, 0.34)"
                : "rgba(255, 220, 170, 0.3)";
            context.stroke();
        }
        context.beginPath();
        context.ellipse(
            centerX,
            centerY,
            Math.max(0.7, radiusX * 0.12),
            Math.max(0.7, radiusY * 0.28),
            Math.sin(seed) * 0.12,
            0,
            Math.PI * 2
        );
        context.fillStyle = "rgba(49, 26, 13, 0.34)";
        context.fill();
    }
    context.restore();
}

function drawWoodSideBorders(context, width, height, borderWidth) {
    context.fillStyle = createWoodGradient(context, 0, borderWidth);
    context.fillRect(0, 0, borderWidth, height);
    context.fillStyle = createWoodGradient(
        context,
        width - borderWidth,
        borderWidth,
        true
    );
    context.fillRect(width - borderWidth, 0, borderWidth, height);
    drawWoodGrain(context, 0, 0, borderWidth, height, false, 0);
    drawWoodGrain(
        context,
        width - borderWidth,
        0,
        borderWidth,
        height,
        false,
        1
    );

    context.fillStyle = "rgba(255, 225, 180, 0.3)";
    context.fillRect(3, 0, 1, height);
    context.fillRect(width - 4, 0, 1, height);
    context.fillStyle = "rgba(45, 25, 12, 0.22)";
    context.fillRect(borderWidth - 1, 0, 1, height);
    context.fillRect(width - borderWidth, 0, 1, height);
}

function drawWoodFrameJoints(context, x, y, width, height, borderWidth, scale) {
    const joints = [
        [x, y + borderWidth, x + borderWidth, y],
        [x + width - borderWidth, y, x + width, y + borderWidth],
        [x + width, y + height - borderWidth, x + width - borderWidth, y + height],
        [x + borderWidth, y + height, x, y + height - borderWidth]
    ];
    context.save();
    context.lineCap = "round";
    for (const [x1, y1, x2, y2] of joints) {
        const dx = x2 - x1;
        const dy = y2 - y1;
        const length = Math.hypot(dx, dy) || 1;
        const normalX = -dy / length;
        const normalY = dx / length;

        context.beginPath();
        context.moveTo(x1, y1);
        context.lineTo(x2, y2);
        context.lineWidth = Math.max(1, scale * 0.9);
        context.strokeStyle = "rgba(42, 22, 12, 0.64)";
        context.stroke();

        context.beginPath();
        context.moveTo(x1 + normalX * scale * 1.7, y1 + normalY * scale * 1.7);
        context.lineTo(x2 + normalX * scale * 1.7, y2 + normalY * scale * 1.7);
        context.lineWidth = Math.max(0.6, scale * 0.45);
        context.strokeStyle = "rgba(255, 220, 174, 0.42)";
        context.stroke();
    }
    context.restore();
}

function drawWoodFrame(context, x, y, width, height, borderWidth, seed = 0) {
    context.fillStyle = createWoodGradient(context, x, width);
    context.fillRect(x, y, width, borderWidth);
    context.fillRect(x, y + height - borderWidth, width, borderWidth);
    drawWoodGrain(context, x, y, width, borderWidth, true, seed);
    drawWoodGrain(
        context,
        x,
        y + height - borderWidth,
        width,
        borderWidth,
        true,
        seed + 1
    );
    context.fillStyle = createWoodGradient(context, x, borderWidth);
    context.fillRect(x, y, borderWidth, height);
    drawWoodGrain(context, x, y, borderWidth, height, false, seed + 2);
    context.fillStyle = createWoodGradient(
        context,
        x + width - borderWidth,
        borderWidth,
        true
    );
    context.fillRect(x + width - borderWidth, y, borderWidth, height);
    drawWoodGrain(
        context,
        x + width - borderWidth,
        y,
        borderWidth,
        height,
        false,
        seed + 3
    );
    drawWoodFrameJoints(
        context,
        x,
        y,
        width,
        height,
        borderWidth,
        width / 320
    );
}

const gridConditionMarks = {
    "Very Damaged, DD": { text: "DD", fill: "#8B0000", border: "#000000" },
    "Damaged, D": { text: "D", fill: "#FF0000", border: "#000000" },
    "Highly Played, HP": { text: "HP", fill: "#FFA500", border: "#000000" },
    "Mildly Played, MP": { text: "MP", fill: "#FFFF00", border: "#404040" },
    "Softly Played, SP": { text: "SP", fill: "#006400", border: "#FFFFFF" },
    "Near Mint, NM": { text: "NM", fill: "#90EE90", border: "#FFFFFF" },
    "Mint, M": { text: "M", fill: "#0000FF", border: "#FFD700" }
};

function drawGridConditionMark(context, condition, x, y, layout) {
    const mark = gridConditionMarks[condition];
    if (!mark) return;

    const scale = layout.cellWidth / 320;
    const conditionFontSize = gridConditionFontSize(layout);
    const centerX = x + layout.cellWidth / 2;
    const centerY = y + (layout.cardImageHeight || layout.cellHeight) * 0.8;
    context.save();
    context.font = `bold ${conditionFontSize}px Arial, Helvetica, sans-serif`;
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.lineJoin = "round";
    context.shadowColor = "rgba(10, 15, 25, 0.78)";
    context.shadowBlur = Math.max(2, Math.round(3 * scale));
    context.shadowOffsetX = Math.max(1, Math.round(2 * scale));
    context.shadowOffsetY = Math.max(1, Math.round(3 * scale));
    context.lineWidth = Math.max(2, Math.round(3 * scale));
    context.strokeStyle = mark.border;
    context.strokeText(mark.text, centerX, centerY);
    context.fillStyle = mark.fill;
    context.fillText(mark.text, centerX, centerY);
    context.restore();
}

function gridConditionFontSize(layout) {
    return Math.max(12, Math.round(34 * (layout.cellWidth / 320)));
}

function fitGridText(context, text, maxWidth) {
    if (context.measureText(text).width <= maxWidth) return text;
    let fitted = text;
    while (fitted.length > 1 && context.measureText(`${fitted}…`).width > maxWidth) {
        fitted = fitted.slice(0, -1);
    }
    return `${fitted}…`;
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

function drawGridCardDetails(context, card, x, y, layout) {
    if (!layout.showCardDetails) return;

    const scale = layout.cellWidth / 320;
    const fontSize = Math.max(11, Math.round(15 * scale));
    const price = Number(card.price);
    const gridLanguage = layout.gridLanguage === "en" ? "en" : "pt-BR";
    const localizedPrice = Number.isFinite(price)
        ? new Intl.NumberFormat(gridLanguage === "en" ? "en-US" : "pt-BR", {
            style: "currency",
            currency: "BRL"
        }).format(price)
        : "N/A";
    const details = [];
    if (card.name) {
        details.push({
            text: `${gridLanguage === "en" ? "Card" : "Carta"}: ${card.displayName || card.name}`,
            fontSize,
            bold: true
        });
    }
    details.push({
        text: `${gridLanguage === "en" ? "Price" : "Preço"}: ${localizedPrice}`,
        fontSize: Math.max(15, Math.round(34 * scale)),
        bold: true,
        outlined: true
    });
    details.push({
        text: `${gridLanguage === "en" ? "Number" : "Número"}: ${card.number || "N/A"}`,
        fontSize,
        bold: false
    });
    if (card.holoType) {
        details.push({
            text: `Holo: ${card.holoType}`,
            fontSize,
            bold: false
        });
    }
    context.save();
    context.textAlign = "left";
    context.textBaseline = "top";
    const plaqueInset = Math.max(6, Math.round(10 * scale));
    const plaqueX = x + plaqueInset;
    const plaqueWidth = layout.cellWidth - 2 * plaqueInset;
    const textX = plaqueX + Math.max(5, Math.round(8 * scale));
    const maxWidth = plaqueWidth - Math.max(10, Math.round(16 * scale));
    let textY = y + layout.cardImageHeight + Math.max(14, Math.round(18 * scale));
    details.forEach((detail) => {
        context.font = `${detail.bold ? "bold " : ""}${detail.fontSize}px Arial, Helvetica, sans-serif`;
        const fittedText = fitGridText(context, detail.text, maxWidth);
        if (detail.outlined) {
            context.lineJoin = "round";
            context.lineWidth = Math.max(2, Math.round(3 * scale));
            context.strokeStyle = "#fff2c2";
            context.shadowColor = "rgba(62, 37, 8, 0.65)";
            context.shadowBlur = Math.max(1, Math.round(2 * scale));
            context.strokeText(fittedText, textX, textY);
            context.shadowBlur = 0;
        }
        context.fillStyle = detail.outlined ? "#321d08" : "#49300f";
        context.fillText(fittedText, textX, textY);
        textY += Math.max(14, Math.round(detail.fontSize * 1.12));
    });
    context.restore();
}

function drawGoldPlaque(context, x, y, width, height, scale) {
    const inset = Math.max(5, Math.round(8 * scale));
    const plaqueX = x + inset;
    const plaqueY = y + layoutPlaqueTopInset(scale);
    const plaqueWidth = width - inset * 2;
    const plaqueHeight = height - layoutPlaqueTopInset(scale) - inset;
    if (plaqueWidth <= 0 || plaqueHeight <= 0) return;

    context.save();
    context.shadowColor = "rgba(48, 29, 8, 0.16)";
    context.shadowBlur = Math.max(1, Math.round(2 * scale));
    context.shadowOffsetY = Math.max(0.5, Math.round(scale));
    const tracePlaque = () => {
        context.beginPath();
        if (typeof context.roundRect === "function") {
            context.roundRect(
                plaqueX,
                plaqueY,
                plaqueWidth,
                plaqueHeight,
                Math.max(3, Math.round(7 * scale))
            );
        } else {
            context.rect(plaqueX, plaqueY, plaqueWidth, plaqueHeight);
        }
    };
    const gold = context.createLinearGradient(0, plaqueY, 0, plaqueY + plaqueHeight);
    gold.addColorStop(0, "#e8d18c");
    gold.addColorStop(0.28, "#ddc274");
    gold.addColorStop(0.58, "#e5ce87");
    gold.addColorStop(1, "#d5b86b");
    tracePlaque();
    context.fillStyle = gold;
    context.fill();
    context.save();
    tracePlaque();
    context.clip();
    const sheen = context.createLinearGradient(
        plaqueX,
        plaqueY,
        plaqueX + plaqueWidth * 0.82,
        plaqueY + plaqueHeight * 0.72
    );
    sheen.addColorStop(0, "rgba(255, 255, 255, 0.16)");
    sheen.addColorStop(0.28, "rgba(255, 255, 255, 0.08)");
    sheen.addColorStop(0.62, "rgba(255, 255, 255, 0.025)");
    sheen.addColorStop(1, "rgba(255, 255, 255, 0)");
    context.fillStyle = sheen;
    context.fillRect(plaqueX, plaqueY, plaqueWidth, plaqueHeight);

    context.globalCompositeOperation = "screen";
    const highlightX = plaqueX + plaqueWidth * 0.32;
    const highlightY = plaqueY + plaqueHeight * 0.16;
    const specular = context.createRadialGradient(
        highlightX,
        highlightY,
        0,
        highlightX,
        highlightY,
        plaqueWidth * 0.7
    );
    specular.addColorStop(0, "rgba(255, 255, 255, 0.16)");
    specular.addColorStop(0.28, "rgba(255, 255, 255, 0.07)");
    specular.addColorStop(1, "rgba(255, 255, 255, 0)");
    context.fillStyle = specular;
    context.fillRect(plaqueX, plaqueY, plaqueWidth, plaqueHeight);
    context.restore();
    context.shadowColor = "transparent";
    context.lineWidth = Math.max(1, Math.round(1.5 * scale));
    context.strokeStyle = "rgba(91, 67, 25, 0.82)";
    context.stroke();

    const innerInset = Math.max(3, Math.round(5 * scale));
    context.beginPath();
    if (typeof context.roundRect === "function") {
        context.roundRect(
            plaqueX + innerInset,
            plaqueY + innerInset,
            plaqueWidth - innerInset * 2,
            plaqueHeight - innerInset * 2,
            Math.max(2, Math.round(4 * scale))
        );
    } else {
        context.rect(
            plaqueX + innerInset,
            plaqueY + innerInset,
            plaqueWidth - innerInset * 2,
            plaqueHeight - innerInset * 2
        );
    }
    context.lineWidth = Math.max(1, Math.round(scale));
    context.strokeStyle = "rgba(119, 88, 31, 0.62)";
    context.stroke();

    const rivetRadius = Math.max(1.2, 1.7 * scale);
    for (const rivetX of [plaqueX + innerInset + rivetRadius, plaqueX + plaqueWidth - innerInset - rivetRadius]) {
        for (const rivetY of [plaqueY + innerInset + rivetRadius, plaqueY + plaqueHeight - innerInset - rivetRadius]) {
            context.beginPath();
            context.arc(rivetX, rivetY, rivetRadius, 0, Math.PI * 2);
            context.fillStyle = "rgba(107, 78, 28, 0.72)";
            context.fill();
            context.lineWidth = Math.max(1, scale * 0.55);
            context.strokeStyle = "rgba(255, 239, 185, 0.55)";
            context.stroke();
        }
    }
    context.restore();
}

function layoutPlaqueTopInset(scale) {
    return Math.max(3, Math.round(5 * scale));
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
    drawWoodFrame(
        context,
        x,
        y,
        layout.cellWidth,
        cardImageHeight,
        layout.cardBorderWidth,
        index
    );
    context.restore();
    if (layout.showCardDetails) {
        drawGoldPlaque(
            context,
            x,
            y + cardImageHeight,
            layout.cellWidth,
            layout.cellHeight - cardImageHeight,
            layout.cellWidth / 320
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
}

function createGridCanvas(
    cardCount,
    header,
    avatar,
    showCardDetails = false,
    sourceCellWidths = []
) {
    const columns = Math.ceil(Math.sqrt(cardCount));
    const rows = Math.ceil(cardCount / columns);
    const gap = 24;
    const sideBorderWidth = 9;
    const maxDimension = 16_000;
    const maxCanvasPixels = 60_000_000;
    const cardHeightRatio = 1.4;
    const detailsHeightRatio = showCardDetails ? 122 / 320 : 0;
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

    const groupColor = downloadGridButton.dataset.gridBackgroundColor;
    const groupTextColor = downloadGridButton.dataset.gridTextColor;
    const styledHeader = {
        ...header,
        textColor: groupTextColor || "#1f2937"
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
    backdrop.addColorStop(0, "#f4f6fa");
    backdrop.addColorStop(1, "#e5eaf3");
    context.fillStyle = backdrop;
    context.fillRect(0, 0, canvas.width, canvas.height);
    drawGridHeader(context, styledHeader, headerLayout, avatar);

    drawWoodSideBorders(context, canvas.width, canvas.height, sideBorderWidth);

    const layout = {
        columns,
        cellWidth,
        cellHeight,
        cardImageHeight: Math.round(cellWidth * cardHeightRatio),
        cardBorderWidth: Math.max(1, Math.round(15 * cellWidth / 320)),
        showCardDetails,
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
            group_id: downloadGridButton.dataset.gridGroupId
                ? Number(downloadGridButton.dataset.gridGroupId)
                : null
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

async function downloadSelectedGrid() {
    const selected = selectedCards();
    if (!selected.length || gridDownloadRunning) return;

    gridDownloadRunning = true;
    updateSelectionActions();
    startGridDownloadAnimation(selected.length);

    let avatar = null;
    let cardImages = [];
    try {
        const cards = selected.map((element) => ({
            name: isPortugueseCardLanguage(element.dataset.cardLanguage)
                ? ""
                : element.dataset.cardName,
            displayName: isPortugueseCardLanguage(element.dataset.cardLanguage)
                ? ""
                : element.dataset.cardName,
            number: formatCardSetNumber(
                element.dataset.cardNumber,
                element.dataset.cardSetTotal
            ),
            holoType: element.dataset.cardHoloType || "",
            price: Number(element.dataset.cardValue),
            quantity: Number(element.dataset.cardQuantity),
            condition: element.dataset.cardCondition,
            imageSource: element.dataset.gridImage,
            imageElement: element.querySelector("img"),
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
            description: downloadGridButton.dataset.gridDescription || "",
            gridLanguage: downloadGridButton.dataset.gridLanguage || "pt-BR",
            storeName: downloadGridButton.dataset.gridStoreName || "",
            instagramHandle: downloadGridButton.dataset.gridInstagram || "",
            xHandle: downloadGridButton.dataset.gridX || "",
            profileName: downloadGridButton.dataset.gridProfileName || ""
        };
        avatar = await loadGridImage(downloadGridButton.dataset.gridAvatar);
        cardImages = await Promise.all(
            cards.map((card) => loadGridImage(card.imageSource, card.imageElement))
        );
        const sourceCellWidths = cardImages
            .filter(Boolean)
            .map((image) => getGridImageDimensions(image).width);
        const { canvas, columns, rows, drawCard } = createGridCanvas(
            cards.length,
            header,
            avatar,
            cards.length <= 25,
            sourceCellWidths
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
                        price: card.price,
                        image: cardImages[index],
                        quantity: card.quantity,
                        condition: card.condition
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
        stopGridDownloadAnimation();
        gridDownloadRunning = false;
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
    cardElement.dataset.cardCollection = updatedCard.collection_name || "";
    cardElement.dataset.cardNumber = updatedCard.number || "";
    cardElement.dataset.cardSetTotal = updatedCard.set_display_total ?? "";
    cardElement.dataset.cardCollectionNumber = updatedCard.collection_number || "";
    cardElement.dataset.cardQuantity = String(updatedCard.quantity);
    cardElement.dataset.cardValue = String(updatedCard.value);
    cardElement.dataset.cardCondition = updatedCard.condition || "";
    cardElement.dataset.cardGroupId = updatedCard.group ? String(updatedCard.group.id) : "";
    cardElement.dataset.cardType = updatedCard.card_type;
    const typeBadge = cardElement.querySelector("[data-card-type-badge]");
    if (typeBadge) {
        typeBadge.textContent = updatedCard.card_type === "pokemon"
            ? "Pokémon"
            : updatedCard.card_type.charAt(0).toUpperCase()
                + updatedCard.card_type.slice(1);
    }

    const title = cardElement.querySelector("[data-card-title]");
    title.textContent = displayName;
    title.href = `/cards/${updatedId}`;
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

    for (const [field, value] of Object.entries({
        collection: updatedCard.collection_name,
        number: formatCardSetNumber(
            updatedCard.number,
            updatedCard.set_display_total
        )
    })) {
        const element = cardElement.querySelector(`[data-card-field="${field}"]`);
        element.textContent = value || "N/A";
    }

    const languageTag = cardElement.querySelector("[data-card-language-tag]");
    if (languageTag) {
        const language = updatedCard.language || "";
        languageTag.hidden = !language;
        languageTag.title = language;
        const label = languageTag.querySelector("[data-language-label]");
        if (label) label.textContent = language;
        const flag = cardLanguageFlagPaths[language.trim().toLowerCase()];
        const emoji = cardLanguageFlagEmojis[language.trim().toLowerCase()];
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

    if (updatedCard.has_image && updatedCard.picture_path) {
        let image = cardElement.querySelector("[data-card-image]");
        if (!image) {
            image = document.createElement("img");
            image.dataset.cardImage = "";
            image.alt = displayName;
            cardElement.querySelector("[data-card-placeholder]")?.remove();
            cardElement.querySelector(".card-heading-row")?.before(image);
        }
        image.src = `/static/${updatedCard.picture_path}?v=${Date.now()}`;
        image.alt = displayName;
        cardElement.dataset.gridImage = `/static/${updatedCard.picture_path}`;
    }
    const valueInput = cardElement.querySelector("[data-card-value]");
    if (valueInput) {
        const oldValueId = valueInput.id;
        const newValueId = `card-value-${updatedId}`;
        valueInput.id = newValueId;
        const valueLabel = cardElement.querySelector(`label[for="${oldValueId}"]`);
        if (valueLabel) valueLabel.htmlFor = newValueId;
    }

    const existingGroupBadge = cardElement.querySelector(".card-group-badge");
    if (updatedCard.group) {
        updateCardGroupBadge(cardElement, {
            group_name: updatedCard.group.name,
            group_color: updatedCard.group.color,
            group_text_color: updatedCard.group.text_color,
        });
    } else {
        existingGroupBadge?.remove();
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

async function loadCardEditor(cardId) {
    const requestId = ++cardEditorRequestId;
    cardEditorModalTitle.textContent = "Edit card";
    cardEditorModalContent.replaceChildren();
    setCardEditorStatus("Loading card editor...", "info");
    window.bootstrap.Modal.getOrCreateInstance(cardEditorModal).show();

    try {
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

        const form = document.importNode(sourceForm, true);
        form.action = `/cards/edit/${encodeURIComponent(cardId)}`;
        window.initializeCardEditor?.(form);
        form.addEventListener("submit", (event) => saveCardFromEditor(event, cardId, form));
        form.querySelector('a[href="/cards"]')?.addEventListener("click", (event) => {
            event.preventDefault();
            window.bootstrap.Modal.getOrCreateInstance(cardEditorModal).hide();
        });
        cardEditorModalContent.replaceChildren(form);
        setCardEditorStatus();
    } catch (error) {
        if (requestId === cardEditorRequestId) {
            setCardEditorStatus(error.message, "danger");
        }
    }
}

async function showUpdatedCardDetails(cardId, updatedCard) {
    const response = await fetch(`/cards/${encodeURIComponent(cardId)}`, {
        headers: { Accept: "text/html" }
    });
    if (!response.ok) throw new Error("Saved changes, but could not load card details.");
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    const details = page.querySelector("section.surface");
    if (!details) throw new Error("Saved changes, but could not load card details.");

    cardEditorModalTitle.textContent = updatedCard.display_name || updatedCard.name;
    cardEditorModalContent.replaceChildren(document.importNode(details, true));
    setCardEditorStatus();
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

cardGrid.addEventListener("submit", deleteCardFromList);

selectAllCardsButton.addEventListener("click", () => {
    const allSelected = cardCheckboxes.length > 0
        && cardCheckboxes.every((checkbox) => checkbox.checked);
    cardCheckboxes.forEach((checkbox) => {
        checkbox.checked = !allSelected;
    });
    updateSelectionActions();
});

downloadGridButton.addEventListener("click", downloadSelectedGrid);
shareButton.addEventListener("click", function () {
    const ids = selectedCardIds();
    if (!ids.length) return;
    selectedIdsInput.value = ids.join(",");
    shareForm.submit();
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

applyCardTypeFilter();
