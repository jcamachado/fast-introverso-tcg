const cardCheckboxes = Array.from(document.querySelectorAll(".select-checkbox"));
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
let gridDownloadRunning = false;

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
        `${selectionAction} all cards currently shown by the group filter`
    );
    downloadGridButton.disabled = count === 0 || gridDownloadRunning;
    shareButton.disabled = count === 0;
    deleteSelectedButton.hidden = count === 0;
    downloadGridLabel.textContent = gridDownloadRunning
        ? "Preparing grid..."
        : count
            ? `Download grid (${count})`
            : "Download grid";
}

function setActionStatus(message, type) {
    actionStatus.textContent = message;
    actionStatus.className = `alert alert-${type} mt-3`;
}

function loadGridImage(source) {
    if (!source) return Promise.resolve(null);
    return new Promise((resolve) => {
        const image = new Image();
        image.onload = () => resolve(image);
        image.onerror = () => resolve(null);
        image.src = source;
    });
}

function drawPlaceholder(context, name, x, y, width, height, backgroundColor, textColor) {
    context.fillStyle = backgroundColor;
    context.fillRect(x, y, width, height);
    context.fillStyle = textColor;
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.font = "600 16px system-ui, sans-serif";
    context.fillText(name, x + width / 2, y + height / 2 - 12, width - 24);
    context.font = "14px system-ui, sans-serif";
    context.fillText("No image", x + width / 2, y + height / 2 + 14);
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
        const diameter = innerRadius * 2;
        const scale = Math.max(
            diameter / image.naturalWidth,
            diameter / image.naturalHeight
        );
        const sourceWidth = diameter / scale;
        const sourceHeight = diameter / scale;
        context.drawImage(
            image,
            (image.naturalWidth - sourceWidth) / 2,
            (image.naturalHeight - sourceHeight) / 2,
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
        context.font = `600 ${Math.round(size * 0.38)}px system-ui, sans-serif`;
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

function layoutGridHeader(context, width, header, sideBorderWidth) {
    const padding = sideBorderWidth + 18;
    const avatarSize = 128;
    const textX = padding + avatarSize + 16;
    const horizontalScale = 1.1;
    const textWidth = Math.max(1, (width - textX - padding) / horizontalScale);
    const descriptionLines = [];
    if (header.description) {
        context.font = "700 36px Arial, Helvetica, sans-serif";
        descriptionLines.push(...wrapCanvasText(context, header.description, textWidth));
    }

    const details = [];
    if (header.storeName) details.push(`Nome da Lojinha: ${header.storeName}`);
    if (header.instagramHandle) details.push(`Instagram: @${header.instagramHandle}`);
    if (header.xHandle) details.push(`X: @${header.xHandle}`);

    context.font = "22px Arial, Helvetica, sans-serif";
    const detailLines = details.flatMap((detail) =>
        wrapCanvasText(context, detail, textWidth)
    );
    const descriptionHeight = descriptionLines.length * 44;
    const detailSpacing = descriptionLines.length && detailLines.length ? 16 : 0;
    const textHeight = descriptionHeight + detailSpacing + detailLines.length * 30;
    const headerHeight = padding + Math.max(avatarSize, textHeight) + padding;

    return {
        padding,
        avatarSize,
        textX,
        horizontalScale,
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
    context.font = "700 64px Arial, Helvetica, sans-serif";
    context.save();
    context.translate(layout.textX, 0);
    context.scale(layout.horizontalScale, 1);
    for (const line of layout.descriptionLines) {
        context.fillText(line, 0, textY);
        textY += 44;
    }
    if (layout.descriptionLines.length && layout.detailLines.length) textY += 16;

    context.font = "22px Arial, Helvetica, sans-serif";
    for (const line of layout.detailLines) {
        context.fillText(line, 0, textY);
        textY += 30;
    }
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
        ? ["#704322", "#a87545", "#59351f"]
        : ["#59351f", "#a87545", "#704322"];
    gradient.addColorStop(0, colors[0]);
    gradient.addColorStop(0.5, colors[1]);
    gradient.addColorStop(1, colors[2]);
    return gradient;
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

    context.fillStyle = "rgba(255, 225, 180, 0.3)";
    context.fillRect(3, 0, 1, height);
    context.fillRect(width - 4, 0, 1, height);
    context.fillStyle = "rgba(45, 25, 12, 0.22)";
    context.fillRect(borderWidth - 1, 0, 1, height);
    context.fillRect(width - borderWidth, 0, 1, height);
}

function drawWoodFrame(context, x, y, width, height, borderWidth) {
    context.fillStyle = createWoodGradient(context, x, width);
    context.fillRect(x, y, width, borderWidth);
    context.fillRect(x, y + height - borderWidth, width, borderWidth);
    context.fillStyle = createWoodGradient(context, x, borderWidth);
    context.fillRect(x, y, borderWidth, height);
    context.fillStyle = createWoodGradient(
        context,
        x + width - borderWidth,
        borderWidth,
        true
    );
    context.fillRect(x + width - borderWidth, y, borderWidth, height);
}

function createGridCanvas(cards, header, avatar) {
    const columns = Math.ceil(Math.sqrt(cards.length));
    const rows = Math.ceil(cards.length / columns);
    const gap = 16;
    const sideBorderWidth = 9;
    const cardBorderWidth = 6;
    const maxDimension = 6000;
    const cardHeightRatio = 1.4;
    let cellWidth = Math.floor(Math.min(
        320,
        (maxDimension - 2 * sideBorderWidth - gap * (columns + 1)) / columns,
        (maxDimension - gap * (rows + 1)) / rows / cardHeightRatio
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
        canvas.width =
            columns * cellWidth + (columns + 1) * gap + 2 * sideBorderWidth;
        headerLayout = layoutGridHeader(
            context,
            canvas.width,
            styledHeader,
            sideBorderWidth
        );
        cellHeight = Math.round(cellWidth * cardHeightRatio);
        const totalHeight =
            headerLayout.headerHeight + rows * cellHeight + (rows + 1) * gap;
        if (totalHeight <= maxDimension) break;

        const availableCellHeight = Math.floor(
            (maxDimension - headerLayout.headerHeight - (rows + 1) * gap) / rows
        );
        const nextCellWidth = Math.min(
            cellWidth - 1,
            Math.floor(availableCellHeight / cardHeightRatio)
        );
        if (nextCellWidth < 48) {
            throw new Error("Too many cards for one grid. Select fewer cards and try again.");
        }
        cellWidth = nextCellWidth;
    }

    const headerHeight = headerLayout.headerHeight;
    canvas.height = headerHeight + rows * cellHeight + (rows + 1) * gap;
    context.fillStyle = groupColor || "#ffffff";
    context.fillRect(0, 0, canvas.width, canvas.height);
    drawGridHeader(context, styledHeader, headerLayout, avatar);

    cards.forEach((card, index) => {
        const x = sideBorderWidth + gap + (index % columns) * (cellWidth + gap);
        const y = headerHeight + gap + Math.floor(index / columns) * (cellHeight + gap);
        context.fillStyle = groupColor || "#f4f6fb";
        context.fillRect(x, y, cellWidth, cellHeight);

        if (card.image) {
            const scale = Math.min(
                cellWidth / card.image.naturalWidth,
                cellHeight / card.image.naturalHeight
            );
            const width = card.image.naturalWidth * scale;
            const height = card.image.naturalHeight * scale;
            context.drawImage(
                card.image,
                x + (cellWidth - width) / 2,
                y + (cellHeight - height) / 2,
                width,
                height
            );
        } else {
            drawPlaceholder(
                context,
                card.name,
                x,
                y,
                cellWidth,
                cellHeight,
                groupColor || "#eef1f7",
                groupTextColor || "#6c7484"
            );
        }

        const portraitSize = Math.min(
            52,
            cellWidth - 2 * cardBorderWidth - 8,
            cellHeight - 2 * cardBorderWidth - 8
        );
        const portraitInset = Math.min(
            8,
            Math.floor((cellWidth - 2 * cardBorderWidth - portraitSize) / 2)
        );
        context.save();
        context.globalAlpha = 0.3;
        drawGlassAvatar(
            context,
            avatar,
            styledHeader.profileName.trim().charAt(0).toUpperCase(),
            x + cellWidth - cardBorderWidth - portraitSize - portraitInset,
            y + cellHeight - cardBorderWidth - portraitSize - portraitInset,
            portraitSize
        );
        context.restore();

        drawWoodFrame(context, x, y, cellWidth, cellHeight, cardBorderWidth);
    });

    drawWoodSideBorders(context, canvas.width, canvas.height, sideBorderWidth);

    return { canvas, columns, rows };
}

function downloadCanvas(canvas) {
    return new Promise((resolve, reject) => {
        canvas.toBlob((blob) => {
            if (!blob) {
                reject(new Error("Unable to create the selected-card grid."));
                return;
            }

            const url = URL.createObjectURL(blob);
            const link = document.createElement("a");
            link.href = url;
            link.download = "selected-cards-grid.png";
            document.body.appendChild(link);
            link.click();
            link.remove();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
            resolve();
        }, "image/png");
    });
}

async function downloadSelectedGrid() {
    const selected = selectedCards();
    if (!selected.length || gridDownloadRunning) return;

    gridDownloadRunning = true;
    updateSelectionActions();
    setActionStatus(`Preparing a grid of ${selected.length} cards...`, "info");

    try {
        const [cards, avatar] = await Promise.all([
            Promise.all(selected.map(async (element) => ({
                name: element.dataset.cardName,
                image: await loadGridImage(element.dataset.gridImage)
            }))),
            loadGridImage(downloadGridButton.dataset.gridAvatar)
        ]);
        const header = {
            description: downloadGridButton.dataset.gridDescription || "",
            storeName: downloadGridButton.dataset.gridStoreName || "",
            instagramHandle: downloadGridButton.dataset.gridInstagram || "",
            xHandle: downloadGridButton.dataset.gridX || "",
            profileName: downloadGridButton.dataset.gridProfileName || ""
        };
        const { canvas, columns, rows } = createGridCanvas(cards, header, avatar);
        await downloadCanvas(canvas);
        setActionStatus(
            `Downloaded a ${rows} x ${columns} grid of ${cards.length} cards.`,
            "success"
        );
    } catch (error) {
        console.error(error);
        setActionStatus(error.message, "danger");
    } finally {
        gridDownloadRunning = false;
        updateSelectionActions();
    }
}

cardCheckboxes.forEach((checkbox) => {
    checkbox.addEventListener("change", updateSelectionActions);
});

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
    const ids = cardCheckboxes
        .filter((checkbox) => checkbox.checked)
        .map((checkbox) => checkbox.dataset.id);
    if (!ids.length) return;
    selectedIdsInput.value = ids.join(",");
    shareForm.submit();
});

deleteSelectedButton.addEventListener("click", () => {
    const ids = cardCheckboxes
        .filter((checkbox) => checkbox.checked)
        .map((checkbox) => checkbox.dataset.id);
    if (!ids.length) return;

    const cardLabel = ids.length === 1 ? "card" : "cards";
    if (!window.confirm(`Delete ${ids.length} selected ${cardLabel}? This cannot be undone.`)) {
        return;
    }

    deleteSelectedIdsInput.value = ids.join(",");
    deleteSelectedForm.submit();
});

updateSelectionActions();
