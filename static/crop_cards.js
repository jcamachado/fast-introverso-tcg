    const fileInput = document.getElementById("fileInput");
    const imageQueue = document.getElementById("imageQueue");
    const imageItemTemplate = document.getElementById("imageItemTemplate");
    const batchToolbar = document.getElementById("batchToolbar");
    const batchSummary = document.getElementById("batchSummary");
    const batchStatus = document.getElementById("batchStatus");
    const downloadGridButton = document.getElementById("downloadGridButton");
    const downloadSelectedButton = document.getElementById("downloadSelectedButton");
    const saveSelectedButton = document.getElementById("saveSelectedButton");
    const editorPanel = document.getElementById("editorPanel");
    const closeEditorButton = document.getElementById("closeEditorButton");
    const stage = document.getElementById("stage");
    const rotationControl = document.getElementById("rotationControl");
    const rotationInput = document.getElementById("rotationInput");
    const rotationSlider = document.getElementById("rotationSlider");
    const sourceCanvas = document.getElementById("sourceCanvas");
    const overlayCanvas = document.getElementById("overlayCanvas");
    const cropPreviewPanel = document.getElementById("cropPreviewPanel");
    const previewOptions = document.getElementById("previewOptions");
    const status = document.getElementById("status");
    const detectedActions = document.getElementById("detectedActions");
    const confirmButton = document.getElementById("confirmButton");
    const guidedDetectionButton = document.getElementById("guidedDetectionButton");
    const guidedDetectionPanel = document.getElementById("guidedDetectionPanel");
    const guidedImageInfo = document.getElementById("guidedImageInfo");
    const guidedBorderType = document.getElementById("guidedBorderType");
    const guidedDirection = document.getElementById("guidedDirection");
    const guidedLighting = document.getElementById("guidedLighting");
    const guidedClipLimit = document.getElementById("guidedClipLimit");
    const guidedClipLimitValue = document.getElementById("guidedClipLimitValue");
    const guidedBlockSize = document.getElementById("guidedBlockSize");
    const guidedThresholdC = document.getElementById("guidedThresholdC");
    const guidedMorphologySize = document.getElementById("guidedMorphologySize");
    const guidedPathSummary = document.getElementById("guidedPathSummary");
    const guidedGrayPreview = document.getElementById("guidedGrayPreview");
    const guidedClahePreview = document.getElementById("guidedClahePreview");
    const guidedMaskPreview = document.getElementById("guidedMaskPreview");
    const runGuidedDetectionButton = document.getElementById("runGuidedDetectionButton");
    const guidedDetectionStatus = document.getElementById("guidedDetectionStatus");
    const guidedFeedback = document.getElementById("guidedFeedback");
    const guidedCoordinates = document.getElementById("guidedCoordinates");
    const adjustCornersButton = document.getElementById("adjustCornersButton");
    const scanAgainButton = document.getElementById("scanAgainButton");
    const defaultGuidedSettings = {
        borderType: "straight",
        direction: "any",
        lighting: "uneven",
        clipLimit: 2,
        blockSize: 11,
        thresholdC: 2,
        morphologySize: 3
    };

    let imageItems = [];
    let activeItem = null;
    let editorOpen = false;
    let nextImageItemId = 0;
    let sourceImage = null;
    let baseImageWidth = 0;
    let baseImageHeight = 0;
    let rotationDegrees = 0;
    let detectedQuad = null;
    let detectedCandidates = [];
    let selectedCandidateIndex = 0;
    let croppedBlob = null;
    let detectionRequestId = 0;
    let borderAnimationFrame = null;
    let manualAdjustmentActive = false;
    let manualToolsVisible = false;
    let guidedDetectionOpen = false;
    let dragState = null;
    const automaticDetectionQueue = [];
    let automaticDetectionRunning = false;
    let automaticDetectionWorker = null;
    let gridDownloadRunning = false;
    let candidatePreviewRunId = 0;
    let candidatePreviewQueue = Promise.resolve();
    const borderColors = ["#35d07f", "#ff4d4f", "#4d79ff"];

    function imageBaseName(item) {
        return item.file.name.replace(/\.[^.]+$/, "") || "Cropped Card";
    }

    function setBatchStatus(message, type = "info") {
        batchStatus.textContent = message;
        batchStatus.className = `alert alert-${type}`;
    }

    function readGuidedSettings() {
        const clipLimit = Number(guidedClipLimit.value);
        const blockSize = Number(guidedBlockSize.value);
        const thresholdC = Number(guidedThresholdC.value);
        const morphologySize = Number(guidedMorphologySize.value);
        return {
            borderType: guidedBorderType.value,
            direction: guidedDirection.value,
            lighting: guidedLighting.value,
            clipLimit: Number.isFinite(clipLimit)
                ? Math.max(2, Math.min(4, clipLimit))
                : defaultGuidedSettings.clipLimit,
            blockSize: [11, 15, 21, 31].includes(blockSize)
                ? blockSize
                : defaultGuidedSettings.blockSize,
            thresholdC: Number.isFinite(thresholdC)
                ? Math.max(-4, Math.min(8, Math.round(thresholdC)))
                : defaultGuidedSettings.thresholdC,
            morphologySize: [3, 5, 7, 9, 15].includes(morphologySize)
                ? morphologySize
                : defaultGuidedSettings.morphologySize
        };
    }

    function applyGuidedSettings(settings) {
        const values = { ...defaultGuidedSettings, ...settings };
        guidedBorderType.value = values.borderType === "curved" ? "curved" : "straight";
        guidedDirection.value = ["horizontal", "vertical"].includes(values.direction)
            ? values.direction
            : "any";
        guidedLighting.value = values.lighting === "even" ? "even" : "uneven";
        guidedClipLimit.value = String(Math.max(2, Math.min(4, values.clipLimit)));
        guidedBlockSize.value = ["11", "15", "21", "31"].includes(String(values.blockSize))
            ? String(values.blockSize)
            : "11";
        guidedThresholdC.value = String(
            Math.max(-4, Math.min(8, Math.round(Number(values.thresholdC) || 0)))
        );
        guidedMorphologySize.value = ["3", "5", "7", "9", "15"].includes(
            String(values.morphologySize)
        )
            ? String(values.morphologySize)
            : "3";
        guidedClipLimitValue.value = Number(guidedClipLimit.value).toFixed(1);
        updateGuidedPathSummary();
    }

    function updateGuidedPathSummary() {
        const settings = readGuidedSettings();
        const directionalSobel =
            settings.borderType === "straight" && settings.direction !== "any";
        const path = directionalSobel
            ? `directional Sobel (${settings.direction}) with adaptive threshold`
            : "adaptive Gaussian threshold";
        guidedPathSummary.textContent =
            `Path: CLAHE (clip ${settings.clipLimit.toFixed(1)}, 8x8) -> ${path} -> ` +
            `morphology close (${settings.morphologySize}x${settings.morphologySize}) -> ` +
            "card-ratio contour filtering.";
    }

    function renderGuidedGrayscalePreview() {
        if (!sourceCanvas.width || !sourceCanvas.height) return;
        const source = sourceCanvas.getContext("2d").getImageData(
            0,
            0,
            sourceCanvas.width,
            sourceCanvas.height
        );
        const grayscale = new ImageData(source.width, source.height);
        for (let index = 0; index < source.data.length; index += 4) {
            const value = Math.round(
                source.data[index] * 0.299 +
                source.data[index + 1] * 0.587 +
                source.data[index + 2] * 0.114
            );
            grayscale.data[index] = value;
            grayscale.data[index + 1] = value;
            grayscale.data[index + 2] = value;
            grayscale.data[index + 3] = 255;
        }
        guidedGrayPreview.width = source.width;
        guidedGrayPreview.height = source.height;
        guidedGrayPreview.getContext("2d").putImageData(grayscale, 0, 0);
    }

    function drawGuidedPreview(canvas, pixels, width, height) {
        canvas.width = width;
        canvas.height = height;
        canvas.getContext("2d").putImageData(
            new ImageData(new Uint8ClampedArray(pixels), width, height),
            0,
            0
        );
    }

    function renderGuidedResult(item) {
        const result = item.guidedResult;
        if (!result) {
            guidedClahePreview.width = 0;
            guidedClahePreview.height = 0;
            guidedMaskPreview.width = 0;
            guidedMaskPreview.height = 0;
            guidedFeedback.classList.add("hidden");
            guidedCoordinates.textContent = "";
            guidedDetectionStatus.textContent = item.guidedMessage || "";
            return;
        }

        drawGuidedPreview(
            guidedClahePreview,
            result.clahePixels,
            result.width,
            result.height
        );
        drawGuidedPreview(
            guidedMaskPreview,
            result.maskPixels,
            result.width,
            result.height
        );
        guidedDetectionStatus.textContent = result.message;
        guidedFeedback.classList.remove("hidden");
        guidedCoordinates.textContent = result.quad
            ? `Detected corners in working-image pixels: ${result.quad
                .map((point, index) =>
                    `${["TL", "TR", "BR", "BL"][index]} (${point.x.toFixed(1)}, ${point.y.toFixed(1)})`
                )
                .join(" | ")}`
            : "No card outline was found with these settings.";
    }

    function restoreGuidedDetectionState(item) {
        runGuidedDetectionButton.disabled = false;
        applyGuidedSettings(item.guidedSettings || defaultGuidedSettings);
        guidedDetectionOpen = !!item.guidedOpen;
        guidedDetectionPanel.classList.toggle("hidden", !guidedDetectionOpen);
        guidedDetectionButton.textContent = guidedDetectionOpen
            ? "Hide guided detection"
            : "Guided detection";
        if (guidedDetectionOpen) {
            guidedImageInfo.textContent =
                `${sourceImage.naturalWidth} x ${sourceImage.naturalHeight} source pixels; ` +
                `${sourceCanvas.width} x ${sourceCanvas.height} working pixels`;
            renderGuidedGrayscalePreview();
            renderGuidedResult(item);
        }
    }

    function updateBatchActions() {
        const selected = imageItems.filter((item) => item.selected);
        const cropped = selected.filter((item) => item.croppedBlob);
        const saveable = cropped.filter((item) => !item.saved && !item.saving);

        batchToolbar.classList.toggle("hidden", imageItems.length === 0);
        batchSummary.textContent =
            `${selected.length} selected; ${cropped.length} cropped`;
        downloadGridButton.disabled = selected.length === 0 || gridDownloadRunning;
        if (gridDownloadRunning) {
            downloadGridButton.textContent = "Preparing grid...";
        } else {
            downloadGridButton.textContent = selected.length
                ? `Download grid (${selected.length})`
                : "Download grid";
        }
        downloadSelectedButton.disabled = cropped.length === 0;
        saveSelectedButton.disabled = saveable.length === 0;
        downloadSelectedButton.textContent = cropped.length
            ? `Download selected (${cropped.length})`
            : "Download selected";
        saveSelectedButton.textContent = saveable.length
            ? `Save selected (${saveable.length})`
            : "Save selected";
    }

    function updateImageItem(item) {
        const { elements } = item;
        const detectionDisplay = {
            queued: {
                icon: "bi-hourglass-split",
                color: "text-secondary",
                message: "Waiting for detection"
            },
            scanning: {
                icon: "bi-arrow-repeat",
                color: "text-primary",
                message: "Detecting card outline..."
            },
            detected: {
                icon: "bi-check-circle-fill",
                color: "text-success",
                message: "Card outline detected"
            },
            "not-detected": {
                icon: "bi-x-circle-fill",
                color: "text-danger",
                message: "Card outline not detected"
            }
        }[item.detectionStatus];

        elements.name.textContent = item.file.name;
        elements.name.title = item.file.name;
        elements.checkbox.checked = item.selected;
        elements.checkbox.setAttribute(
            "aria-label",
            `Select ${item.file.name} for bulk actions`
        );
        elements.statusIcon.className = `bi ${detectionDisplay.icon} ${detectionDisplay.color}`;
        elements.status.textContent = detectionDisplay.message;
        elements.crop.textContent = item.cropMode === "manual"
            ? "Cancel crop"
            : item === activeItem && editorOpen
                ? "Editing"
                : "Edit crop";
        elements.crop.setAttribute(
            "aria-label",
            item.cropMode === "manual"
                ? `Cancel crop for ${item.file.name}`
                : `Edit crop for ${item.file.name}`
        );
        elements.crop.disabled = item.saved;
        elements.download.disabled = !item.croppedBlob;
        elements.save.disabled = !item.croppedBlob || item.saved || item.saving;

        if (item.croppedBlob) {
            if (item.thumbnailBlob !== item.croppedBlob) {
                if (item.thumbnailUrl) URL.revokeObjectURL(item.thumbnailUrl);
                item.thumbnailBlob = item.croppedBlob;
                item.thumbnailUrl = URL.createObjectURL(item.croppedBlob);
            }
            elements.thumbnail.src = item.thumbnailUrl;
            elements.thumbnail.alt = `Cropped preview of ${item.file.name}`;
        } else {
            if (item.thumbnailUrl) URL.revokeObjectURL(item.thumbnailUrl);
            item.thumbnailUrl = null;
            item.thumbnailBlob = null;
            elements.thumbnail.src = item.sourceUrl;
            elements.thumbnail.alt = `Preview of ${item.file.name}`;
        }

        item.element.classList.toggle("active", item === activeItem && editorOpen);
        updateBatchActions();
    }

    function createImageItem(file) {
        const element = imageItemTemplate.content.firstElementChild.cloneNode(true);
        const elements = Object.fromEntries(
            Array.from(element.querySelectorAll("[data-role]"))
                .map((node) => [node.dataset.role, node])
        );
        const item = {
            id: `image-${++nextImageItemId}`,
            file: file,
            sourceUrl: URL.createObjectURL(file),
            selected: true,
            element: element,
            elements: elements,
            stateText: "Scanning",
            detectionStatus: "queued",
            processed: false,
            rotationDegrees: 0,
            detectedQuad: null,
            detectedCandidates: [],
            autoDetectedQuad: null,
            autoDetectedCandidates: [],
            cropMode: null,
            selectedCandidateIndex: 0,
            manualToolsVisible: false,
            manualAdjustmentActive: false,
            croppedBlob: null,
            thumbnailBlob: null,
            thumbnailUrl: null,
            saved: false,
            saving: false,
            editorMessage: null,
            editorStatusType: null,
            manualEdited: false,
            guidedSettings: { ...defaultGuidedSettings },
            guidedOpen: false,
            guidedResult: null,
            guidedMessage: "",
            guidedWorker: null,
            guidedTimeout: null,
            guidedRunId: 0
        };

        elements.checkbox.addEventListener("change", function () {
            item.selected = elements.checkbox.checked;
            updateBatchActions();
        });
        elements.crop.addEventListener("click", function () {
            if (item.cropMode === "manual") {
                cancelItemCrop(item);
                return;
            }
            item.cropMode = "manual";
            item.croppedBlob = null;
            activateImageItem(item, true);
            updateImageItem(item);
        });
        elements.download.addEventListener("click", function () {
            if (item.croppedBlob) {
                downloadBlob(item.croppedBlob, `${imageBaseName(item)}.jpg`);
            }
        });
        elements.save.addEventListener("click", function () {
            saveCroppedItems([item]);
        });

        imageItems.push(item);
        imageQueue.appendChild(element);
        updateImageItem(item);
        queueAutomaticDetection(item);
        return item;
    }

    function queueAutomaticDetection(item) {
        automaticDetectionQueue.push(item);
        processAutomaticDetectionQueue();
    }

    function processAutomaticDetectionQueue() {
        if (automaticDetectionRunning) return;
        const item = automaticDetectionQueue.shift();
        if (!item) return;

        automaticDetectionRunning = true;
        item.detectionStatus = "scanning";
        updateImageItem(item);

        let worker = null;
        let completed = false;
        const finishDetection = function (quad, candidates, resetWorker = false) {
            if (completed) return;
            completed = true;
            clearTimeout(timeoutId);
            if (resetWorker && worker) {
                worker.terminate();
                if (automaticDetectionWorker === worker) {
                    automaticDetectionWorker = null;
                }
            }
            if (quad) {
                item.autoDetectedQuad = quad.map((point) => ({ ...point }));
                item.autoDetectedCandidates = candidates.map((candidate) =>
                    candidate.map((point) => ({ ...point }))
                );
                if (!item.autoDetectedCandidates.length) {
                    item.autoDetectedCandidates = [item.autoDetectedQuad];
                }
                if (item.cropMode === null) item.cropMode = "auto";
            } else if (item.cropMode === null) {
                item.cropMode = "none";
            }
            if (
                quad &&
                !item.manualEdited &&
                item.cropMode !== "manual" &&
                item.cropMode !== "none"
            ) {
                item.detectedQuad = quad.map((point) => ({ ...point }));
                item.detectedCandidates = candidates.map((candidate) =>
                    candidate.map((point) => ({ ...point }))
                );
                if (!item.detectedCandidates.length) {
                    item.detectedCandidates = [item.detectedQuad];
                }
                item.selectedCandidateIndex = 0;
            }
            item.detectionStatus = quad ? "detected" : "not-detected";
            item.processed = true;
            item.stateText = quad ? "Card outline detected" : "Card outline not detected";

            if (activeItem === item && editorOpen) {
                if (
                    quad &&
                    !item.manualEdited &&
                    item.cropMode !== "manual" &&
                    item.cropMode !== "none"
                ) {
                    applyAutomaticDetectionToActiveEditor(item);
                } else if (!quad) {
                    showStatus(
                        "Card outline not detected. Adjust the crop corners manually.",
                        "warning"
                    );
                }
            }

            updateImageItem(item);
            automaticDetectionRunning = false;
            processAutomaticDetectionQueue();
        };

        const timeoutId = setTimeout(function () {
            finishDetection(null, [], true);
        }, 20000);
        const image = new Image();
        image.onload = function () {
            if (completed) return;
            try {
                const scale = Math.min(
                    1,
                    900 / Math.max(image.naturalWidth, image.naturalHeight)
                );
                const canvas = document.createElement("canvas");
                canvas.width = Math.round(image.naturalWidth * scale);
                canvas.height = Math.round(image.naturalHeight * scale);
                const context = canvas.getContext("2d", { willReadFrequently: true });
                if (!context) {
                    throw new Error("Unable to create a canvas for card detection.");
                }
                context.drawImage(image, 0, 0, canvas.width, canvas.height);
                const imageData = context.getImageData(
                    0,
                    0,
                    canvas.width,
                    canvas.height
                );

                worker = automaticDetectionWorker || createDetectionWorker();
                automaticDetectionWorker = worker;
                worker.onmessage = function (event) {
                    if (event.data.error) {
                        console.error(new Error(event.data.error));
                    }
                    finishDetection(
                        event.data.quad || null,
                        event.data.candidates || [],
                        !!event.data.error
                    );
                };
                worker.onerror = function (event) {
                    console.error(event);
                    finishDetection(null, [], true);
                };
                worker.postMessage(
                    { action: "detect", imageData: imageData },
                    [imageData.data.buffer]
                );
            } catch (error) {
                console.error(error);
                finishDetection(null, [], true);
            }
        };
        image.onerror = function () {
            finishDetection(null, []);
        };
        image.src = item.sourceUrl;
    }

    function captureActiveItemState() {
        if (!activeItem) return;
        if (activeItem.stateText === "Cropping") {
            activeItem.stateText = "Crop interrupted; confirm again";
            activeItem.processed = true;
        }
        activeItem.rotationDegrees = rotationDegrees;
        activeItem.detectedQuad = detectedQuad
            ? detectedQuad.map((point) => ({ ...point }))
            : null;
        activeItem.detectedCandidates = detectedCandidates.map((quad) =>
            quad.map((point) => ({ ...point }))
        );
        activeItem.selectedCandidateIndex = selectedCandidateIndex;
        activeItem.manualToolsVisible = manualToolsVisible;
        activeItem.manualAdjustmentActive = manualAdjustmentActive;
        activeItem.croppedBlob = croppedBlob;
        activeItem.guidedSettings = readGuidedSettings();
        activeItem.guidedOpen = guidedDetectionOpen;
        updateImageItem(activeItem);
    }

    function downloadBlob(blob, filename) {
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    function createCropUploadForm(items) {
        const formData = new FormData();
        items.forEach((item) => {
            formData.append("names", imageBaseName(item));
            formData.append(
                "pictures",
                item.croppedBlob,
                `${imageBaseName(item)}.jpg`
            );
        });
        return formData;
    }

    function loadGridImage(source) {
        return new Promise((resolve, reject) => {
            const image = new Image();
            image.onload = () => resolve(image);
            image.onerror = () => reject(new Error("Unable to load an image for the grid."));
            image.src = source;
        });
    }

    async function canvasFromBlob(blob) {
        const url = URL.createObjectURL(blob);
        try {
            const image = await loadGridImage(url);
            const canvas = document.createElement("canvas");
            canvas.width = image.naturalWidth;
            canvas.height = image.naturalHeight;
            canvas.getContext("2d").drawImage(image, 0, 0);
            return canvas;
        } finally {
            URL.revokeObjectURL(url);
        }
    }

    async function createGridSourceCanvas(
        item,
        requestedRotation = item.rotationDegrees || 0
    ) {
        if (
            item === activeItem &&
            editorOpen &&
            sourceImage &&
            sourceCanvas.width &&
            sourceCanvas.height &&
            requestedRotation === rotationDegrees
        ) {
            return sourceCanvas;
        }

        const image = await loadGridImage(item.sourceUrl);
        const scale = Math.min(
            1,
            900 / Math.max(image.naturalWidth, image.naturalHeight)
        );
        const baseWidth = Math.round(image.naturalWidth * scale);
        const baseHeight = Math.round(image.naturalHeight * scale);
        const radians = requestedRotation * Math.PI / 180;
        const cosine = Math.abs(Math.cos(radians));
        const sine = Math.abs(Math.sin(radians));
        const canvas = document.createElement("canvas");
        canvas.width = Math.ceil(baseWidth * cosine + baseHeight * sine);
        canvas.height = Math.ceil(baseWidth * sine + baseHeight * cosine);
        const context = canvas.getContext("2d");
        context.translate(canvas.width / 2, canvas.height / 2);
        context.rotate(radians);
        context.drawImage(
            image,
            -baseWidth / 2,
            -baseHeight / 2,
            baseWidth,
            baseHeight
        );
        return canvas;
    }

    function cropCanvasWithWorker(worker, canvas, quad) {
        const context = canvas.getContext("2d", { willReadFrequently: true });
        if (!context) {
            return Promise.reject(new Error("Unable to read an image for the grid."));
        }
        return cropImageDataWithWorker(
            worker,
            context.getImageData(0, 0, canvas.width, canvas.height),
            quad
        );
    }

    function cropImageDataWithWorker(worker, imageData, quad) {
        return new Promise((resolve, reject) => {
            const timeout = setTimeout(() => {
                reject(new Error("Grid cropping timed out. Check your connection and try again."));
            }, 20000);
            worker.onmessage = function (event) {
                clearTimeout(timeout);
                if (event.data.type === "crop-error") {
                    reject(new Error(event.data.error || "Unable to crop an image for the grid."));
                    return;
                }
                if (
                    event.data.type !== "cropped" ||
                    !event.data.width ||
                    !event.data.height
                ) {
                    reject(new Error("The crop worker returned an invalid grid image."));
                    return;
                }
                const pixels = new Uint8ClampedArray(event.data.pixels);
                if (pixels.length !== event.data.width * event.data.height * 4) {
                    reject(new Error("The crop worker returned incomplete image data."));
                    return;
                }
                const croppedCanvas = document.createElement("canvas");
                croppedCanvas.width = event.data.width;
                croppedCanvas.height = event.data.height;
                croppedCanvas
                    .getContext("2d")
                    .putImageData(
                        new ImageData(pixels, event.data.width, event.data.height),
                        0,
                        0
                    );
                resolve(croppedCanvas);
            };
            worker.onerror = function (event) {
                clearTimeout(timeout);
                console.error(event);
                reject(new Error("Grid cropping failed to run."));
            };
            try {
                worker.postMessage(
                    { action: "crop", imageData: imageData, quad: quad },
                    [imageData.data.buffer]
                );
            } catch (error) {
                clearTimeout(timeout);
                reject(error);
            }
        });
    }

    function gridCropMode(item) {
        return item.cropMode || (item.autoDetectedQuad ? "auto" : "none");
    }

    async function cropImageForGrid(item, worker) {
        const cropMode = gridCropMode(item);
        if (cropMode === "none") {
            return createGridSourceCanvas(item, 0);
        }
        if (item.croppedBlob) {
            return canvasFromBlob(item.croppedBlob);
        }

        if (cropMode === "auto") {
            if (!item.autoDetectedQuad) {
                return createGridSourceCanvas(item, 0);
            }
            const canvas = await createGridSourceCanvas(item, 0);
            return cropCanvasWithWorker(worker, canvas, item.autoDetectedQuad);
        }

        const canvas = await createGridSourceCanvas(item);
        const quad = item === activeItem && editorOpen
            ? selectedQuad() || detectedQuad
            : item.detectedCandidates[item.selectedCandidateIndex] || item.detectedQuad;
        return cropCanvasWithWorker(
            worker,
            canvas,
            quad || createDefaultQuad(canvas.width, canvas.height)
        );
    }

    async function downloadSelectedGrid() {
        if (gridDownloadRunning) return;
        if (editorOpen) captureActiveItemState();
        const selected = imageItems.filter((item) => item.selected);
        if (!selected.length) return;

        gridDownloadRunning = true;
        updateBatchActions();
        let worker = null;
        try {
            setBatchStatus(`Preparing a grid of ${selected.length} images...`, "info");
            const crops = [];
            for (const item of selected) {
                const cropMode = gridCropMode(item);
                if (
                    !item.croppedBlob &&
                    (cropMode === "manual" ||
                        (cropMode === "auto" && item.autoDetectedQuad))
                ) {
                    worker = worker || createDetectionWorker();
                }
                crops.push(await cropImageForGrid(item, worker));
            }

            const columns = Math.ceil(Math.sqrt(crops.length));
            const rows = Math.ceil(crops.length / columns);
            const gap = 8;
            const cellWidth = Math.max(...crops.map((crop) => crop.width));
            const cellHeight = Math.max(...crops.map((crop) => crop.height));
            const grid = document.createElement("canvas");
            grid.width = columns * cellWidth + (columns + 1) * gap;
            grid.height = rows * cellHeight + (rows + 1) * gap;
            const context = grid.getContext("2d");
            context.fillStyle = "#ffffff";
            context.fillRect(0, 0, grid.width, grid.height);

            crops.forEach((crop, index) => {
                const column = index % columns;
                const row = Math.floor(index / columns);
                const scale = Math.min(
                    cellWidth / crop.width,
                    cellHeight / crop.height
                );
                const width = crop.width * scale;
                const height = crop.height * scale;
                const x = gap + column * (cellWidth + gap) + (cellWidth - width) / 2;
                const y = gap + row * (cellHeight + gap) + (cellHeight - height) / 2;
                context.drawImage(crop, x, y, width, height);
            });

            const blob = await new Promise((resolve, reject) => {
                grid.toBlob((result) => {
                    if (result) resolve(result);
                    else reject(new Error("Unable to create the image grid."));
                }, "image/png");
            });
            downloadBlob(blob, "cropped-card-grid.png");
            setBatchStatus(
                `Downloaded a ${rows} x ${columns} grid of ${selected.length} images.`,
                "success"
            );
        } catch (error) {
            console.error(error);
            setBatchStatus(error.message, "danger");
        } finally {
            if (worker) worker.terminate();
            gridDownloadRunning = false;
            updateBatchActions();
        }
    }

    async function saveCroppedItems(items) {
        if (editorOpen) captureActiveItemState();
        const saveable = items.filter(
            (item) => item.croppedBlob && !item.saved && !item.saving
        );
        if (!saveable.length) return;

        saveable.forEach((item) => {
            item.saving = true;
            updateImageItem(item);
        });
        saveSelectedButton.disabled = true;

        try {
            const response = await fetch("/api/crops/save", {
                method: "POST",
                body: createCropUploadForm(saveable)
            });
            const result = await response.json();
            if (!response.ok) {
                throw new Error(result.detail || "Could not save the selected crops.");
            }
            if (!Array.isArray(result.cards) || result.cards.length !== saveable.length) {
                throw new Error("The save response did not match the selected crops.");
            }

            saveable.forEach((item, index) => {
                item.saved = true;
                item.cardId = result.cards[index].id;
                item.saving = false;
                item.stateText = "Saved to your collection";
                updateImageItem(item);
            });
            if (activeItem && saveable.includes(activeItem)) {
                applyActiveItemLock();
            }
            setBatchStatus(`Saved ${saveable.length} crop(s) to your collection.`, "success");
        } catch (error) {
            saveable.forEach((item) => {
                item.saving = false;
                updateImageItem(item);
            });
            setBatchStatus(error.message, "danger");
        }
    }

    async function downloadSelectedCrops() {
        if (editorOpen) captureActiveItemState();
        const selected = imageItems.filter(
            (item) => item.selected && item.croppedBlob
        );
        if (!selected.length) return;
        if (selected.length === 1) {
            downloadBlob(selected[0].croppedBlob, `${imageBaseName(selected[0])}.jpg`);
            return;
        }

        try {
            const response = await fetch("/api/crops/download", {
                method: "POST",
                body: createCropUploadForm(selected)
            });
            if (!response.ok) {
                const result = await response.json();
                throw new Error(result.detail || "Could not download the selected crops.");
            }
            downloadBlob(await response.blob(), "cropped-cards.zip");
        } catch (error) {
            setBatchStatus(error.message, "danger");
        }
    }

    function applyActiveItemLock() {
        if (!activeItem) return;
        const locked = activeItem.saved;
        confirmButton.disabled = locked || !detectedQuad;
        adjustCornersButton.disabled = locked;
        scanAgainButton.disabled = locked;
        rotationInput.disabled = locked;
        rotationSlider.disabled = locked;
        overlayCanvas.classList.toggle(
            "adjustable",
            manualAdjustmentActive && !locked
        );
    }

    function renderStoredCrop(blob) {
        previewOptions.replaceChildren();
        const option = document.createElement("div");
        option.className = "crop-option selected";
        const canvas = document.createElement("canvas");
        canvas.width = 500;
        canvas.height = 700;
        canvas.className = "crop-preview-canvas";
        const label = document.createElement("div");
        label.className = "crop-option-label";
        label.textContent = "Cropped card";
        option.append(canvas, label);
        previewOptions.appendChild(option);

        const image = new Image();
        const url = URL.createObjectURL(blob);
        image.onload = function () {
            canvas.width = image.naturalWidth;
            canvas.height = image.naturalHeight;
            canvas.getContext("2d").drawImage(image, 0, 0);
            URL.revokeObjectURL(url);
        };
        image.onerror = function () {
            URL.revokeObjectURL(url);
            showStatus("Unable to display the saved crop preview.", "danger");
        };
        image.src = url;
    }

    function restoreActiveItemState(item) {
        rotationDegrees = item.rotationDegrees;
        rotationInput.value = String(rotationDegrees);
        rotationSlider.value = String(rotationDegrees);
        detectedCandidates = item.detectedCandidates.map((quad) =>
            quad.map((point) => ({ ...point }))
        );
        selectedCandidateIndex = Math.min(
            item.selectedCandidateIndex,
            Math.max(0, detectedCandidates.length - 1)
        );
        detectedQuad = detectedCandidates[selectedCandidateIndex]
            || (item.detectedQuad
                ? item.detectedQuad.map((point) => ({ ...point }))
                : null);
        croppedBlob = item.croppedBlob;
        manualToolsVisible = item.manualToolsVisible;
        manualAdjustmentActive = item.manualAdjustmentActive && !!detectedQuad;

        restoreGuidedDetectionState(item);
        rotationControl.classList.toggle("hidden", !manualToolsVisible);
        cropPreviewPanel.classList.toggle(
            "hidden",
            !manualToolsVisible && !croppedBlob
        );
        previewOptions.classList.toggle(
            "hidden",
            !manualToolsVisible && !croppedBlob
        );
        detectedActions.classList.remove("hidden");
        adjustCornersButton.textContent = manualAdjustmentActive
            ? "Finish adjustment"
            : "Manual adjustment";
        overlayCanvas.classList.toggle("adjustable", manualAdjustmentActive);
        confirmButton.disabled = !detectedQuad;

        if (manualToolsVisible && detectedCandidates.length) {
            renderCandidatePreviews(detectedCandidates);
            selectedCandidateIndex = Math.min(
                item.selectedCandidateIndex,
                detectedCandidates.length - 1
            );
            selectCandidate(selectedCandidateIndex);
        } else if (croppedBlob) {
            renderStoredCrop(croppedBlob);
        } else {
            clearPreview();
        }

        if (manualAdjustmentActive) {
            drawManualQuad();
        } else if (detectedCandidates.length) {
            drawDetectedCandidates(detectedCandidates);
        } else {
            clearOverlay();
        }

        showStatus(
            item.editorMessage || "Select Manual adjustment to set the crop corners.",
            item.editorStatusType || "info"
        );
        applyActiveItemLock();
    }

    function applyAutomaticDetectionToActiveEditor(item) {
        if (
            activeItem !== item ||
            !editorOpen ||
            item.manualEdited ||
            item.cropMode === "manual" ||
            item.cropMode === "none" ||
            !item.detectedCandidates.length
        ) {
            return;
        }

        detectedCandidates = item.detectedCandidates.map((quad) =>
            quad.map((point) => ({ ...point }))
        );
        selectedCandidateIndex = Math.min(
            item.selectedCandidateIndex,
            detectedCandidates.length - 1
        );
        detectedQuad = detectedCandidates[selectedCandidateIndex];
        manualToolsVisible = true;
        manualAdjustmentActive = true;
        renderCandidatePreviews(detectedCandidates);
        selectedCandidateIndex = Math.min(
            item.selectedCandidateIndex,
            detectedCandidates.length - 1
        );
        detectedQuad = detectedCandidates[selectedCandidateIndex];
        rotationControl.classList.remove("hidden");
        cropPreviewPanel.classList.remove("hidden");
        previewOptions.classList.remove("hidden");
        adjustCornersButton.textContent = "Finish adjustment";
        confirmButton.disabled = false;
        overlayCanvas.classList.add("adjustable");
        drawManualQuad();
        showStatus("Card outline detected. Adjust the corners if needed.", "success");
        if (editorOpen) captureActiveItemState();
    }

    function activateImageItem(item, scrollToEditor = false) {
        if (activeItem === item) {
            if (!editorOpen) {
                item.elements.editorMount.classList.remove("hidden");
                item.elements.editorMount.appendChild(editorPanel);
                editorPanel.classList.remove("hidden");
                editorOpen = true;
                if (sourceImage && sourceImage.complete && sourceImage.naturalWidth) {
                    restoreActiveItemState(item);
                }
            }
            if (
                !manualAdjustmentActive &&
                sourceImage &&
                sourceImage.complete &&
                sourceImage.naturalWidth
            ) {
                toggleCornerAdjustment();
            }
            updateImageItem(item);
            editorPanel.scrollIntoView({ behavior: "smooth", block: "start" });
            return;
        }

        if (editorOpen) captureActiveItemState();
        if (activeItem) {
            activeItem.elements.editorMount.classList.add("hidden");
        }
        editorOpen = false;
        detectionRequestId += 1;
        activeItem = item;
        sourceImage = null;
        baseImageWidth = 0;
        baseImageHeight = 0;
        rotationDegrees = 0;
        detectedQuad = null;
        detectedCandidates = [];
        selectedCandidateIndex = 0;
        croppedBlob = null;
        manualAdjustmentActive = false;
        manualToolsVisible = false;
        guidedDetectionOpen = false;
        guidedDetectionPanel.classList.add("hidden");
        guidedDetectionButton.textContent = "Guided detection";
        dragState = null;

        item.elements.editorMount.classList.remove("hidden");
        item.elements.editorMount.appendChild(editorPanel);
        editorPanel.classList.remove("hidden");
        editorOpen = true;
        stage.classList.add("hidden");
        rotationControl.classList.add("hidden");
        cropPreviewPanel.classList.add("hidden");
        previewOptions.classList.add("hidden");
        detectedActions.classList.add("hidden");
        clearOverlay();
        clearPreview();
        imageItems.forEach(updateImageItem);

        showStatus(`Loading ${item.file.name}...`, "info");
        sourceImage = new Image();
        sourceImage.onload = function () {
            if (activeItem !== item) return;
            const scale = Math.min(
                1,
                900 / Math.max(sourceImage.naturalWidth, sourceImage.naturalHeight)
            );
            baseImageWidth = Math.round(sourceImage.naturalWidth * scale);
            baseImageHeight = Math.round(sourceImage.naturalHeight * scale);
            rotationDegrees = item.rotationDegrees;
            rotationInput.value = String(rotationDegrees);
            rotationSlider.value = String(rotationDegrees);
            renderRotatedImage();
            stage.classList.remove("hidden");
            restoreActiveItemState(item);
            if (!manualAdjustmentActive) toggleCornerAdjustment();
        };
        sourceImage.onerror = function () {
            if (activeItem !== item) return;
            item.stateText = "Could not load image";
            item.detectionStatus = "not-detected";
            item.processed = true;
            updateImageItem(item);
            showStatus("Could not load this image. Choose a valid image file.", "danger");
        };
        sourceImage.src = item.sourceUrl;
        if (scrollToEditor) {
            editorPanel.scrollIntoView({ behavior: "smooth", block: "start" });
        }
    }

    function closeActiveEditor() {
        if (!activeItem || !editorOpen) return;
        captureActiveItemState();
        clearPreview();
        editorOpen = false;
        editorPanel.classList.add("hidden");
        activeItem.elements.editorMount.classList.add("hidden");
        updateImageItem(activeItem);
    }

    function cancelItemCrop(item) {
        if (item.saved) return;

        item.cropMode = "none";
        item.croppedBlob = null;
        item.manualEdited = false;
        item.rotationDegrees = 0;
        item.detectedQuad = item.autoDetectedQuad
            ? item.autoDetectedQuad.map((point) => ({ ...point }))
            : null;
        item.detectedCandidates = item.autoDetectedCandidates.map((candidate) =>
            candidate.map((point) => ({ ...point }))
        );
        item.selectedCandidateIndex = 0;
        item.manualToolsVisible = false;
        item.manualAdjustmentActive = false;
        item.stateText = "Crop cancelled";
        item.editorMessage = "Crop cancelled. Choose Edit crop to start again.";
        item.editorStatusType = "info";

        if (item === activeItem && editorOpen) {
            rotationDegrees = 0;
            rotationInput.value = "0";
            rotationSlider.value = "0";
            detectedQuad = item.detectedQuad;
            detectedCandidates = item.detectedCandidates.map((candidate) =>
                candidate.map((point) => ({ ...point }))
            );
            selectedCandidateIndex = 0;
            croppedBlob = null;
            manualToolsVisible = false;
            manualAdjustmentActive = false;
            dragState = null;
            if (sourceImage && sourceImage.complete && sourceImage.naturalWidth) {
                renderRotatedImage();
            }
            closeActiveEditor();
            return;
        }

        updateImageItem(item);
    }

    function showStatus(message, type) {
        status.textContent = message;
        status.className = `alert alert-${type}`;
        if (activeItem) {
            activeItem.editorMessage = message;
            activeItem.editorStatusType = type;
        }
    }

    function distance(a, b) {
        return Math.hypot(a.x - b.x, a.y - b.y);
    }

    function rotatedCanvasSize(degrees) {
        const radians = degrees * Math.PI / 180;
        const cosine = Math.abs(Math.cos(radians));
        const sine = Math.abs(Math.sin(radians));
        return {
            width: Math.ceil(baseImageWidth * cosine + baseImageHeight * sine),
            height: Math.ceil(baseImageWidth * sine + baseImageHeight * cosine)
        };
    }

    function rotateQuad(points, degrees, oldWidth, oldHeight, newWidth, newHeight) {
        const radians = degrees * Math.PI / 180;
        const cosine = Math.cos(radians);
        const sine = Math.sin(radians);

        return points.map((point) => {
            const x = point.x - oldWidth / 2;
            const y = point.y - oldHeight / 2;
            return {
                x: newWidth / 2 + x * cosine - y * sine,
                y: newHeight / 2 + x * sine + y * cosine
            };
        });
    }

    function renderRotatedImage() {
        const radians = rotationDegrees * Math.PI / 180;
        const { width, height } = rotatedCanvasSize(rotationDegrees);

        sourceCanvas.width = width;
        sourceCanvas.height = height;
        overlayCanvas.width = width;
        overlayCanvas.height = height;

        const context = sourceCanvas.getContext("2d", { willReadFrequently: true });
        context.clearRect(0, 0, width, height);
        context.save();
        context.translate(width / 2, height / 2);
        context.rotate(radians);
        context.drawImage(
            sourceImage,
            -baseImageWidth / 2,
            -baseImageHeight / 2,
            baseImageWidth,
            baseImageHeight
        );
        context.restore();
        clearOverlay();
    }

    function orderQuad(points) {
        const verticalOrder = points.slice().sort((a, b) => a.y - b.y);
        const top = verticalOrder.slice(0, 2).sort((a, b) => a.x - b.x);
        const bottom = verticalOrder.slice(2).sort((a, b) => a.x - b.x);

        return [
            top[0],
            top[1],
            bottom[1],
            bottom[0]
        ];
    }

    function quadAspectRatio(points) {
        const top = distance(points[0], points[1]);
        const right = distance(points[1], points[2]);
        const bottom = distance(points[2], points[3]);
        const left = distance(points[3], points[0]);
        const width = (top + bottom) / 2;
        const height = (left + right) / 2;
        return width / height;
    }

    function clearOverlay() {
        if (borderAnimationFrame) {
            cancelAnimationFrame(borderAnimationFrame);
            borderAnimationFrame = null;
        }
        overlayCanvas.getContext("2d").clearRect(
            0,
            0,
            overlayCanvas.width,
            overlayCanvas.height
        );
    }

    function drawDetectedLines(points, colorIndex = 0) {
        clearOverlay();
        const context = overlayCanvas.getContext("2d");
        const scaleX = overlayCanvas.width / sourceCanvas.width;
        const scaleY = overlayCanvas.height / sourceCanvas.height;

        context.save();
        context.scale(scaleX, scaleY);
        context.beginPath();
        context.moveTo(points[0].x, points[0].y);
        for (let i = 1; i < points.length; i++) {
            context.lineTo(points[i].x, points[i].y);
        }
        context.closePath();
        context.strokeStyle = borderColors[colorIndex % borderColors.length];
        context.lineWidth = 5;
        context.shadowColor = "rgba(0, 0, 0, 0.75)";
        context.shadowBlur = 3;
        context.stroke();
        context.restore();
    }

    function createDefaultQuad(
        canvasWidth = sourceCanvas.width,
        canvasHeight = sourceCanvas.height
    ) {
        const aspect = 63.5 / 88.9;
        const height = Math.min(
            canvasHeight * 0.8,
            canvasWidth * 0.8 / aspect
        );
        const width = height * aspect;
        const left = (canvasWidth - width) / 2;
        const top = (canvasHeight - height) / 2;

        return [
            { x: left, y: top },
            { x: left + width, y: top },
            { x: left + width, y: top + height },
            { x: left, y: top + height }
        ];
    }

    function selectedQuad() {
        return detectedCandidates[selectedCandidateIndex];
    }

    function isValidQuad(points) {
        let direction = 0;
        let area = 0;

        for (let index = 0; index < points.length; index++) {
            const current = points[index];
            const next = points[(index + 1) % points.length];
            const afterNext = points[(index + 2) % points.length];
            const cross = (next.x - current.x) * (afterNext.y - next.y)
                - (next.y - current.y) * (afterNext.x - next.x);

            if (Math.abs(cross) < 0.5) return false;
            if (direction && Math.sign(cross) !== direction) return false;
            direction = Math.sign(cross);
            area += current.x * next.y - next.x * current.y;
        }

        return Math.abs(area) / 2 > sourceCanvas.width * sourceCanvas.height * 0.001;
    }

    function pointInQuad(point, quad) {
        let inside = false;
        for (let index = 0, previous = quad.length - 1; index < quad.length; previous = index++) {
            const currentPoint = quad[index];
            const previousPoint = quad[previous];
            const intersects = (
                currentPoint.y > point.y
            ) !== (
                previousPoint.y > point.y
            ) && point.x < (
                (previousPoint.x - currentPoint.x)
                * (point.y - currentPoint.y)
                / (previousPoint.y - currentPoint.y)
                + currentPoint.x
            );
            if (intersects) inside = !inside;
        }
        return inside;
    }

    function pointerCanvasPoint(event) {
        const bounds = overlayCanvas.getBoundingClientRect();
        return {
            x: (event.clientX - bounds.left) * overlayCanvas.width / bounds.width,
            y: (event.clientY - bounds.top) * overlayCanvas.height / bounds.height
        };
    }

    function drawManualQuad() {
        const quad = selectedQuad();
        if (!quad) return;

        clearOverlay();
        const context = overlayCanvas.getContext("2d");
        const bounds = overlayCanvas.getBoundingClientRect();
        const scale = overlayCanvas.width / bounds.width;
        const radius = 9 * scale;

        context.beginPath();
        context.moveTo(quad[0].x, quad[0].y);
        for (let index = 1; index < quad.length; index++) {
            context.lineTo(quad[index].x, quad[index].y);
        }
        context.closePath();
        context.fillStyle = "rgba(49, 87, 213, 0.12)";
        context.fill();
        context.strokeStyle = "#35d07f";
        context.lineWidth = 3 * scale;
        context.stroke();

        quad.forEach((point, index) => {
            context.beginPath();
            context.arc(point.x, point.y, radius, 0, Math.PI * 2);
            context.fillStyle = "#ffffff";
            context.fill();
            context.strokeStyle = borderColors[index % borderColors.length];
            context.lineWidth = 3 * scale;
            context.stroke();
        });
    }

    function toggleCornerAdjustment() {
        if (!manualAdjustmentActive && !detectedCandidates.length) {
            detectedCandidates = [createDefaultQuad()];
            selectedCandidateIndex = 0;
            detectedQuad = detectedCandidates[0];
            confirmButton.disabled = false;
        }

        manualAdjustmentActive = !manualAdjustmentActive;
        dragState = null;
        manualToolsVisible = true;
        rotationControl.classList.remove("hidden");
        cropPreviewPanel.classList.remove("hidden");
        previewOptions.classList.remove("hidden");
        overlayCanvas.classList.toggle("adjustable", manualAdjustmentActive);

        if (manualAdjustmentActive) {
            const optionCount = previewOptions.querySelectorAll(".crop-option").length;
            if (optionCount !== detectedCandidates.length) {
                const previousIndex = selectedCandidateIndex;
                renderCandidatePreviews(detectedCandidates);
                selectedCandidateIndex = Math.min(
                    previousIndex,
                    detectedCandidates.length - 1
                );
                detectedQuad = detectedCandidates[selectedCandidateIndex];
                selectCandidate(selectedCandidateIndex);
            }
            croppedBlob = null;
            if (activeItem) {
                activeItem.croppedBlob = null;
                activeItem.stateText = "Crop changed; confirm again";
                updateImageItem(activeItem);
            }
            adjustCornersButton.textContent = "Finish adjustment";
            showStatus("Drag the four handles to the card corners. Drag inside the outline to move it.", "info");
            drawManualQuad();
            return;
        }

        adjustCornersButton.textContent = "Manual adjustment";
        drawDetectedLines(selectedQuad());
        showStatus("Review the outline, then confirm the crop.", "info");
    }

    overlayCanvas.addEventListener("pointerdown", function (event) {
        if (!manualAdjustmentActive) return;
        const quad = selectedQuad();
        if (!quad) return;

        const point = pointerCanvasPoint(event);
        const bounds = overlayCanvas.getBoundingClientRect();
        const hitRadius = 14 * overlayCanvas.width / bounds.width;
        const cornerIndex = quad.findIndex((corner) => distance(corner, point) <= hitRadius);

        if (cornerIndex >= 0) {
            dragState = { type: "corner", cornerIndex: cornerIndex };
        } else if (pointInQuad(point, quad)) {
            dragState = {
                type: "move",
                start: point,
                originalQuad: quad.map((corner) => ({ ...corner }))
            };
        } else {
            return;
        }

        overlayCanvas.setPointerCapture(event.pointerId);
        if (activeItem) activeItem.manualEdited = true;
        event.preventDefault();
    });

    overlayCanvas.addEventListener("pointermove", function (event) {
        if (!manualAdjustmentActive || !dragState) return;

        const point = pointerCanvasPoint(event);
        const quad = selectedQuad().map((corner) => ({ ...corner }));

        if (dragState.type === "corner") {
            quad[dragState.cornerIndex] = {
                x: Math.max(0, Math.min(sourceCanvas.width, point.x)),
                y: Math.max(0, Math.min(sourceCanvas.height, point.y))
            };
        } else {
            const deltaX = point.x - dragState.start.x;
            const deltaY = point.y - dragState.start.y;
            const minX = Math.min(...dragState.originalQuad.map((corner) => corner.x));
            const maxX = Math.max(...dragState.originalQuad.map((corner) => corner.x));
            const minY = Math.min(...dragState.originalQuad.map((corner) => corner.y));
            const maxY = Math.max(...dragState.originalQuad.map((corner) => corner.y));
            const boundedX = Math.max(-minX, Math.min(sourceCanvas.width - maxX, deltaX));
            const boundedY = Math.max(-minY, Math.min(sourceCanvas.height - maxY, deltaY));
            dragState.originalQuad.forEach((corner, index) => {
                quad[index] = { x: corner.x + boundedX, y: corner.y + boundedY };
            });
        }

        if (isValidQuad(quad)) {
            detectedCandidates[selectedCandidateIndex] = quad;
            detectedQuad = quad;
            drawManualQuad();
        }
    });

    function endCornerDrag() {
        dragState = null;
    }

    overlayCanvas.addEventListener("pointerup", endCornerDrag);
    overlayCanvas.addEventListener("pointercancel", endCornerDrag);

    function drawDetectedCandidates(candidates) {
        if (borderAnimationFrame) {
            cancelAnimationFrame(borderAnimationFrame);
        }

        function animate(timestamp) {
            const context = overlayCanvas.getContext("2d");
            const scaleX = overlayCanvas.width / sourceCanvas.width;
            const scaleY = overlayCanvas.height / sourceCanvas.height;
            context.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);
            context.save();
            context.scale(scaleX, scaleY);

            candidates.forEach((points, index) => {
                const selected = index === selectedCandidateIndex;
                const pulse = 0.55 + 0.45 * (
                    0.5 + 0.5 * Math.sin(timestamp / 220 + index * 1.7)
                );
                context.save();
                context.beginPath();
                context.moveTo(points[0].x, points[0].y);
                for (let i = 1; i < points.length; i++) {
                    context.lineTo(points[i].x, points[i].y);
                }
                context.closePath();
                context.globalAlpha = selected ? 1 : pulse;
                context.strokeStyle = borderColors[index % borderColors.length];
                context.lineWidth = selected ? 6 : 4;
                context.shadowColor = borderColors[index % borderColors.length];
                context.shadowBlur = selected ? 8 : 5;
                context.stroke();
                context.restore();
            });

            context.restore();
            borderAnimationFrame = requestAnimationFrame(animate);
        }

        borderAnimationFrame = requestAnimationFrame(animate);
    }

    function clearPreview() {
        candidatePreviewRunId += 1;
        previewOptions.replaceChildren();
    }

    function refreshCandidatePreviews() {
        const previousIndex = selectedCandidateIndex;
        clearPreview();
        if (!manualToolsVisible || !detectedCandidates.length) return;

        cropPreviewPanel.classList.remove("hidden");
        previewOptions.classList.remove("hidden");
        renderCandidatePreviews(detectedCandidates);
        selectedCandidateIndex = Math.min(
            previousIndex,
            detectedCandidates.length - 1
        );
        detectedQuad = detectedCandidates[selectedCandidateIndex];
        selectCandidate(selectedCandidateIndex);
        if (manualAdjustmentActive) {
            drawManualQuad();
        }
    }

    function createDetectionWorker() {
        const workerSource = `
            importScripts("https://docs.opencv.org/4.10.0/opencv.js");

            let cvReady = false;
            self.cv = self.cv || {};

            function distance(a, b) {
                return Math.hypot(a.x - b.x, a.y - b.y);
            }

            function orderQuad(points) {
                const verticalOrder = points.slice().sort((a, b) => a.y - b.y);
                const top = verticalOrder.slice(0, 2).sort((a, b) => a.x - b.x);
                const bottom = verticalOrder.slice(2).sort((a, b) => a.x - b.x);
                return [top[0], top[1], bottom[1], bottom[0]];
            }

            function quadAspectRatio(points) {
                const top = distance(points[0], points[1]);
                const right = distance(points[1], points[2]);
                const bottom = distance(points[2], points[3]);
                const left = distance(points[3], points[0]);
                return ((top + bottom) / 2) / ((left + right) / 2);
            }

            function expandQuad(points, factor) {
                const center = points.reduce((value, point) => ({
                    x: value.x + point.x / points.length,
                    y: value.y + point.y / points.length
                }), { x: 0, y: 0 });
                return points.map((point) => ({
                    x: center.x + (point.x - center.x) * factor,
                    y: center.y + (point.y - center.y) * factor
                }));
            }

            function quadsNear(points, centerQuad) {
                const center = centerQuad.reduce((value, point) => ({
                    x: value.x + point.x / centerQuad.length,
                    y: value.y + point.y / centerQuad.length
                }), { x: 0, y: 0 });
                return points.every((point) =>
                    Math.abs(point.x - center.x) <=
                        distance(centerQuad[0], centerQuad[1]) * 0.18 &&
                    Math.abs(point.y - center.y) <=
                        distance(centerQuad[0], centerQuad[3]) * 0.18
                );
            }

            self.onmessage = async function (event) {
                try {
                    if (!cvReady) {
                        await new Promise((resolve, reject) => {
                            if (self.cv.Mat) {
                                cvReady = true;
                                resolve();
                                return;
                            }
                            self.cv.onRuntimeInitialized = function () {
                                cvReady = true;
                                resolve();
                            };
                            setTimeout(function () {
                                if (!cvReady) reject(new Error("OpenCV did not initialize"));
                            }, 15000);
                        });
                    }

                    const cv = self.cv;
                    const input = event.data;
                    const mat = cv.matFromImageData(input.imageData);

                    if (input.action === "crop") {
                        const points = input.quad;
                        const outputWidth = 500;
                        const outputHeight = 700;
                        const sourcePoints = cv.matFromArray(4, 1, cv.CV_32FC2, [
                            points[0].x, points[0].y,
                            points[1].x, points[1].y,
                            points[2].x, points[2].y,
                            points[3].x, points[3].y
                        ]);
                        const destinationPoints = cv.matFromArray(4, 1, cv.CV_32FC2, [
                            0, 0,
                            outputWidth - 1, 0,
                            outputWidth - 1, outputHeight - 1,
                            0, outputHeight - 1
                        ]);
                        const transform = cv.getPerspectiveTransform(
                            sourcePoints,
                            destinationPoints
                        );
                        const warped = new cv.Mat();
                        cv.warpPerspective(
                            mat,
                            warped,
                            transform,
                            new cv.Size(outputWidth, outputHeight),
                            cv.INTER_CUBIC,
                            cv.BORDER_REPLICATE,
                            new cv.Scalar(0, 0, 0, 0)
                        );
                        const pixels = new Uint8ClampedArray(warped.data);
                        const transferBuffer = pixels.buffer;

                        sourcePoints.delete();
                        destinationPoints.delete();
                        transform.delete();
                        warped.delete();
                        mat.delete();

                        self.postMessage({
                            type: "cropped",
                            width: outputWidth,
                            height: outputHeight,
                            pixels: transferBuffer
                        }, [transferBuffer]);
                        return;
                    }

                    const resized = new cv.Mat();
                    const scale = Math.min(1, 640 / Math.max(mat.cols, mat.rows));

                    cv.resize(
                        mat,
                        resized,
                        new cv.Size(
                            Math.round(mat.cols * scale),
                            Math.round(mat.rows * scale)
                        ),
                        0,
                        0,
                        cv.INTER_AREA
                    );

                    const gray = new cv.Mat();
                    const blurred = new cv.Mat();
                    const edges = new cv.Mat();
                    const edgesWide = new cv.Mat();
                    cv.cvtColor(resized, gray, cv.COLOR_RGBA2GRAY);
                    cv.GaussianBlur(gray, blurred, new cv.Size(5, 5), 0, 0, cv.BORDER_DEFAULT);
                    cv.Canny(blurred, edges, 30, 90);
                    cv.Canny(blurred, edgesWide, 70, 180);
                    cv.bitwise_or(edges, edgesWide, edges);

                    const kernel = cv.getStructuringElement(cv.MORPH_RECT, new cv.Size(3, 3));
                    cv.morphologyEx(edges, edges, cv.MORPH_CLOSE, kernel);
                    const targetAspect = 63.5 / 88.9;

                    function findCandidateQuads(edgeMask) {
                        const contours = new cv.MatVector();
                        const hierarchy = new cv.Mat();
                        const contourInput = edgeMask.clone();
                        cv.findContours(
                            contourInput,
                            contours,
                            hierarchy,
                            cv.RETR_LIST,
                            cv.CHAIN_APPROX_SIMPLE
                        );

                        let bestQuad = null;
                        let bestArea = 0;
                        const nearbyQuads = [];
                        const allQuads = [];
                        for (let i = 0; i < contours.size(); i++) {
                            const contour = contours.get(i);
                            const area = cv.contourArea(contour);
                            if (area >= 2500) {
                                const perimeter = cv.arcLength(contour, true);
                                const approximation = new cv.Mat();
                                cv.approxPolyDP(
                                    contour,
                                    approximation,
                                    0.02 * perimeter,
                                    true
                                );

                                if (
                                    approximation.rows === 4 &&
                                    cv.isContourConvex(approximation)
                                ) {
                                    const points = [];
                                    for (let j = 0; j < 4; j++) {
                                        const point = approximation.intPtr(j, 0);
                                        points.push({
                                            x: point[0] / scale,
                                            y: point[1] / scale
                                        });
                                    }

                                    const quad = orderQuad(points);
                                    const ratio = quadAspectRatio(quad);
                                    const ratioError =
                                        Math.abs(ratio - targetAspect) / targetAspect;
                                    if (ratioError <= 0.18 && area > bestArea) {
                                        bestQuad = quad;
                                        bestArea = area;
                                    }
                                    if (ratioError <= 0.12) {
                                        nearbyQuads.push({ quad: quad, area: area });
                                    }
                                    allQuads.push({ quad: quad, area: area });
                                }
                                approximation.delete();
                            }
                            contour.delete();
                        }

                        contourInput.delete();
                        contours.delete();
                        hierarchy.delete();
                        return {
                            bestQuad: bestQuad,
                            bestArea: bestArea,
                            nearbyQuads: nearbyQuads,
                            allQuads: allQuads
                        };
                    }

                    const baselineResult = findCandidateQuads(edges);
                    let detectionResult = baselineResult;
                    let claheGray = null;
                    let enhancedMask = null;
                    let clahePixels = null;
                    let maskPixels = null;
                    const guided = input.action === "guided-detect";
                    const settings = input.settings || {};
                    if (guided || !baselineResult.bestQuad) {
                        const clipLimit = Math.max(
                            2,
                            Math.min(4, Number(settings.clipLimit) || 2)
                        );
                        const blockSizeValue = Math.max(
                            3,
                            Math.min(31, Number(settings.blockSize) || 11)
                        );
                        const blockSize = blockSizeValue % 2
                            ? blockSizeValue
                            : blockSizeValue + 1;
                        const requestedThresholdC = Number(settings.thresholdC);
                        const thresholdC = Math.max(
                            -4,
                            Math.min(
                                8,
                                Number.isFinite(requestedThresholdC)
                                    ? requestedThresholdC
                                    : 2
                            )
                        );
                        const morphologySizeValue = Math.max(
                            3,
                            Math.min(15, Number(settings.morphologySize) || 3)
                        );
                        const morphologySize = morphologySizeValue % 2
                            ? morphologySizeValue
                            : morphologySizeValue + 1;
                        const borderType = settings.borderType === "curved"
                            ? "curved"
                            : "straight";
                        const direction = ["horizontal", "vertical"].includes(
                            settings.direction
                        )
                            ? settings.direction
                            : "any";
                        const lighting = settings.lighting === "even" ? "even" : "uneven";

                        claheGray = new cv.Mat();
                        const clahe = cv.createCLAHE(
                            clipLimit,
                            new cv.Size(8, 8)
                        );
                        clahe.apply(gray, claheGray);
                        clahe.delete();
                        const analysisGray = lighting === "uneven" ? claheGray : gray;
                        const adaptive = new cv.Mat();
                        cv.adaptiveThreshold(
                            analysisGray,
                            adaptive,
                            255,
                            cv.ADAPTIVE_THRESH_GAUSSIAN_C,
                            cv.THRESH_BINARY_INV,
                            blockSize,
                            thresholdC
                        );

                        let enhancedEdges = adaptive;
                        let sobelX = null;
                        let sobelY = null;
                        let sobelX16 = null;
                        let sobelY16 = null;
                        if (borderType === "straight" && direction !== "any") {
                            sobelX16 = new cv.Mat();
                            sobelY16 = new cv.Mat();
                            sobelX = new cv.Mat();
                            sobelY = new cv.Mat();
                            cv.Sobel(
                                analysisGray,
                                sobelX16,
                                cv.CV_16S,
                                1,
                                0,
                                3,
                                1,
                                0,
                                cv.BORDER_DEFAULT
                            );
                            cv.Sobel(
                                analysisGray,
                                sobelY16,
                                cv.CV_16S,
                                0,
                                1,
                                3,
                                1,
                                0,
                                cv.BORDER_DEFAULT
                            );
                            cv.convertScaleAbs(sobelX16, sobelX);
                            cv.convertScaleAbs(sobelY16, sobelY);
                            const directionalSobel = direction === "horizontal"
                                ? sobelY
                                : sobelX;
                            const combined = new cv.Mat();
                            cv.bitwise_or(adaptive, directionalSobel, combined);
                            enhancedEdges = combined;
                        }

                        const combinedEdges = new cv.Mat();
                        cv.bitwise_or(edges, enhancedEdges, combinedEdges);
                        if (enhancedEdges !== adaptive) enhancedEdges.delete();
                        if (sobelX16) sobelX16.delete();
                        if (sobelY16) sobelY16.delete();
                        if (sobelX) sobelX.delete();
                        if (sobelY) sobelY.delete();
                        adaptive.delete();

                        if (borderType === "straight" && direction !== "any") {
                            const directionalKernel = direction === "horizontal"
                                ? cv.getStructuringElement(
                                    cv.MORPH_RECT,
                                    new cv.Size(15, 1)
                                )
                                : cv.getStructuringElement(
                                    cv.MORPH_RECT,
                                    new cv.Size(1, 15)
                                );
                            cv.dilate(
                                combinedEdges,
                                combinedEdges,
                                directionalKernel
                            );
                            directionalKernel.delete();
                        }
                        const closeKernel = cv.getStructuringElement(
                            cv.MORPH_ELLIPSE,
                            new cv.Size(morphologySize, morphologySize)
                        );
                        enhancedMask = new cv.Mat();
                        cv.morphologyEx(
                            combinedEdges,
                            enhancedMask,
                            cv.MORPH_CLOSE,
                            closeKernel
                        );
                        closeKernel.delete();
                        combinedEdges.delete();
                        const enhancedResult = findCandidateQuads(enhancedMask);
                        if (enhancedResult.bestQuad || !baselineResult.bestQuad) {
                            detectionResult = enhancedResult;
                        }

                        if (guided) {
                            const claheRgba = new cv.Mat();
                            const maskRgba = new cv.Mat();
                            cv.cvtColor(claheGray, claheRgba, cv.COLOR_GRAY2RGBA);
                            cv.cvtColor(enhancedMask, maskRgba, cv.COLOR_GRAY2RGBA);
                            clahePixels = new Uint8ClampedArray(claheRgba.data);
                            maskPixels = new Uint8ClampedArray(maskRgba.data);
                            claheRgba.delete();
                            maskRgba.delete();
                        }
                    }

                    const bestQuad = detectionResult.bestQuad;
                    const bestArea = detectionResult.bestArea;
                    const nearbyQuads = detectionResult.nearbyQuads;
                    const allQuads = detectionResult.allQuads;

                    const candidates = bestQuad ? [bestQuad] : [];
                    const candidateKeys = new Set();

                    function addCandidate(quad) {
                        if (!quad || candidates.length >= 3) return;
                        const validAgainstExisting = candidates.every((candidate) => {
                            if (!candidate) return false;

                            const horizontalGap = mat.cols * 0.02;
                            const verticalGap = mat.rows * 0.02;
                            const sideOffsets = [
                                Math.abs(quad[0].y - candidate[0].y),
                                Math.abs(quad[1].x - candidate[1].x),
                                Math.abs(quad[2].y - candidate[2].y),
                                Math.abs(quad[3].x - candidate[3].x)
                            ];
                            const overlaps = [
                                sideOffsets[0] < horizontalGap,
                                sideOffsets[1] < verticalGap,
                                sideOffsets[2] < horizontalGap,
                                sideOffsets[3] < verticalGap
                            ];
                            const nonOverlappingSides =
                                overlaps.filter((overlapsSide) => !overlapsSide).length;

                            return nonOverlappingSides >= 2;
                        });
                        if (!validAgainstExisting) return;
                        const key = quad.map((point) =>
                            \`\${Math.round(point.x / 8)}:\${Math.round(point.y / 8)}\`
                        ).join("|");
                        if (candidateKeys.has(key)) return;
                        candidateKeys.add(key);
                        candidates.push(quad);
                    }

                    if (bestQuad) {
                        candidateKeys.add(bestQuad.map((point) =>
                            \`\${Math.round(point.x / 8)}:\${Math.round(point.y / 8)}\`
                        ).join("|"));

                        const centerX = mat.cols / 2;
                        const centerY = mat.rows / 2;
                        const centerOutward = allQuads
                            .filter((item) => item.quad)
                            .sort((a, b) => {
                                const aCenter = a.quad.reduce((sum, point) =>
                                    sum + distance(point, { x: centerX, y: centerY }),
                                    0
                                ) / 4;
                                const bCenter = b.quad.reduce((sum, point) =>
                                    sum + distance(point, { x: centerX, y: centerY }),
                                    0
                                ) / 4;
                                return aCenter - bCenter || a.area - b.area;
                            });
                        const randomSeed = {
                            x: Math.round(mat.cols * (0.2 + Math.random() * 0.6)),
                            y: Math.round(mat.rows * (0.2 + Math.random() * 0.6))
                        };
                        const randomStart = allQuads
                            .filter((item) => item.quad)
                            .sort((a, b) => {
                                const aCenter = a.quad.reduce((sum, point) =>
                                    sum + distance(point, randomSeed),
                                    0
                                ) / 4;
                                const bCenter = b.quad.reduce((sum, point) =>
                                    sum + distance(point, randomSeed),
                                    0
                                ) / 4;
                                return aCenter - bCenter;
                            })[0];

                        if (centerOutward[0]) {
                            addCandidate(centerOutward[0].quad);
                        }
                        if (randomStart) {
                            addCandidate(randomStart.quad);
                        }

                        nearbyQuads
                            .filter((item) =>
                                item.area > bestArea * 1.005 &&
                                item.area < bestArea * 1.25
                            )
                            .sort((a, b) => a.area - b.area)
                            .forEach((item) => addCandidate(item.quad));

                        [1.03, 1.06, 1.09].forEach((factor) => {
                            addCandidate(expandQuad(bestQuad, factor));
                        });
                    }

                    const previewWidth = resized.cols;
                    const previewHeight = resized.rows;
                    mat.delete();
                    resized.delete();
                    gray.delete();
                    blurred.delete();
                    edges.delete();
                    edgesWide.delete();
                    kernel.delete();
                    if (claheGray) claheGray.delete();
                    if (enhancedMask) enhancedMask.delete();

                    const response = {
                        quad: bestQuad,
                        candidates: candidates
                    };
                    if (guided) {
                        response.previewWidth = previewWidth;
                        response.previewHeight = previewHeight;
                        response.clahePixels = clahePixels.buffer;
                        response.maskPixels = maskPixels.buffer;
                        self.postMessage(
                            response,
                            [response.clahePixels, response.maskPixels]
                        );
                    } else {
                        self.postMessage(response);
                    }
                } catch (error) {
                    self.postMessage({
                        type: "crop-error",
                        error: error.message
                    });
                }
            };
        `;

        const workerUrl = URL.createObjectURL(
            new Blob([workerSource], { type: "application/javascript" })
        );
        const worker = new Worker(workerUrl);
        URL.revokeObjectURL(workerUrl);
        return worker;
    }

    function selectCandidate(index) {
        const changed = index !== selectedCandidateIndex;
        selectedCandidateIndex = index;
        detectedQuad = detectedCandidates[index] || detectedQuad;
        if (changed && croppedBlob) {
            croppedBlob = null;
            if (activeItem) {
                activeItem.croppedBlob = null;
                activeItem.stateText = "Crop changed; confirm again";
                updateImageItem(activeItem);
            }
        }
        const options = previewOptions.querySelectorAll(".crop-option");
        options.forEach((option, optionIndex) => {
            option.classList.toggle("selected", optionIndex === index);
            option.querySelector("input").checked = optionIndex === index;
        });
        drawDetectedCandidates(detectedCandidates);
    }

    function renderCandidatePreviews(candidates) {
        detectedCandidates = candidates;
        selectedCandidateIndex = 0;
        previewOptions.replaceChildren();

        const canvases = candidates.map((quad, index) => {
            const option = document.createElement("div");
            option.className = "crop-option";
            if (index === 0) {
                option.classList.add("selected");
            }

            const canvas = document.createElement("canvas");
            canvas.className = "crop-preview-canvas";

            const label = document.createElement("label");
            label.className = "crop-option-label";
            const radio = document.createElement("input");
            radio.type = "radio";
            radio.name = "cropOption";
            radio.checked = index === 0;
            const colorBall = document.createElement("span");
            colorBall.className = "border-color-ball";
            colorBall.style.backgroundColor =
                borderColors[index % borderColors.length];
            colorBall.style.color =
                borderColors[index % borderColors.length];
            label.append(
                radio,
                colorBall,
                document.createTextNode(`Crop ${index + 1}`)
            );

            option.append(canvas, label);
            option.addEventListener("click", function () {
                if (activeItem) activeItem.manualEdited = true;
                selectCandidate(index);
            });
            previewOptions.appendChild(option);
            return canvas;
        });

        const runId = ++candidatePreviewRunId;
        if (!canvases.length) return;
        candidatePreviewQueue = candidatePreviewQueue.then(async () => {
            if (runId !== candidatePreviewRunId) return;
            let worker = null;
            try {
                worker = createDetectionWorker();
                const context = sourceCanvas.getContext("2d", {
                    willReadFrequently: true
                });
                if (!context) {
                    throw new Error("Unable to read the source image for crop previews.");
                }
                const imageData = context.getImageData(
                    0,
                    0,
                    sourceCanvas.width,
                    sourceCanvas.height
                );
                for (let index = 0; index < candidates.length; index += 1) {
                    if (runId !== candidatePreviewRunId) return;
                    const candidateImageData = new ImageData(
                        new Uint8ClampedArray(imageData.data),
                        imageData.width,
                        imageData.height
                    );
                    const crop = await cropImageDataWithWorker(
                        worker,
                        candidateImageData,
                        candidates[index]
                    );
                    if (runId !== candidatePreviewRunId) return;
                    canvases[index].width = crop.width;
                    canvases[index].height = crop.height;
                    canvases[index].getContext("2d").drawImage(crop, 0, 0);
                }
            } catch (error) {
                if (runId === candidatePreviewRunId) {
                    console.error(error);
                    showStatus("Unable to create crop previews.", "danger");
                }
            } finally {
                if (worker) worker.terminate();
            }
        });
    }

    function detectCard() {
        if (!sourceImage) {
            return;
        }

        const requestId = ++detectionRequestId;
        manualAdjustmentActive = false;
        dragState = null;
        overlayCanvas.classList.remove("adjustable");
        detectedQuad = null;
        detectedCandidates = [];
        selectedCandidateIndex = 0;
        croppedBlob = null;
        if (activeItem) {
            activeItem.autoDetectedQuad = null;
            activeItem.autoDetectedCandidates = [];
            activeItem.processed = false;
            activeItem.croppedBlob = null;
            activeItem.stateText = "Scanning";
            activeItem.detectionStatus = "scanning";
            updateImageItem(activeItem);
        }
        confirmButton.disabled = false;
        adjustCornersButton.disabled = false;
        adjustCornersButton.textContent = "Manual adjustment";
        detectedActions.classList.add("hidden");
        previewOptions.classList.toggle("hidden", !manualToolsVisible);
        cropPreviewPanel.classList.toggle("hidden", !manualToolsVisible);
        clearOverlay();
        clearPreview();
        showStatus("Scanning the image for a card border...", "info");

        const worker = createDetectionWorker();
        const workerTimeout = setTimeout(function () {
            worker.terminate();
            if (requestId !== detectionRequestId) return;
            clearOverlay();
            confirmButton.disabled = true;
            adjustCornersButton.textContent = "Manual adjustment";
            activeItem.processed = true;
            activeItem.stateText = "Manual crop needed";
            activeItem.detectionStatus = "not-detected";
            updateImageItem(activeItem);
            detectedActions.classList.remove("hidden");
            showStatus(
                "Card detection timed out. Select Manual adjustment to set the crop corners.",
                "warning"
            );
        }, 20000);
        worker.onmessage = function (event) {
            clearTimeout(workerTimeout);
            worker.terminate();
            if (requestId !== detectionRequestId) return;
            if (!event.data.quad) {
                activeItem.autoDetectedQuad = null;
                activeItem.autoDetectedCandidates = [];
                clearOverlay();
                confirmButton.disabled = true;
                adjustCornersButton.textContent = "Manual adjustment";
                activeItem.processed = true;
                activeItem.stateText = "Manual crop needed";
                activeItem.detectionStatus = "not-detected";
                updateImageItem(activeItem);
                detectedActions.classList.remove("hidden");
                showStatus("Card not found. Select Manual adjustment to set the crop corners.", "warning");
                return;
            }

            detectedQuad = event.data.quad;
            activeItem.autoDetectedQuad = event.data.quad.map((point) => ({ ...point }));
            activeItem.autoDetectedCandidates = (
                event.data.candidates && event.data.candidates.length
                    ? event.data.candidates
                    : [event.data.quad]
            ).map((candidate) =>
                candidate.map((point) => ({ ...point }))
            );
            confirmButton.disabled = false;
            adjustCornersButton.textContent = "Manual adjustment";
            renderCandidatePreviews(
                event.data.candidates && event.data.candidates.length
                    ? event.data.candidates
                    : [event.data.quad]
            );
            drawDetectedCandidates(detectedCandidates);
            activeItem.processed = true;
            activeItem.stateText = "Ready to crop";
            activeItem.detectionStatus = "detected";
            if (activeItem.cropMode === null) activeItem.cropMode = "auto";
            captureActiveItemState();
            showStatus(
                "Card border found. Confirm the crop or select Manual adjustment for more options.",
                "success"
            );
            detectedActions.classList.remove("hidden");
        };
        worker.onerror = function (event) {
            clearTimeout(workerTimeout);
            worker.terminate();
            if (requestId !== detectionRequestId) return;
            console.error(event);
            clearOverlay();
            confirmButton.disabled = true;
            adjustCornersButton.textContent = "Manual adjustment";
            activeItem.processed = true;
            activeItem.stateText = "Manual crop needed";
            activeItem.detectionStatus = "not-detected";
            updateImageItem(activeItem);
            detectedActions.classList.remove("hidden");
            showStatus("Card detection failed. Select Manual adjustment to set the crop corners.", "warning");
        };

        const context = sourceCanvas.getContext("2d", { willReadFrequently: true });
        const imageData = context.getImageData(
            0,
            0,
            sourceCanvas.width,
            sourceCanvas.height
        );
        worker.postMessage(
            { action: "detect", imageData: imageData },
            [imageData.data.buffer]
        );
    }

    function runGuidedDetection() {
        if (!activeItem || !sourceImage) return;

        const item = activeItem;
        const settings = readGuidedSettings();
        const runId = ++item.guidedRunId;
        if (item.guidedWorker) item.guidedWorker.terminate();
        clearTimeout(item.guidedTimeout);
        item.guidedSettings = settings;
        item.guidedOpen = true;
        item.guidedMessage = "";
        guidedDetectionPanel.classList.remove("hidden");
        guidedDetectionOpen = true;
        guidedFeedback.classList.add("hidden");
        guidedCoordinates.textContent = "";
        guidedDetectionStatus.textContent = "Applying contrast enhancement and detecting contours...";
        runGuidedDetectionButton.disabled = true;

        let worker = null;
        let timeoutId = null;
        let completed = false;
        const finish = function (response, errorMessage = null) {
            if (completed) return;
            completed = true;
            clearTimeout(timeoutId);
            if (item.guidedTimeout === timeoutId) item.guidedTimeout = null;
            if (worker) worker.terminate();
            if (item.guidedWorker === worker) item.guidedWorker = null;
            if (item.guidedRunId !== runId) return;

            if (
                errorMessage ||
                !response ||
                !response.clahePixels ||
                !response.maskPixels ||
                !response.previewWidth ||
                !response.previewHeight ||
                response.clahePixels.byteLength !==
                    response.previewWidth * response.previewHeight * 4 ||
                response.maskPixels.byteLength !==
                    response.previewWidth * response.previewHeight * 4
            ) {
                const message = errorMessage || "Guided detection did not return its previews.";
                item.guidedResult = null;
                item.guidedMessage = message;
                item.detectionStatus = "not-detected";
                updateImageItem(item);
                if (activeItem === item && editorOpen) {
                    runGuidedDetectionButton.disabled = false;
                    guidedDetectionStatus.textContent = message;
                    guidedFeedback.classList.add("hidden");
                }
                return;
            }

            const quad = response.quad || null;
            const candidates = response.candidates && response.candidates.length
                ? response.candidates
                : quad
                    ? [quad]
                    : [];
            item.guidedResult = {
                width: response.previewWidth,
                height: response.previewHeight,
                clahePixels: new Uint8ClampedArray(response.clahePixels),
                maskPixels: new Uint8ClampedArray(response.maskPixels),
                quad: quad
                    ? quad.map((point) => ({ ...point }))
                    : null,
                message: quad
                    ? "The outline was detected. Review the overlay and give feedback if needed."
                    : "No card outline found. Give feedback to adjust the detection settings."
            };
            item.guidedMessage = item.guidedResult.message;
            item.detectionStatus = quad ? "detected" : "not-detected";
            item.processed = true;
            item.stateText = quad ? "Card outline detected" : "Card outline not detected";
            if (quad) {
                item.autoDetectedQuad = quad.map((point) => ({ ...point }));
                item.autoDetectedCandidates = candidates.map((candidate) =>
                    candidate.map((point) => ({ ...point }))
                );
                if (item.cropMode === null) item.cropMode = "auto";
                item.detectedQuad = quad.map((point) => ({ ...point }));
                item.detectedCandidates = candidates.map((candidate) =>
                    candidate.map((point) => ({ ...point }))
                );
                item.selectedCandidateIndex = 0;
                item.manualEdited = false;
            }
            updateImageItem(item);

            if (activeItem !== item || !editorOpen) return;
            runGuidedDetectionButton.disabled = false;
            renderGuidedResult(item);
            if (quad) {
                detectedCandidates = item.detectedCandidates.map((candidate) =>
                    candidate.map((point) => ({ ...point }))
                );
                selectedCandidateIndex = 0;
                detectedQuad = detectedCandidates[0];
                renderCandidatePreviews(detectedCandidates);
                croppedBlob = null;
                item.croppedBlob = null;
                detectedActions.classList.remove("hidden");
                confirmButton.disabled = false;
                if (manualAdjustmentActive) {
                    drawManualQuad();
                } else {
                    drawDetectedCandidates(detectedCandidates);
                }
                showStatus("Guided detection found a card outline.", "success");
            } else {
                showStatus(
                    "No card outline found with these settings. Adjust the image manually or try the feedback options.",
                    "warning"
                );
            }
            captureActiveItemState();
        };

        timeoutId = setTimeout(function () {
            finish(null, "Guided detection timed out. Check your connection and try again.");
        }, 20000);
        item.guidedTimeout = timeoutId;
        try {
            const context = sourceCanvas.getContext("2d", { willReadFrequently: true });
            if (!context) {
                throw new Error("Unable to read the image for guided detection.");
            }
            const imageData = context.getImageData(
                0,
                0,
                sourceCanvas.width,
                sourceCanvas.height
            );
            worker = createDetectionWorker();
            item.guidedWorker = worker;
            worker.onmessage = function (event) {
                if (event.data.error) {
                    console.error(new Error(event.data.error));
                    finish(null, "OpenCV could not process this image.");
                    return;
                }
                finish(event.data);
            };
            worker.onerror = function (event) {
                console.error(event);
                finish(null, "Guided detection failed to run.");
            };
            worker.postMessage(
                { action: "guided-detect", imageData: imageData, settings: settings },
                [imageData.data.buffer]
            );
        } catch (error) {
            console.error(error);
            finish(null, error.message);
        }
    }

    function applyGuidedFeedback(feedback) {
        if (!activeItem) return;
        const settings = readGuidedSettings();
        if (feedback === "missing") {
            const blockSizes = [11, 15, 21, 31];
            settings.thresholdC = Math.max(-4, settings.thresholdC - 1);
            settings.blockSize = blockSizes.find((size) => size > settings.blockSize)
                || settings.blockSize;
            settings.clipLimit = Math.min(4, settings.clipLimit + 0.5);
        } else if (feedback === "noise") {
            settings.thresholdC = Math.min(8, settings.thresholdC + 1);
            settings.clipLimit = Math.max(2, settings.clipLimit - 0.5);
        } else if (feedback === "broken") {
            const kernelSizes = [3, 5, 7, 9, 15];
            settings.morphologySize = kernelSizes.find(
                (size) => size > settings.morphologySize
            ) || settings.morphologySize;
        } else {
            return;
        }

        applyGuidedSettings(settings);
        activeItem.guidedSettings = readGuidedSettings();
        runGuidedDetection();
    }

    function updateRotation(value, deferPreviewRefresh = false) {
        const numericValue = Number(value);
        if (!Number.isFinite(numericValue)) {
            rotationInput.value = String(rotationDegrees);
            return;
        }

        const nextRotation = Math.round(
            Math.max(-180, Math.min(180, numericValue))
        );
        rotationInput.value = String(nextRotation);
        rotationSlider.value = String(nextRotation);
        if (nextRotation === rotationDegrees) return;
        if (activeItem) activeItem.manualEdited = true;

        if (sourceImage) {
            const oldWidth = sourceCanvas.width;
            const oldHeight = sourceCanvas.height;
            const { width, height } = rotatedCanvasSize(nextRotation);
            const rotationDelta = nextRotation - rotationDegrees;
            detectedCandidates = detectedCandidates.map((quad) =>
                rotateQuad(
                    quad,
                    rotationDelta,
                    oldWidth,
                    oldHeight,
                    width,
                    height
                )
            );
            if (detectedCandidates.length) {
                detectedQuad = detectedCandidates[
                    Math.min(selectedCandidateIndex, detectedCandidates.length - 1)
                ];
            } else if (detectedQuad) {
                detectedQuad = rotateQuad(
                    detectedQuad,
                    rotationDelta,
                    oldWidth,
                    oldHeight,
                    width,
                    height
                );
            }
        }

        rotationDegrees = nextRotation;
        if (!sourceImage) return;

        detectionRequestId += 1;
        renderRotatedImage();
        dragState = null;
        croppedBlob = null;
        if (activeItem) {
            activeItem.croppedBlob = null;
            activeItem.stateText = "Crop changed; confirm again";
            updateImageItem(activeItem);
        }
        confirmButton.disabled = !detectedQuad;
        adjustCornersButton.disabled = false;
        detectedActions.classList.remove("hidden");
        if (manualToolsVisible && deferPreviewRefresh) {
            clearPreview();
            cropPreviewPanel.classList.add("hidden");
        } else {
            refreshCandidatePreviews();
        }

        if (manualAdjustmentActive) {
            drawManualQuad();
        } else if (detectedCandidates.length) {
            drawDetectedCandidates(detectedCandidates);
        } else {
            clearOverlay();
        }
        showStatus(
            detectedQuad
                ? "Image rotated. The crop outline follows the image; adjust it if needed."
                : "Image rotated. Select Manual adjustment to set the crop corners.",
            "info"
        );
        captureActiveItemState();
    }

    function confirmCrop() {
        if (!detectedQuad) {
            return;
        }

        const cropItem = activeItem;
        let worker = null;
        let workerTimeout = null;
        if (activeItem) activeItem.manualEdited = true;
        try {
            confirmButton.disabled = true;
            adjustCornersButton.disabled = true;
            activeItem.stateText = "Cropping";
            updateImageItem(activeItem);
            manualAdjustmentActive = false;
            dragState = null;
            overlayCanvas.classList.remove("adjustable");
            adjustCornersButton.textContent = "Manual adjustment";
            drawDetectedLines(selectedQuad());
            showStatus("Preparing the cropped preview...", "info");
            worker = createDetectionWorker();
            workerTimeout = setTimeout(function () {
                worker.terminate();
                if (activeItem !== cropItem) return;
                confirmButton.disabled = false;
                adjustCornersButton.disabled = false;
                activeItem.stateText = "Crop timed out";
                updateImageItem(activeItem);
                showStatus(
                    "Cropping timed out. Check your connection and try again.",
                    "danger"
                );
            }, 20000);
            worker.onmessage = function (event) {
                clearTimeout(workerTimeout);
                worker.terminate();
                if (activeItem !== cropItem) return;
                if (event.data.type === "crop-error") {
                    confirmButton.disabled = false;
                    adjustCornersButton.disabled = false;
                    activeItem.stateText = "Crop failed";
                    updateImageItem(activeItem);
                    showStatus("Unable to crop the detected card.", "danger");
                    return;
                }

                if (event.data.type !== "cropped") {
                    confirmButton.disabled = false;
                    adjustCornersButton.disabled = false;
                    activeItem.stateText = "Crop failed";
                    updateImageItem(activeItem);
                    showStatus("Unable to crop the detected card.", "danger");
                    return;
                }

                let selectedCanvas = previewOptions.querySelectorAll(
                    ".crop-preview-canvas"
                )[selectedCandidateIndex];
                if (!selectedCanvas) {
                    const option = document.createElement("div");
                    option.className = "crop-option selected";
                    selectedCanvas = document.createElement("canvas");
                    selectedCanvas.className = "crop-preview-canvas";
                    const label = document.createElement("div");
                    label.className = "crop-option-label";
                    label.textContent = "Manual crop";
                    option.append(selectedCanvas, label);
                    previewOptions.replaceChildren(option);
                }
                selectedCanvas.width = event.data.width;
                selectedCanvas.height = event.data.height;
                const pixels = new Uint8ClampedArray(event.data.pixels);
                const expectedLength = selectedCanvas.width * selectedCanvas.height * 4;
                if (pixels.length !== expectedLength) {
                    confirmButton.disabled = false;
                    adjustCornersButton.disabled = false;
                    activeItem.stateText = "Crop failed";
                    updateImageItem(activeItem);
                    showStatus("Unable to crop the detected card.", "danger");
                    return;
                }
                selectedCanvas
                    .getContext("2d")
                    .putImageData(
                        new ImageData(pixels, event.data.width, event.data.height),
                        0,
                        0
                    );
                clearOverlay();

                selectedCanvas.toBlob(function (blob) {
                    if (!blob) {
                        confirmButton.disabled = false;
                        adjustCornersButton.disabled = false;
                        activeItem.stateText = "Crop failed";
                        updateImageItem(activeItem);
                        showStatus("Unable to create the cropped image.", "danger");
                        return;
                    }
                    croppedBlob = blob;
                    confirmButton.disabled = false;
                    adjustCornersButton.disabled = false;
                    adjustCornersButton.textContent = "Manual adjustment";
                    detectedActions.classList.remove("hidden");
                    cropPreviewPanel.classList.remove("hidden");
                    previewOptions.classList.remove("hidden");
                    if (!manualToolsVisible) {
                        const selectedOption = selectedCanvas.closest(".crop-option");
                        if (selectedOption) {
                            selectedOption.classList.add("selected");
                            const label = selectedOption.querySelector(".crop-option-label");
                            if (label) {
                                label.replaceChildren(document.createTextNode("Cropped card"));
                            }
                            previewOptions.replaceChildren(selectedOption);
                        }
                    }
                    activeItem.croppedBlob = blob;
                    activeItem.processed = true;
                    activeItem.stateText = "Crop ready";
                    showStatus("Crop ready.", "success");
                    captureActiveItemState();
                }, "image/jpeg", 0.92);
            };
            worker.onerror = function (event) {
                clearTimeout(workerTimeout);
                worker.terminate();
                if (activeItem !== cropItem) return;
                console.error(event);
                confirmButton.disabled = false;
                adjustCornersButton.disabled = false;
                activeItem.stateText = "Crop failed";
                updateImageItem(activeItem);
                showStatus("Unable to crop the detected card.", "danger");
            };

            const context = sourceCanvas.getContext("2d");
            const imageData = context.getImageData(
                0,
                0,
                sourceCanvas.width,
                sourceCanvas.height
            );
            worker.postMessage(
                {
                    action: "crop",
                    imageData: imageData,
                    quad: detectedCandidates[selectedCandidateIndex] || detectedQuad
                },
                [imageData.data.buffer]
            );
        } catch (error) {
            if (workerTimeout) clearTimeout(workerTimeout);
            if (worker) worker.terminate();
            console.error(error);
            confirmButton.disabled = false;
            adjustCornersButton.disabled = false;
            activeItem.stateText = "Crop failed";
            updateImageItem(activeItem);
            showStatus("Unable to crop the detected card.", "danger");
        }
    }

    fileInput.addEventListener("change", function () {
        const files = Array.from(fileInput.files || []);
        fileInput.value = "";
        if (!files.length) return;

        batchStatus.classList.add("hidden");
        files.forEach(createImageItem);
        updateBatchActions();
    });

    closeEditorButton.addEventListener("click", closeActiveEditor);
    guidedDetectionButton.addEventListener("click", function () {
        if (!activeItem || !sourceImage) return;
        guidedDetectionOpen = !guidedDetectionOpen;
        activeItem.guidedSettings = readGuidedSettings();
        activeItem.guidedOpen = guidedDetectionOpen;
        guidedDetectionPanel.classList.toggle("hidden", !guidedDetectionOpen);
        guidedDetectionButton.textContent = guidedDetectionOpen
            ? "Hide guided detection"
            : "Guided detection";
        if (guidedDetectionOpen) {
            guidedImageInfo.textContent =
                `${sourceImage.naturalWidth} x ${sourceImage.naturalHeight} source pixels; ` +
                `${sourceCanvas.width} x ${sourceCanvas.height} working pixels`;
            renderGuidedGrayscalePreview();
            renderGuidedResult(activeItem);
        }
    });
    [
        guidedBorderType,
        guidedDirection,
        guidedLighting,
        guidedClipLimit,
        guidedBlockSize,
        guidedThresholdC,
        guidedMorphologySize
    ].forEach((control) => {
        control.addEventListener("input", function () {
            guidedClipLimitValue.value = Number(guidedClipLimit.value).toFixed(1);
            updateGuidedPathSummary();
            if (activeItem) activeItem.guidedSettings = readGuidedSettings();
        });
        control.addEventListener("change", function () {
            guidedClipLimitValue.value = Number(guidedClipLimit.value).toFixed(1);
            updateGuidedPathSummary();
            if (activeItem) activeItem.guidedSettings = readGuidedSettings();
        });
    });
    runGuidedDetectionButton.addEventListener("click", runGuidedDetection);
    guidedFeedback.querySelectorAll("[data-feedback]").forEach((button) => {
        button.addEventListener("click", function () {
            applyGuidedFeedback(button.dataset.feedback);
        });
    });
    rotationSlider.addEventListener("input", function () {
        updateRotation(rotationSlider.value, true);
    });
    rotationSlider.addEventListener("change", refreshCandidatePreviews);
    rotationInput.addEventListener("change", function () {
        updateRotation(rotationInput.valueAsNumber);
    });
    confirmButton.addEventListener("click", confirmCrop);
    adjustCornersButton.addEventListener("click", toggleCornerAdjustment);
    scanAgainButton.addEventListener("click", detectCard);
    downloadGridButton.addEventListener("click", downloadSelectedGrid);
    downloadSelectedButton.addEventListener("click", downloadSelectedCrops);
    saveSelectedButton.addEventListener("click", function () {
        saveCroppedItems(
            imageItems.filter(
                (item) => item.selected && item.croppedBlob && !item.saved && !item.saving
            )
        );
    });
