importScripts(
    "/static/card_dimensions.js",
    "https://docs.opencv.org/4.10.0/opencv.js"
);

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

function quadScreenRotationDegrees(points) {
    const deviations = points.map((point, index) => {
        const next = points[(index + 1) % points.length];
        const angle = Math.abs(
            Math.atan2(next.y - point.y, next.x - point.x) * 180 / Math.PI
        ) % 90;
        return Math.min(angle, 90 - angle);
    });
    return Math.max(...deviations);
}

function minimumQuadSideLength(points) {
    return Math.min(
        ...points.map((point, index) =>
            distance(point, points[(index + 1) % points.length])
        )
    );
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

function expandQuadOutwards(points, padding, imageWidth, imageHeight) {
    const signedArea = points.reduce((area, point, index) => {
        const next = points[(index + 1) % points.length];
        return area + point.x * next.y - next.x * point.y;
    }, 0);
    const orientation = signedArea >= 0 ? 1 : -1;

    function outwardNormal(start, end) {
        const dx = end.x - start.x;
        const dy = end.y - start.y;
        const length = Math.hypot(dx, dy) || 1;
        return orientation > 0
            ? { x: dy / length, y: -dx / length }
            : { x: -dy / length, y: dx / length };
    }

    return points.map((point, index) => {
        const previous = points[(index + points.length - 1) % points.length];
        const next = points[(index + 1) % points.length];
        const previousNormal = outwardNormal(previous, point);
        const nextNormal = outwardNormal(point, next);
        const normalDot = previousNormal.x * nextNormal.x
            + previousNormal.y * nextNormal.y;
        const denominator = Math.max(0.15, 1 + normalDot);
        let offsetX = padding
            * (previousNormal.x + nextNormal.x)
            / denominator;
        let offsetY = padding
            * (previousNormal.y + nextNormal.y)
            / denominator;
        const offsetLength = Math.hypot(offsetX, offsetY);
        const maximumCornerOffset = padding * 3;
        if (offsetLength > maximumCornerOffset) {
            const scale = maximumCornerOffset / offsetLength;
            offsetX *= scale;
            offsetY *= scale;
        }
        return {
            x: Math.max(0, Math.min(imageWidth - 1, point.x + offsetX)),
            y: Math.max(0, Math.min(imageHeight - 1, point.y + offsetY))
        };
    });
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
        const cardDimensions = self.POKEMON_CARD_DIMENSIONS;
        const minOutlineDimensionPx = cardDimensions.minOutlineDimensionPx;

        if (input.action === "crop") {
            const points = input.quad;
            if (
                minimumQuadSideLength(points) < minOutlineDimensionPx
            ) {
                mat.delete();
                self.postMessage({
                    type: "crop-error",
                    error:
                        `Every crop edge must be at least ${minOutlineDimensionPx} pixels long.`
                });
                return;
            }
            const cropPoints = expandQuadOutwards(
                points,
                2,
                mat.cols,
                mat.rows
            );
            const outputWidth = cardDimensions.cropOutputWidthPx;
            const outputHeight = cardDimensions.cropOutputHeightPx;
            const sourcePoints = cv.matFromArray(4, 1, cv.CV_32FC2, [
                cropPoints[0].x, cropPoints[0].y,
                cropPoints[1].x, cropPoints[1].y,
                cropPoints[2].x, cropPoints[2].y,
                cropPoints[3].x, cropPoints[3].y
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
        const scaleX = mat.cols / resized.cols;
        const scaleY = mat.rows / resized.rows;

        const gray = new cv.Mat();
        const blurred = new cv.Mat();
        const sobelX16 = new cv.Mat();
        const sobelY16 = new cv.Mat();
        const sobelX = new cv.Mat();
        const sobelY = new cv.Mat();
        const sobelEdges = new cv.Mat();
        const sobelMask = new cv.Mat();
        const hsv = new cv.Mat();
        const yellowMask = new cv.Mat();
        const silverMask = new cv.Mat();
        const borderColorMask = new cv.Mat();
        const borderColorEdges = new cv.Mat();
        const edges = new cv.Mat();
        const edgesWide = new cv.Mat();
        const combinedImage = new cv.Mat();
        const combinedEdges = new cv.Mat();
        const combinedEdgesWide = new cv.Mat();
        cv.cvtColor(resized, gray, cv.COLOR_RGBA2GRAY);
        let colorBorderDetectionReady = false;
        let borderColorCloseKernel = null;
        let borderColorEdgeKernel = null;
        try {
            cv.cvtColor(resized, hsv, cv.COLOR_RGBA2HSV);
            cv.inRange(
                hsv,
                new cv.Scalar(14, 58, 75, 0),
                new cv.Scalar(42, 255, 255, 255),
                yellowMask
            );
            cv.inRange(
                hsv,
                new cv.Scalar(0, 0, 105, 0),
                new cv.Scalar(180, 54, 242, 255),
                silverMask
            );
            cv.bitwise_or(yellowMask, silverMask, borderColorMask);
            borderColorCloseKernel = cv.getStructuringElement(
                cv.MORPH_RECT,
                new cv.Size(5, 5)
            );
            cv.morphologyEx(
                borderColorMask,
                borderColorMask,
                cv.MORPH_CLOSE,
                borderColorCloseKernel
            );
            borderColorEdgeKernel = cv.getStructuringElement(
                cv.MORPH_RECT,
                new cv.Size(3, 3)
            );
            cv.morphologyEx(
                borderColorMask,
                borderColorEdges,
                cv.MORPH_GRADIENT,
                borderColorEdgeKernel
            );
            colorBorderDetectionReady = true;
        } catch (error) {
            // This branch is optional: color preprocessing must never prevent
            // the established Canny/Sobel detectors from running.
            console.warn("Color border detection is unavailable for this image.", error);
        } finally {
            if (borderColorCloseKernel) borderColorCloseKernel.delete();
            if (borderColorEdgeKernel) borderColorEdgeKernel.delete();
        }

        // Smooth a working copy before Sobel so texture noise is less dominant.
        cv.GaussianBlur(gray, blurred, new cv.Size(5, 5), 0, 0, cv.BORDER_DEFAULT);
        cv.Sobel(
            blurred,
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
            blurred,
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
        cv.addWeighted(sobelX, 0.5, sobelY, 0.5, 0, sobelEdges);
        // Step 2: threshold the standalone Sobel magnitude into edge contours.
        cv.threshold(
            sobelEdges,
            sobelMask,
            0,
            255,
            cv.THRESH_BINARY | cv.THRESH_OTSU
        );

        // Step 1: Canny directly on the smoothed original.
        cv.Canny(blurred, edges, 30, 90);
        cv.Canny(blurred, edgesWide, 70, 180);
        cv.bitwise_or(edges, edgesWide, edges);

        // Step 3: combine original, Sobel, and Canny responses before Canny.
        cv.addWeighted(gray, 0.7, sobelEdges, 0.7, 0, combinedImage);
        cv.addWeighted(combinedImage, 1, edges, 0.5, 0, combinedImage);
        cv.Canny(combinedImage, combinedEdges, 30, 90);
        cv.Canny(combinedImage, combinedEdgesWide, 70, 180);
        cv.bitwise_or(combinedEdges, combinedEdgesWide, combinedEdges);

        sobelX16.delete();
        sobelY16.delete();
        sobelX.delete();
        sobelY.delete();
        sobelEdges.delete();

        const kernel = cv.getStructuringElement(cv.MORPH_RECT, new cv.Size(3, 3));
        cv.morphologyEx(edges, edges, cv.MORPH_CLOSE, kernel);
        cv.morphologyEx(sobelMask, sobelMask, cv.MORPH_CLOSE, kernel);
        cv.morphologyEx(
            combinedEdges,
            combinedEdges,
            cv.MORPH_CLOSE,
            kernel
        );
        const targetAspect = cardDimensions.aspectRatio;
        const maxAspectRatioError =
            cardDimensions.maxDetectionAspectRatioError;
        const maxScreenRotationDegrees =
            cardDimensions.maxScreenRotationDegrees;

        function scoreColorMaskAlongQuad(colorMask, quad) {
            const center = quad.reduce((sum, point) => ({
                x: sum.x + point.x / quad.length,
                y: sum.y + point.y / quad.length
            }), { x: 0, y: 0 });
            const samplesPerSide = 36;
            const inwardOffsets = [0.008, 0.016, 0.028, 0.042];
            const sideScores = [];

            for (let sideIndex = 0; sideIndex < quad.length; sideIndex += 1) {
                const start = quad[sideIndex];
                const end = quad[(sideIndex + 1) % quad.length];
                let hits = 0;
                let longestRun = 0;
                let currentRun = 0;

                for (let sampleIndex = 1; sampleIndex < samplesPerSide; sampleIndex += 1) {
                    const along = sampleIndex / samplesPerSide;
                    const edgeX = start.x + (end.x - start.x) * along;
                    const edgeY = start.y + (end.y - start.y) * along;
                    const hasBorderColor = inwardOffsets.some((offset) => {
                        const sampleX = Math.max(
                            0,
                            Math.min(
                                colorMask.cols - 1,
                                Math.round(edgeX + (center.x - edgeX) * offset)
                            )
                        );
                        const sampleY = Math.max(
                            0,
                            Math.min(
                                colorMask.rows - 1,
                                Math.round(edgeY + (center.y - edgeY) * offset)
                            )
                        );
                        return colorMask.ucharPtr(sampleY, sampleX)[0] > 0;
                    });
                    if (hasBorderColor) {
                        hits += 1;
                        currentRun += 1;
                        longestRun = Math.max(longestRun, currentRun);
                    } else {
                        currentRun = 0;
                    }
                }

                const support = hits / (samplesPerSide - 1);
                const continuousSupport = longestRun / (samplesPerSide - 1);
                sideScores.push(
                    continuousSupport >= 0.12
                        ? support * 0.55 + continuousSupport * 0.45
                        : support * 0.2
                );
            }

            // Ignore one blocked/occluded side; require sustained color along
            // the remaining neighboring edges rather than isolated pixels.
            sideScores.sort((left, right) => right - left);
            return (sideScores[0] + sideScores[1] + sideScores[2]) / 3;
        }

        function getBorderColorEvidence(quad) {
            const emptyEvidence = { yellow: 0, silver: 0, combined: 0 };
            if (!quad || !colorBorderDetectionReady) return emptyEvidence;
            try {
                const resizedQuad = quad.map((point) => ({
                    x: point.x / scaleX,
                    y: point.y / scaleY
                }));
                const yellow = scoreColorMaskAlongQuad(yellowMask, resizedQuad);
                const silver = scoreColorMaskAlongQuad(silverMask, resizedQuad);
                const combined = scoreColorMaskAlongQuad(
                    borderColorMask,
                    resizedQuad
                );
                return { yellow, silver, combined };
            } catch (error) {
                colorBorderDetectionReady = false;
                console.warn("Unable to score color along the detected border.", error);
                return emptyEvidence;
            }
        }

        function findCandidateQuads(
            edgeMask,
            {
                minimumColorSupport = 0,
                rankWithColorEvidence = false
            } = {}
        ) {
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
            let bestRank = 0;
            let bestBorderColorEvidence = null;
            const nearbyQuads = [];
            const allQuads = [];
            for (let i = 0; i < contours.size(); i++) {
                const contour = contours.get(i);
                const area = cv.contourArea(contour);
                const minimumContourArea = (
                    minOutlineDimensionPx * minOutlineDimensionPx
                ) / (scaleX * scaleY);
                if (area >= minimumContourArea) {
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
                                x: point[0] * scaleX,
                                y: point[1] * scaleY
                            });
                        }

                        const quad = orderQuad(points);
                        const ratio = quadAspectRatio(quad);
                        const ratioError =
                            Math.abs(ratio - targetAspect) / targetAspect;
                        const screenRotation = quadScreenRotationDegrees(quad);
                        const minDimension = minimumQuadSideLength(quad);
                        const validCardOutline =
                            ratioError <= maxAspectRatioError
                            && screenRotation <= maxScreenRotationDegrees
                            && minDimension >= minOutlineDimensionPx;

                        if (validCardOutline) {
                            const borderColorEvidence = getBorderColorEvidence(quad);
                            const rank = rankWithColorEvidence
                                ? area * (1 + borderColorEvidence.combined * 0.24)
                                : area;
                            if (
                                borderColorEvidence.combined >= minimumColorSupport
                                && rank > bestRank
                            ) {
                                bestQuad = quad;
                                bestArea = area;
                                bestRank = rank;
                                bestBorderColorEvidence = borderColorEvidence;
                            }
                            if (borderColorEvidence.combined >= minimumColorSupport) {
                                nearbyQuads.push({
                                    quad: quad,
                                    area: area,
                                    borderColorEvidence: borderColorEvidence
                                });
                                allQuads.push({
                                    quad: quad,
                                    area: area,
                                    borderColorEvidence: borderColorEvidence
                                });
                            }
                        }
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
                bestRank: bestRank,
                bestBorderColorEvidence: bestBorderColorEvidence,
                nearbyQuads: nearbyQuads,
                allQuads: allQuads
            };
        }

        const detectionSteps = [
            { label: "Canny", result: findCandidateQuads(edges) },
            { label: "Sobel", result: findCandidateQuads(sobelMask) },
            { label: "Combined", result: findCandidateQuads(combinedEdges) }
        ].filter((step) => step.result.bestQuad);
        const colorBorderStep = colorBorderDetectionReady
            ? {
                label: "Yellow/silver border",
                result: findCandidateQuads(borderColorEdges, {
                    minimumColorSupport: 0.16,
                    rankWithColorEvidence: true
                })
            }
            : {
                label: "Yellow/silver border",
                result: { bestQuad: null, bestArea: 0 }
            };
        let detectionResult = detectionSteps
            .sort((left, right) =>
                right.result.bestArea - left.result.bestArea
            )[0]?.result || { bestQuad: null, bestArea: 0 };
        let guidedResult = null;
        let claheGray = null;
        let enhancedMask = null;
        let clahePixels = null;
        let maskPixels = null;
        const guided = input.action === "guided-detect";
        const settings = input.settings || {};
        if (guided || !detectionResult.bestQuad) {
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

            const combinedGuidedEdges = new cv.Mat();
            cv.bitwise_or(edges, enhancedEdges, combinedGuidedEdges);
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
                    combinedGuidedEdges,
                    combinedGuidedEdges,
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
                combinedGuidedEdges,
                enhancedMask,
                cv.MORPH_CLOSE,
                closeKernel
            );
            closeKernel.delete();
            combinedGuidedEdges.delete();
            guidedResult = findCandidateQuads(enhancedMask);
            if (
                guidedResult.bestQuad &&
                (
                    !detectionResult.bestQuad ||
                    (guidedResult.bestRank || guidedResult.bestArea)
                        > (detectionResult.bestRank || detectionResult.bestArea)
                )
            ) {
                detectionResult = guidedResult;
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

        const successfulSteps = detectionSteps.filter(
            (step) => step.result.bestQuad
        );
        if (guidedResult && guidedResult.bestQuad) {
            successfulSteps.push({
                label: guided ? "Guided" : "Adaptive",
                result: guidedResult
            });
        } else if (!successfulSteps.length && detectionResult.bestQuad) {
            successfulSteps.push({
                label: "Adaptive",
                result: detectionResult
            });
        }
        successfulSteps.sort(
            (left, right) => right.result.bestArea - left.result.bestArea
        );
        const hasPreviousDetection = successfulSteps.length > 0;
        if (!hasPreviousDetection && colorBorderStep.result.bestQuad) {
            successfulSteps.push(colorBorderStep);
        }
        const bestStep = successfulSteps[0] || null;
        const bestQuad = bestStep ? bestStep.result.bestQuad : null;
        const bestArea = bestStep ? bestStep.result.bestArea : 0;
        const nearbyQuads = bestStep
            ? bestStep.result.nearbyQuads
            : [];
        const allQuads = bestStep ? bestStep.result.allQuads : [];
        const candidates = successfulSteps.map(
            (step) => step.result.bestQuad
        );
        const candidateLabels = successfulSteps.map((step) => {
            const evidence = step.result.bestBorderColorEvidence;
            if (!evidence || evidence.combined < 0.16) return step.label;
            const colorName = evidence.yellow >= evidence.silver
                ? "yellow border"
                : "silver/gray border";
            if (step.label === "Yellow/silver border") {
                return `${colorName} · ${Math.round(evidence.combined * 100)}%`;
            }
            return `${step.label} · ${colorName} ${Math.round(evidence.combined * 100)}%`;
        });
        const candidateKeys = new Set(
            candidates.map((quad) => quad.map((point) =>
                `${Math.round(point.x / 8)}:${Math.round(point.y / 8)}`
            ).join("|"))
        );

        function addCandidate(quad, label) {
            if (!quad || candidates.length >= 3) return;
            const aspectRatioError =
                Math.abs(quadAspectRatio(quad) - targetAspect) / targetAspect;
            if (
                aspectRatioError > maxAspectRatioError
                || quadScreenRotationDegrees(quad) > maxScreenRotationDegrees
                || minimumQuadSideLength(quad) < minOutlineDimensionPx
            ) {
                return;
            }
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
                `${Math.round(point.x / 8)}:${Math.round(point.y / 8)}`
            ).join("|");
            if (candidateKeys.has(key)) return;
            candidateKeys.add(key);
            candidates.push(quad);
            candidateLabels.push(label);
        }

        if (bestQuad && successfulSteps.length === 1) {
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
                addCandidate(centerOutward[0].quad, "Other contour");
            }
            if (randomStart) {
                addCandidate(randomStart.quad, "Other contour");
            }

            nearbyQuads
                .filter((item) =>
                    item.area > bestArea * 1.005 &&
                    item.area < bestArea * 1.25
                )
                .sort((a, b) => a.area - b.area)
                .forEach((item) => addCandidate(item.quad, "Nearby border"));

            [1.03, 1.06, 1.09].forEach((factor, index) => {
                addCandidate(expandQuad(bestQuad, factor), `Expanded ${index + 1}`);
            });
        }

        if (
            hasPreviousDetection
            && colorBorderStep.result.bestQuad
        ) {
            const colorQuadKey = colorBorderStep.result.bestQuad
                .map((point) =>
                    `${Math.round(point.x / 8)}:${Math.round(point.y / 8)}`
                )
                .join("|");
            if (!candidateKeys.has(colorQuadKey)) {
                const evidence = colorBorderStep.result.bestBorderColorEvidence;
                const colorName = evidence && evidence.yellow >= evidence.silver
                    ? "yellow border"
                    : "silver/gray border";
                candidates.push(colorBorderStep.result.bestQuad);
                candidateLabels.push(
                    `${colorName} · ${Math.round((evidence?.combined || 0) * 100)}%`
                );
                candidateKeys.add(colorQuadKey);
            }
        }

        const previewWidth = resized.cols;
        const previewHeight = resized.rows;
        mat.delete();
        resized.delete();
        gray.delete();
        blurred.delete();
        hsv.delete();
        yellowMask.delete();
        silverMask.delete();
        borderColorMask.delete();
        borderColorEdges.delete();
        sobelMask.delete();
        edges.delete();
        edgesWide.delete();
        combinedImage.delete();
        combinedEdges.delete();
        combinedEdgesWide.delete();
        kernel.delete();
        if (claheGray) claheGray.delete();
        if (enhancedMask) enhancedMask.delete();

        const response = {
            quad: bestQuad,
            candidates: candidates,
            candidateLabels: candidateLabels,
            borderColorEvidence: bestStep?.result.bestBorderColorEvidence || null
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
