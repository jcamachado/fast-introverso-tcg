// Grid rendering configuration and decorative effects for the card grid.
// Loaded before cards.js; its top-level declarations are shared with it.

// Override window.CARD_GRID_RENDER_CONFIG before this script loads, or set
// window.CARD_GRID_RENDER_CONFIG.particles.enabled = false at runtime.
// Frame types: "wood", "solid", "none". Plaque types: "gold" or "flat".
const defaultCardGridRenderConfig = {
    particles: {
        enabled: true,
        cardDust: {
            enabled: true,
            count: 68,
            maxGapFraction: 0.85,
            maxSpread: 22,
            windX: 0.95,
            windY: -0.52,
            trailEvery: 3,
            maxScale: 1.5,
            minDrift: 0.35,
            driftRange: 0.65,
            minOutward: 0.18,
            outwardRange: 0.62,
            distanceDriftRatio: 0.42,
            minimumRadius: 1.1,
            baseRadius: 1.4,
            minimumAlpha: 0.48,
            alphaRange: 0.42,
            radiusRange: 2.2,
            ellipseWidthBase: 0.75,
            ellipseWidthRange: 0.9,
            ellipseHeightBase: 0.45,
            ellipseHeightRange: 0.65,
            ellipseAngle: -0.35,
            colors: ["#ffe28a", "#d89520"],
            glowColor: "rgba(255, 190, 43, 0.9)",
            minimumGlow: 2,
            glowRatio: 2.8,
            trailLength: 9,
            trailDistanceRatio: 0.72,
            trailAlphaRatio: 0.62,
            trailColor: "#ffe7a0",
            trailGlowColor: "rgba(255, 200, 74, 0.75)",
            trailGlowRatio: 1.4,
            minimumTrailWidth: 0.9,
            trailWidthRatio: 0.58
        },
        headerFlow: {
            enabled: true,
            count: 190,
            bandHeight: 0.34,
            centerYRatio: 0.54,
            waveCount: 3,
            waveAmplitude: 0.07,
            rise: 0.04,
            maxScale: 1.4,
            minimumRadius: 0.7,
            baseRadius: 0.65,
            minimumAlpha: 0.18,
            alphaRange: 0.42,
            radiusRange: 1.55,
            ellipseWidthBase: 0.75,
            ellipseWidthRange: 0.7,
            ellipseHeightBase: 0.45,
            ellipseHeightRange: 0.55,
            colors: ["#ffe28a", "#d99b2b"],
            glowColor: "rgba(255, 195, 66, 0.75)",
            minimumGlow: 1,
            glowRatio: 2.2,
            ellipseAngle: -0.16,
            trailColor: "#ffe6a1",
            trailEvery: 3,
            trailBaseLength: 3,
            trailRange: 8,
            trailAlphaRatio: 0.46,
            trailGlowColor: "rgba(255, 199, 83, 0.62)",
            trailGlowRatio: 1.6,
            minimumTrailWidth: 0.6,
            trailWidthRatio: 0.48,
            trailAngle: 0.16
        }
    },
    frame: {
        type: "wood",
        widthRatio: 15 / 320,
        sideBorderRatio: 9 / 320,
        highlightColor: "rgba(255, 225, 180, 0.3)",
        shadowColor: "rgba(45, 25, 12, 0.22)",
        gradientColors: [
            "#402516", "#58341d", "#b78352", "#694022",
            "#a87343", "#75482b", "#4c2c19"
        ],
        reverseGradientColors: [
            "#4c2c19", "#75482b", "#a87343", "#694022",
            "#b78352", "#58341d", "#402516"
        ],
        grain: {
            enabled: true,
            lineDensity: 1 / 1.8,
            maxLines: 14,
            lineWidthRatio: 0.018,
            knots: true,
            darkGrainColor: "rgba(43, 23, 12, 0.38)",
            mediumGrainColor: "rgba(77, 42, 21, 0.24)",
            lightGrainColor: "rgba(255, 218, 172, 0.28)",
            knotDarkColor: "rgba(50, 27, 14, 0.34)",
            knotLightColor: "rgba(255, 220, 170, 0.3)"
        },
        joints: {
            enabled: true,
            lineWidthRatio: 0.9,
            highlightWidthRatio: 0.45,
            highlightOffsetRatio: 1.7,
            darkColor: "rgba(42, 22, 12, 0.64)",
            highlightColor: "rgba(255, 220, 174, 0.42)"
        }
    },
    plaque: {
        enabled: true,
        type: "gold",
        heightRatio: 122 / 320,
        inset: 8,
        topInset: 5,
        textTopInset: 18,
        textInset: 8,
        cornerRadius: 7,
        innerInset: 5,
        shadowColor: "rgba(48, 29, 8, 0.16)",
        shadowBlur: 2,
        shadowOffset: 1,
        borderWidth: 1.5,
        priceShadowColor: "rgba(62, 37, 8, 0.65)",
        innerCornerRadius: 4,
        flatColor: "#e5ce87",
        outerBorderColor: "rgba(91, 67, 25, 0.82)",
        innerBorderColor: "rgba(119, 88, 31, 0.62)",
        textColor: "#49300f",
        priceTextColor: "#321d08",
        priceOutlineColor: "#fff2c2",
        rivetColor: "rgba(107, 78, 28, 0.72)",
        rivetHighlightColor: "rgba(255, 239, 185, 0.55)",
        goldColors: ["#e8d18c", "#ddc274", "#e5ce87", "#d5b86b"],
        specular: {
            enabled: true,
            linearOpacity: 0.16,
            radialOpacity: 0.16
        }
    }
};
const configuredCardGridRenderConfig = window.CARD_GRID_RENDER_CONFIG || {};
const CARD_GRID_RENDER_CONFIG = {
    ...defaultCardGridRenderConfig,
    ...configuredCardGridRenderConfig,
    particles: {
        ...defaultCardGridRenderConfig.particles,
        ...(configuredCardGridRenderConfig.particles || {}),
        cardDust: {
            ...defaultCardGridRenderConfig.particles.cardDust,
            ...(configuredCardGridRenderConfig.particles?.cardDust || {})
        },
        headerFlow: {
            ...defaultCardGridRenderConfig.particles.headerFlow,
            ...(configuredCardGridRenderConfig.particles?.headerFlow || {})
        }
    },
    frame: {
        ...defaultCardGridRenderConfig.frame,
        ...(configuredCardGridRenderConfig.frame || {}),
        grain: {
            ...defaultCardGridRenderConfig.frame.grain,
            ...(configuredCardGridRenderConfig.frame?.grain || {})
        },
        joints: {
            ...defaultCardGridRenderConfig.frame.joints,
            ...(configuredCardGridRenderConfig.frame?.joints || {})
        }
    },
    plaque: {
        ...defaultCardGridRenderConfig.plaque,
        ...(configuredCardGridRenderConfig.plaque || {}),
        specular: {
            ...defaultCardGridRenderConfig.plaque.specular,
            ...(configuredCardGridRenderConfig.plaque?.specular || {})
        }
    }
};
window.CARD_GRID_RENDER_CONFIG = CARD_GRID_RENDER_CONFIG;

const CARD_GRID_STYLE_NAMES = Object.freeze({
    SANDY_GROUP: "sandy_group",
    DOTAMENGO: "dotamengo"
});

function resolveCardGridStyle(styleName, groupColor, groupTextColor) {
    if (styleName !== CARD_GRID_STYLE_NAMES.DOTAMENGO) {
        return {
            name: CARD_GRID_STYLE_NAMES.SANDY_GROUP,
            pageTop: "#f4f6fa",
            pageBottom: "#e5eaf3",
            cardBackground: groupColor || "#f4f6fb",
            cardTextColor: groupTextColor || "#6c7484",
            headerTextColor: groupTextColor || "#1f2937",
            cracks: null,
            frame: CARD_GRID_RENDER_CONFIG.frame,
            plaque: CARD_GRID_RENDER_CONFIG.plaque,
            particles: CARD_GRID_RENDER_CONFIG.particles
        };
    }

    return {
        name: CARD_GRID_STYLE_NAMES.DOTAMENGO,
        pageTop: "#09090b",
        pageBottom: "#27080e",
        cardBackground: "#170d10",
        cardTextColor: "#f3dfe2",
        headerTextColor: "#fff4f5",
        cracks: {
            frame: "#100b0d",
            accent: "#f02c43",
            line: "#100b0d",
            highlight: "#ff7483"
        },
        frame: {
            ...CARD_GRID_RENDER_CONFIG.frame,
            type: "solid",
            widthRatio: 15 / 320,
            sideBorderRatio: 14 / 320,
            solidColor: "#a90e24"
        },
        plaque: {
            ...CARD_GRID_RENDER_CONFIG.plaque,
            type: "flat",
            flatColor: "#a90e24",
            outerBorderColor: "#100b0d",
            innerBorderColor: "#f02c43",
            textColor: "#fff4f5",
            priceTextColor: "#fff4f5",
            priceOutlineColor: "#4b0712",
            rivetColor: "#33070d",
            rivetHighlightColor: "#ff7483",
            goldColors: ["#a90e24", "#710b1b", "#c31731", "#8d1023"],
            specular: { enabled: false }
        },
        particles: {
            ...CARD_GRID_RENDER_CONFIG.particles,
            cardDust: {
                ...CARD_GRID_RENDER_CONFIG.particles.cardDust,
                colors: ["#ff263f", "#9d0b20"],
                glowColor: "rgba(255, 38, 63, 0.9)",
                trailColor: "#ff7483",
                trailGlowColor: "rgba(255, 38, 63, 0.75)"
            },
            headerFlow: {
                ...CARD_GRID_RENDER_CONFIG.particles.headerFlow,
                colors: ["#ff263f", "#9d0b20"],
                glowColor: "rgba(255, 38, 63, 0.75)",
                trailColor: "#ff7483",
                trailGlowColor: "rgba(255, 38, 63, 0.62)"
            }
        }
    };
}

function drawGridStyleCracks(context, x, y, width, height, border, seed, style) {
    if (!style || border <= 1) return;
    let state = (Number(seed) || 1) >>> 0;
    const random = () => {
        state = (state * 1664525 + 1013904223) >>> 0;
        return state / 0x100000000;
    };
    const crackWidth = Math.max(1.5, border * 0.23);
    const highlightWidth = Math.max(0.9, crackWidth * 0.42);
    const edges = [
        ["horizontal", x, y, width, border],
        ["horizontal", x, y + height - border, width, border],
        ["vertical", x, y, height, border],
        ["vertical", x + width - border, y, height, border]
    ];

    context.save();
    context.lineCap = "square";
    context.lineJoin = "bevel";
    for (const [direction, edgeX, edgeY, length, thickness] of edges) {
        if (length <= thickness * 2) continue;
        const segments = Math.max(1, Math.min(5, Math.round(length / Math.max(30, border * 5))));
        const usableLength = Math.max(1, length - thickness * 2.1);
        for (let segment = 0; segment < segments; segment += 1) {
            const position = thickness + usableLength
                * (segment + 0.35 + random() * 0.3) / segments;
            const points = [];
            for (let point = 0; point < 5; point += 1) {
                const along = position + point * thickness * 0.15;
                const across = thickness * (0.18 + random() * 0.64);
                points.push(direction === "horizontal"
                    ? [edgeX + along, edgeY + across]
                    : [edgeX + across, edgeY + along]);
            }
            context.beginPath();
            context.moveTo(points[0][0], points[0][1]);
            for (const [pointX, pointY] of points.slice(1)) {
                context.lineTo(pointX, pointY);
            }
            context.strokeStyle = style.accent;
            context.lineWidth = crackWidth;
            context.stroke();
            context.beginPath();
            context.moveTo(points[1][0], points[1][1]);
            for (const [pointX, pointY] of points.slice(2)) {
                context.lineTo(pointX, pointY);
            }
            context.strokeStyle = style.line;
            context.lineWidth = highlightWidth;
            context.stroke();
        }

        const branchPosition = thickness + random() * Math.max(1, length - thickness * 2);
        const sign = random() < 0.5 ? -1 : 1;
        const branch = direction === "horizontal"
            ? [
                [edgeX + branchPosition, edgeY + thickness * 0.5],
                [edgeX + branchPosition + sign * thickness * 0.9, edgeY + thickness * 0.95]
            ]
            : [
                [edgeX + thickness * 0.5, edgeY + branchPosition],
                [edgeX + thickness * 0.95, edgeY + branchPosition + sign * thickness * 0.9]
            ];
        context.beginPath();
        context.moveTo(branch[0][0], branch[0][1]);
        context.lineTo(branch[1][0], branch[1][1]);
        context.strokeStyle = style.accent;
        context.lineWidth = crackWidth;
        context.stroke();
    }
    context.restore();
}


function createWoodGradient(context, x, width, frameStyle, reverse = false) {
    const gradient = context.createLinearGradient(x, 0, x + width, 0);
    const colors = reverse
        ? frameStyle.reverseGradientColors
        : frameStyle.gradientColors;
    colors.forEach((color, index) => {
        gradient.addColorStop(index / (colors.length - 1), color);
    });
    return gradient;
}

function drawWoodGrain(
    context,
    x,
    y,
    width,
    height,
    horizontal,
    seed = 0,
    grainStyle = CARD_GRID_RENDER_CONFIG.frame.grain
) {
    if (!grainStyle.enabled) return;
    const grainLength = horizontal ? width : height;
    const thickness = horizontal ? height : width;
    const lineCount = Math.max(
        4,
        Math.min(grainStyle.maxLines, Math.round(thickness * grainStyle.lineDensity))
    );
    const lineWidth = Math.max(0.5, thickness * grainStyle.lineWidthRatio);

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
            ? grainStyle.darkGrainColor
            : index % 2 === 0
                ? grainStyle.mediumGrainColor
                : grainStyle.lightGrainColor;
        context.stroke();
    }

    if (grainStyle.knots && thickness >= 8 && grainLength >= 36) {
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
                ? grainStyle.knotDarkColor
                : grainStyle.knotLightColor;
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

function drawWoodSideBorders(context, width, height, borderWidth, frameStyle) {
    context.fillStyle = createWoodGradient(context, 0, borderWidth, frameStyle);
    context.fillRect(0, 0, borderWidth, height);
    context.fillStyle = createWoodGradient(
        context,
        width - borderWidth,
        borderWidth,
        frameStyle,
        true
    );
    context.fillRect(width - borderWidth, 0, borderWidth, height);
    drawWoodGrain(context, 0, 0, borderWidth, height, false, 0, frameStyle.grain);
    drawWoodGrain(
        context,
        width - borderWidth,
        0,
        borderWidth,
        height,
        false,
        1,
        frameStyle.grain
    );

    context.fillStyle = frameStyle.highlightColor;
    context.fillRect(3, 0, 1, height);
    context.fillRect(width - 4, 0, 1, height);
    context.fillStyle = frameStyle.shadowColor;
    context.fillRect(borderWidth - 1, 0, 1, height);
    context.fillRect(width - borderWidth, 0, 1, height);
}

function drawGridSideBorders(context, width, height, borderWidth, frameStyle) {
    if (frameStyle.type === "none" || borderWidth <= 0) return;
    if (frameStyle.type === "wood") {
        drawWoodSideBorders(context, width, height, borderWidth, frameStyle);
        return;
    }
    context.fillStyle = frameStyle.solidColor || "#704323";
    context.fillRect(0, 0, borderWidth, height);
    context.fillRect(width - borderWidth, 0, borderWidth, height);
}

function drawWoodFrameJoints(
    context,
    x,
    y,
    width,
    height,
    borderWidth,
    scale,
    jointStyle
) {
    if (!jointStyle.enabled) return;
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
        context.lineWidth = Math.max(1, scale * jointStyle.lineWidthRatio);
        context.strokeStyle = jointStyle.darkColor;
        context.stroke();

        context.beginPath();
        const highlightOffset = scale * jointStyle.highlightOffsetRatio;
        context.moveTo(x1 + normalX * highlightOffset, y1 + normalY * highlightOffset);
        context.lineTo(x2 + normalX * highlightOffset, y2 + normalY * highlightOffset);
        context.lineWidth = Math.max(0.6, scale * jointStyle.highlightWidthRatio);
        context.strokeStyle = jointStyle.highlightColor;
        context.stroke();
    }
    context.restore();
}

function drawWoodFrame(context, x, y, width, height, borderWidth, frameStyle, seed = 0) {
    context.fillStyle = createWoodGradient(context, x, width, frameStyle);
    context.fillRect(x, y, width, borderWidth);
    context.fillRect(x, y + height - borderWidth, width, borderWidth);
    drawWoodGrain(context, x, y, width, borderWidth, true, seed, frameStyle.grain);
    drawWoodGrain(
        context,
        x,
        y + height - borderWidth,
        width,
        borderWidth,
        true,
        seed + 1,
        frameStyle.grain
    );
    context.fillStyle = createWoodGradient(context, x, borderWidth, frameStyle);
    context.fillRect(x, y, borderWidth, height);
    drawWoodGrain(context, x, y, borderWidth, height, false, seed + 2, frameStyle.grain);
    context.fillStyle = createWoodGradient(
        context,
        x + width - borderWidth,
        borderWidth,
        frameStyle,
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
        seed + 3,
        frameStyle.grain
    );
    drawWoodFrameJoints(
        context,
        x,
        y,
        width,
        height,
        borderWidth,
        width / 320,
        frameStyle.joints
    );
}

function drawCardFrame(context, x, y, width, height, borderWidth, frameStyle, seed) {
    if (frameStyle.type === "none" || borderWidth <= 0) return;
    if (frameStyle.type === "wood") {
        drawWoodFrame(context, x, y, width, height, borderWidth, frameStyle, seed);
        return;
    }

    context.save();
    context.fillStyle = frameStyle.solidColor || "#704323";
    context.fillRect(x, y, width, borderWidth);
    context.fillRect(x, y + height - borderWidth, width, borderWidth);
    context.fillRect(x, y, borderWidth, height);
    context.fillRect(x + width - borderWidth, y, borderWidth, height);
    context.restore();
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

function drawGridCardDetails(context, card, x, y, layout) {
    if (!layout.showCardDetails) return;

    const scale = layout.cellWidth / 320;
    const fontSize = Math.max(11, Math.round(15 * scale));
    const price = Number(card.price);
    const gridLanguage = layout.gridLanguage === "en" ? "en" : "pt-BR";
    const hasSetLogo = Boolean(card.setLogo);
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
        fontSize: Math.max(15, Math.round((hasSetLogo ? 28 : 34) * scale)),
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
    const plaqueStyle = layout.plaqueStyle;
    const plaqueInset = Math.max(6, Math.round(plaqueStyle.inset * scale));
    const plaqueX = x + plaqueInset;
    const plaqueWidth = layout.cellWidth - 2 * plaqueInset;
    const textX = plaqueX + Math.max(5, Math.round(plaqueStyle.textInset * scale));
    const plaqueTop = y + layout.cardImageHeight;
    const plaqueHeight = layout.cellHeight - layout.cardImageHeight;
    let setLogoWidth = 0;
    if (card.setLogo) {
        const { width, height } = getGridImageDimensions(card.setLogo);
        const scaleToFit = Math.min(
            (plaqueWidth * 0.26) / width,
            (plaqueHeight * 0.42) / height
        );
        setLogoWidth = Math.max(1, Math.round(width * scaleToFit));
        const setLogoHeight = Math.max(1, Math.round(height * scaleToFit));
        const setLogoX = plaqueX + plaqueWidth - setLogoWidth;
        const setLogoY = plaqueTop + plaqueHeight - setLogoHeight
            - Math.max(4, Math.round(5 * scale));
        context.drawImage(card.setLogo, setLogoX, setLogoY, setLogoWidth, setLogoHeight);
    }
    const logoGap = setLogoWidth ? Math.max(5, Math.round(7 * scale)) : 0;
    const maxWidth = plaqueWidth
        - Math.max(10, Math.round(plaqueStyle.textInset * 2 * scale))
        - setLogoWidth
        - logoGap;
    let textY = y + layout.cardImageHeight
        + Math.max(14, Math.round(plaqueStyle.textTopInset * scale));

    const energyIconGroups = (card.energyIcons || []).filter(
        (images) => images && images.length
    );
    const iconGap = Math.max(2, Math.round(3 * scale));
    const iconSizes = energyIconGroups.flatMap((images) =>
        images.map((image) => {
            const { width, height } = getGridImageDimensions(image);
            const sourceSize = Math.max(width, height) || 25;
            return Math.round((sourceSize === 20 ? 20 : 25) * scale);
        })
    );
    const iconsWidth = iconSizes.length
        ? iconSizes.reduce((total, size) => total + size, 0)
            + iconGap * (iconSizes.length - 1)
        : 0;
    if (iconsWidth) {
        const iconY = y + layout.cardImageHeight
            + Math.max(3, Math.round(plaqueStyle.topInset * scale))
            + Math.max(4, Math.round(6 * scale));
        let iconX = plaqueX + plaqueWidth
            - Math.max(10, Math.round(plaqueStyle.textInset * 2 * scale))
            - iconsWidth;
        for (const images of energyIconGroups) {
            for (const image of images) {
                const { width, height } = getGridImageDimensions(image);
                const sourceSize = Math.max(width, height) || 25;
                const size = Math.round((sourceSize === 20 ? 20 : 25) * scale);
                context.drawImage(image, iconX, iconY, size, size);
                iconX += size + iconGap;
            }
        }
    }

    details.forEach((detail, index) => {
        context.font = `${detail.bold ? "bold " : ""}${detail.fontSize}px Arial, Helvetica, sans-serif`;
        const detailMaxWidth = Math.max(
            1,
            maxWidth - (index === 0 && iconsWidth ? iconsWidth + iconGap : 0)
        );
        const fittedText = fitGridText(context, detail.text, detailMaxWidth);
        if (detail.outlined) {
            context.lineJoin = "round";
            context.lineWidth = Math.max(2, Math.round(3 * scale));
            context.strokeStyle = plaqueStyle.priceOutlineColor;
            context.shadowColor = plaqueStyle.priceShadowColor;
            context.shadowBlur = Math.max(1, Math.round(2 * scale));
            context.strokeText(fittedText, textX, textY);
            context.shadowBlur = 0;
        }
        context.fillStyle = detail.outlined
            ? plaqueStyle.priceTextColor
            : plaqueStyle.textColor;
        context.fillText(fittedText, textX, textY);
        textY += Math.max(14, Math.round(detail.fontSize * 1.12));
    });
    context.restore();
}

function drawGoldPlaque(context, x, y, width, height, scale, style) {
    const inset = Math.max(5, Math.round(style.inset * scale));
    const plaqueX = x + inset;
    const plaqueY = y + Math.max(3, Math.round(style.topInset * scale));
    const plaqueWidth = width - inset * 2;
    const plaqueHeight = height - Math.max(3, Math.round(style.topInset * scale)) - inset;
    if (plaqueWidth <= 0 || plaqueHeight <= 0) return;

    context.save();
    context.shadowColor = style.shadowColor;
    context.shadowBlur = Math.max(1, Math.round(style.shadowBlur * scale));
    context.shadowOffsetY = Math.max(0, Math.round(style.shadowOffset * scale));
    const tracePlaque = () => {
        context.beginPath();
        if (typeof context.roundRect === "function") {
            context.roundRect(
                plaqueX,
                plaqueY,
                plaqueWidth,
                plaqueHeight,
                Math.max(3, Math.round(style.cornerRadius * scale))
            );
        } else {
            context.rect(plaqueX, plaqueY, plaqueWidth, plaqueHeight);
        }
    };
    const gold = context.createLinearGradient(0, plaqueY, 0, plaqueY + plaqueHeight);
    style.goldColors.forEach((color, index, colors) => {
        gold.addColorStop(index / (colors.length - 1), color);
    });
    tracePlaque();
    context.fillStyle = gold;
    context.fill();
    if (style.specular.enabled) {
        context.save();
        tracePlaque();
        context.clip();
        const sheen = context.createLinearGradient(
            plaqueX,
            plaqueY,
            plaqueX + plaqueWidth * 0.82,
            plaqueY + plaqueHeight * 0.72
        );
        sheen.addColorStop(0, `rgba(255, 255, 255, ${style.specular.linearOpacity})`);
        sheen.addColorStop(0.28, `rgba(255, 255, 255, ${style.specular.linearOpacity * 0.5})`);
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
        specular.addColorStop(0, `rgba(255, 255, 255, ${style.specular.radialOpacity})`);
        specular.addColorStop(0.28, `rgba(255, 255, 255, ${style.specular.radialOpacity * 0.44})`);
        specular.addColorStop(1, "rgba(255, 255, 255, 0)");
        context.fillStyle = specular;
        context.fillRect(plaqueX, plaqueY, plaqueWidth, plaqueHeight);
        context.restore();
    }
    context.shadowColor = "transparent";
    context.lineWidth = Math.max(1, Math.round(style.borderWidth * scale));
    context.strokeStyle = style.outerBorderColor;
    context.stroke();

    const innerInset = Math.max(3, Math.round(style.innerInset * scale));
    context.beginPath();
    if (typeof context.roundRect === "function") {
        context.roundRect(
            plaqueX + innerInset,
            plaqueY + innerInset,
            plaqueWidth - innerInset * 2,
            plaqueHeight - innerInset * 2,
            Math.max(2, Math.round(style.innerCornerRadius * scale))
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
    context.strokeStyle = style.innerBorderColor;
    context.stroke();

    const rivetRadius = Math.max(1.2, style.rivetRadius * scale);
    for (const rivetX of [plaqueX + innerInset + rivetRadius, plaqueX + plaqueWidth - innerInset - rivetRadius]) {
        for (const rivetY of [plaqueY + innerInset + rivetRadius, plaqueY + plaqueHeight - innerInset - rivetRadius]) {
            context.beginPath();
            context.arc(rivetX, rivetY, rivetRadius, 0, Math.PI * 2);
            context.fillStyle = style.rivetColor;
            context.fill();
            context.lineWidth = Math.max(1, scale * 0.55);
            context.strokeStyle = style.rivetHighlightColor;
            context.stroke();
        }
    }
    context.restore();
}

function drawPlaque(context, x, y, width, height, scale, style) {
    if (!style.enabled) return;
    if (style.type === "gold") {
        drawGoldPlaque(context, x, y, width, height, scale, style);
        return;
    }

    const inset = Math.max(1, Math.round(style.inset * scale));
    const topInset = Math.max(1, Math.round(style.topInset * scale));
    context.save();
    context.fillStyle = style.flatColor;
    context.fillRect(
        x + inset,
        y + topInset,
        width - inset * 2,
        height - topInset - inset
    );
    context.strokeStyle = style.outerBorderColor;
    context.lineWidth = Math.max(1, Math.round(style.borderWidth * scale));
    context.strokeRect(
        x + inset,
        y + topInset,
        width - inset * 2,
        height - topInset - inset
    );
    context.restore();
}

function createSeededRandom(seed) {
    let state = (Number(seed) || 1) >>> 0;
    return () => {
        state = (state * 1664525 + 1013904223) >>> 0;
        return state / 0x100000000;
    };
}

function drawGoldenDust(context, x, y, width, height, layout, seed, settings) {
    const random = createSeededRandom(seed);
    const scale = Math.min(layout.cellWidth / 320, settings.maxScale);
    const spread = Math.min(
        layout.gap * settings.maxGapFraction,
        settings.maxSpread * scale
    );

    context.save();
    context.lineCap = "round";
    for (let index = 0; index < settings.count; index += 1) {
        const edge = Math.floor(random() * 4);
        const along = random();
        const drift = spread * (settings.minDrift + random() * settings.driftRange);
        const outward = spread * (settings.minOutward + random() * settings.outwardRange);
        let originX;
        let originY;
        let normalX = 0;
        let normalY = 0;

        if (edge === 0) {
            originX = x + along * width;
            originY = y;
            normalY = -1;
        } else if (edge === 1) {
            originX = x + width;
            originY = y + along * height;
            normalX = 1;
        } else if (edge === 2) {
            originX = x + along * width;
            originY = y + height;
            normalY = 1;
        } else {
            originX = x;
            originY = y + along * height;
            normalX = -1;
        }

        const distance = outward + drift * settings.distanceDriftRatio;
        const endX = originX + normalX * outward + settings.windX * drift;
        const endY = originY + normalY * outward + settings.windY * drift;
        const radius = Math.max(
            settings.minimumRadius,
            (settings.baseRadius + random() * settings.radiusRange) * scale
        );
        const alpha = settings.minimumAlpha + random() * settings.alphaRange;
        const gold = settings.colors[Math.floor(random() * settings.colors.length)];

        context.save();
        context.globalAlpha = alpha;
        context.shadowColor = settings.glowColor;
        context.shadowBlur = Math.max(settings.minimumGlow, radius * settings.glowRatio);
        context.fillStyle = gold;
        context.beginPath();
        context.ellipse(
            endX,
            endY,
            radius * (settings.ellipseWidthBase + random() * settings.ellipseWidthRange),
            radius * (settings.ellipseHeightBase + random() * settings.ellipseHeightRange),
            settings.ellipseAngle,
            0,
            Math.PI * 2
        );
        context.fill();
        context.restore();

        if (index % settings.trailEvery === 0) {
            const trailLength = Math.min(
                settings.trailLength * scale,
                distance * settings.trailDistanceRatio
            );
            context.save();
            context.globalAlpha = alpha * settings.trailAlphaRatio;
            context.strokeStyle = settings.trailColor;
            context.shadowColor = settings.trailGlowColor;
            context.shadowBlur = Math.max(1, radius * settings.trailGlowRatio);
            context.lineWidth = Math.max(
                settings.minimumTrailWidth,
                radius * settings.trailWidthRatio
            );
            context.beginPath();
            context.moveTo(
                endX - trailLength * settings.windX,
                endY - trailLength * settings.windY
            );
            context.lineTo(endX, endY);
            context.stroke();
            context.restore();
        }
    }
    context.restore();
}

function drawHeaderGoldenFlow(context, width, height, scale, seed, settings) {
    const random = createSeededRandom(seed);
    const particleCount = Math.round(settings.count * Math.min(scale, settings.maxScale));
    const flowPhase = random() * Math.PI * 2;
    const flowCenterY = height * settings.centerYRatio;
    const flowBandHeight = height * settings.bandHeight;

    context.save();
    context.lineCap = "round";
    for (let index = 0; index < particleCount; index += 1) {
        const progress = random();
        const x = progress * width;
        const centerY = flowCenterY
            + Math.sin(progress * Math.PI * settings.waveCount + flowPhase)
                * height * settings.waveAmplitude
            - progress * height * settings.rise;
        const y = centerY + (random() - 0.5) * flowBandHeight;
        const radius = Math.max(
            settings.minimumRadius,
            (settings.baseRadius + random() * settings.radiusRange) * scale
        );
        const alpha = settings.minimumAlpha + random() * settings.alphaRange;
        const color = settings.colors[Math.floor(random() * settings.colors.length)];

        context.save();
        context.globalAlpha = alpha;
        context.shadowColor = settings.glowColor;
        context.shadowBlur = Math.max(settings.minimumGlow, radius * settings.glowRatio);
        context.fillStyle = color;
        context.beginPath();
        context.ellipse(
            x,
            y,
            radius * (settings.ellipseWidthBase + random() * settings.ellipseWidthRange),
            radius * (settings.ellipseHeightBase + random() * settings.ellipseHeightRange),
            settings.ellipseAngle,
            0,
            Math.PI * 2
        );
        context.fill();
        context.restore();

        if (index % settings.trailEvery === 0) {
            const trailLength = (
                settings.trailBaseLength + random() * settings.trailRange
            ) * scale;
            context.save();
            context.globalAlpha = alpha * settings.trailAlphaRatio;
            context.strokeStyle = settings.trailColor;
            context.shadowColor = settings.trailGlowColor;
            context.shadowBlur = Math.max(1, radius * settings.trailGlowRatio);
            context.lineWidth = Math.max(
                settings.minimumTrailWidth,
                radius * settings.trailWidthRatio
            );
            context.beginPath();
            context.moveTo(
                x - trailLength,
                y + trailLength * settings.trailAngle
            );
            context.lineTo(x, y);
            context.stroke();
            context.restore();
        }
    }
    context.restore();
}
