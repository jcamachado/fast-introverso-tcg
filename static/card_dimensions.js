// Standard Pokémon card measurements from:
// https://mlmeasurement.com/pokemon-card-dimensions/
(function (global) {
    const widthMm = 63.5;
    const heightMm = 88.9;

    global.POKEMON_CARD_DIMENSIONS = Object.freeze({
        widthMm,
        heightMm,
        cornerRadiusMm: 3.2,
        aspectRatio: widthMm / heightMm,
        // Detection limits for perspective, screen tilt, and tiny outlines.
        maxDetectionAspectRatioError: 0.05,
        maxScreenRotationDegrees: 10,
        minOutlineDimensionPx: 50,
        cropOutputWidthPx: 500,
        cropOutputHeightPx: 700
    });
})(globalThis);
