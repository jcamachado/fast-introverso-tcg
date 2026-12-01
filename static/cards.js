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

function drawPlaceholder(context, name, x, y, width, height) {
    context.fillStyle = "#eef1f7";
    context.fillRect(x, y, width, height);
    context.fillStyle = "#6c7484";
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.font = "600 16px system-ui, sans-serif";
    context.fillText(name, x + width / 2, y + height / 2 - 12, width - 24);
    context.font = "14px system-ui, sans-serif";
    context.fillText("No image", x + width / 2, y + height / 2 + 14);
}

function createGridCanvas(cards) {
    const columns = Math.ceil(Math.sqrt(cards.length));
    const rows = Math.ceil(cards.length / columns);
    const gap = 16;
    const maxDimension = 6000;
    const cardHeightRatio = 1.4;
    const cellWidth = Math.floor(Math.min(
        320,
        (maxDimension - gap * (columns + 1)) / columns,
        (maxDimension - gap * (rows + 1)) / rows / cardHeightRatio
    ));
    if (cellWidth < 48) {
        throw new Error("Too many cards for one grid. Select fewer cards and try again.");
    }

    const cellHeight = Math.round(cellWidth * cardHeightRatio);
    const canvas = document.createElement("canvas");
    canvas.width = columns * cellWidth + (columns + 1) * gap;
    canvas.height = rows * cellHeight + (rows + 1) * gap;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Unable to create the grid canvas.");

    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, canvas.width, canvas.height);

    cards.forEach((card, index) => {
        const x = gap + (index % columns) * (cellWidth + gap);
        const y = gap + Math.floor(index / columns) * (cellHeight + gap);
        context.fillStyle = "#f4f6fb";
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
            drawPlaceholder(context, card.name, x, y, cellWidth, cellHeight);
        }

        context.strokeStyle = "#dfe3eb";
        context.strokeRect(x, y, cellWidth, cellHeight);
    });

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
        const cards = await Promise.all(selected.map(async (element) => ({
            name: element.dataset.cardName,
            image: await loadGridImage(element.dataset.gridImage)
        })));
        const { canvas, columns, rows } = createGridCanvas(cards);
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
