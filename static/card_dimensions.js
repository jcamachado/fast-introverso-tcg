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
        // Allow limited camera perspective distortion while rejecting
        // rectangles that are unlikely to be a standard card.
        maxDetectionAspectRatioError: 0.12,
        cropOutputWidthPx: 500,
        cropOutputHeightPx: 700
    });
})(globalThis);
