(function () {
    function normalizePokemonName(name) {
        return name.normalize("NFKD")
            .replace(/[\u0300-\u036f]/g, "")
            .replace(/[\u2018\u2019]/g, "'")
            .trim()
            .replace(/\s+/g, " ")
            .toLowerCase();
    }

    function pokemonIdsInName(cardName, pokemonOptions) {
        const haystack = normalizePokemonName(cardName);
        if (!haystack) return [];

        const matches = [];
        for (const pokemon of pokemonOptions) {
            if (!pokemon.name) continue;
            let start = haystack.indexOf(pokemon.name);
            while (start !== -1) {
                matches.push({
                    id: pokemon.id,
                    start,
                    end: start + pokemon.name.length
                });
                start = haystack.indexOf(pokemon.name, start + 1);
            }
        }

        const ids = new Set();
        for (const match of matches) {
            const containedInLongerName = matches.some((other) =>
                other.start <= match.start
                && match.end <= other.end
                && (other.end - other.start) > (match.end - match.start)
            );
            if (!containedInLongerName) ids.add(match.id);
        }
        return [...ids].sort((left, right) => Number(left) - Number(right));
    }

    function normalizeSetValue(value) {
        return String(value || "").trim().toLocaleLowerCase();
    }

    function initializeSetAutocomplete(root) {
        const setNameInput = root.querySelector("#set-name");
        const setCodeInput = root.querySelector("#set-code");
        const setTotalInput = root.querySelector("#total-number");
        const releaseYearInput = root.querySelector("#release-year");
        const setNameOptions = Array.from(
            root.querySelectorAll("#card-set-name-options option")
        );
        const setCodeOptions = Array.from(
            root.querySelectorAll("#card-set-code-options option")
        );
        if (!setNameInput || !setCodeInput) return;

        let autoFilledValues = null;

        function setCatalogValues(option, source) {
            if (source === "name") {
                setCodeInput.value = option.dataset.setCode || "";
            } else {
                setNameInput.value = option.dataset.setName || "";
            }
            if (setTotalInput) {
                setTotalInput.value = option.dataset.displayTotal || "";
            }
            if (releaseYearInput) {
                releaseYearInput.value = option.dataset.releaseYear || "";
            }
            autoFilledValues = {
                name: setNameInput.value,
                code: setCodeInput.value,
                total: setTotalInput?.value || "",
                releaseYear: releaseYearInput?.value || ""
            };
        }

        function clearPreviousAutofill() {
            if (!autoFilledValues) return;
            if (setCodeInput.value === autoFilledValues.code) setCodeInput.value = "";
            if (
                setTotalInput
                && setTotalInput.value === autoFilledValues.total
            ) {
                setTotalInput.value = "";
            }
            if (
                releaseYearInput
                && releaseYearInput.value === autoFilledValues.releaseYear
            ) {
                releaseYearInput.value = "";
            }
            if (setNameInput.value === autoFilledValues.name) setNameInput.value = "";
            autoFilledValues = null;
        }

        function syncCodeFromName() {
            const name = normalizeSetValue(setNameInput.value);
            const option = setNameOptions.find(
                (candidate) => normalizeSetValue(candidate.value) === name
            );
            if (option) {
                setCatalogValues(option, "name");
            } else if (
                autoFilledValues
                && name !== normalizeSetValue(autoFilledValues.name)
            ) {
                clearPreviousAutofill();
            }
        }

        function syncNameFromCode() {
            const code = normalizeSetValue(setCodeInput.value);
            const matchingOptions = setCodeOptions.filter(
                (candidate) => normalizeSetValue(candidate.value) === code
            );
            const currentName = normalizeSetValue(setNameInput.value);
            const option = matchingOptions.find(
                (candidate) => normalizeSetValue(candidate.dataset.setName) === currentName
            ) || matchingOptions[0];
            if (option) {
                setCatalogValues(option, "code");
            } else if (
                autoFilledValues
                && code !== normalizeSetValue(autoFilledValues.code)
            ) {
                clearPreviousAutofill();
            }
        }

        setNameInput.addEventListener("input", syncCodeFromName);
        setNameInput.addEventListener("change", syncCodeFromName);
        setCodeInput.addEventListener("input", syncNameFromCode);
        setCodeInput.addEventListener("change", syncNameFromCode);
    }

    function initializeCardGroupsPicker(root) {
        const picker = root.querySelector("[data-card-groups-picker]");
        if (!picker) return;

        const search = picker.querySelector("[data-card-group-search]");
        const tags = picker.querySelector("[data-card-groups-tags]");
        const options = Array.from(
            picker.querySelectorAll("#card-group-options option")
        );
        if (!search || !tags) return;

        function addGroup(option) {
            const groupId = option?.dataset.groupId;
            const groupName = option?.value;
            if (!groupId || !groupName) return;
            if (tags.querySelector(`[data-card-group-tag][data-group-id="${groupId}"]`)) {
                search.value = "";
                return;
            }

            const tag = document.createElement("span");
            tag.className = "card-group-tag";
            tag.dataset.cardGroupTag = "";
            tag.dataset.groupId = groupId;

            const name = document.createElement("span");
            name.textContent = groupName;
            tag.append(name);

            const remove = document.createElement("button");
            remove.type = "button";
            remove.dataset.removeCardGroup = groupId;
            remove.setAttribute("aria-label", `Remove ${groupName} group`);
            remove.textContent = "×";
            tag.append(remove);
            tags.append(tag);

            const hidden = document.createElement("input");
            hidden.type = "hidden";
            hidden.name = "group_ids";
            hidden.value = groupId;
            hidden.dataset.cardGroupId = groupId;
            tags.append(hidden);
            search.value = "";
        }

        function addCurrentSearch() {
            const value = search.value.trim().toLocaleLowerCase();
            if (!value) return;
            const option = options.find(
                (candidate) => candidate.value.trim().toLocaleLowerCase() === value
            );
            if (option) addGroup(option);
        }

        search.addEventListener("change", addCurrentSearch);
        search.addEventListener("keydown", (event) => {
            if (event.key !== "Enter") return;
            event.preventDefault();
            addCurrentSearch();
        });
        tags.addEventListener("click", (event) => {
            const remove = event.target.closest("[data-remove-card-group]");
            if (!remove) return;
            const groupId = remove.dataset.removeCardGroup;
            tags.querySelector(
                `[data-card-group-tag][data-group-id="${groupId}"]`
            )?.remove();
            tags.querySelector(
                `[data-card-group-id="${groupId}"]`
            )?.remove();
        });
    }

    function initializeLanguagePicker(root) {
        const picker = root.querySelector("[data-language-picker]");
        if (!picker) return;

        const input = picker.querySelector('input[name="language"]');
        const toggle = picker.querySelector(".language-picker-toggle");
        const menu = picker.querySelector(".language-picker-menu");
        const flag = toggle?.querySelector(".language-flag-preview");
        const emoji = toggle?.querySelector(".language-emoji-preview");
        const placeholder = toggle?.querySelector(".language-picker-placeholder");
        const options = Array.from(picker.querySelectorAll(".language-picker-option"));
        if (!input || !toggle || !menu) return;

        function applyValue(value) {
            const selected = options.find((option) => option.dataset.value === value);
            const flagSrc = selected?.dataset.flag || "";
            const emojiValue = selected?.dataset.emoji || "";

            if (flag) {
                flag.hidden = !flagSrc;
                if (flagSrc) {
                    flag.src = flagSrc;
                    flag.alt = "";
                } else {
                    flag.removeAttribute("src");
                }
            }
            if (emoji) {
                emoji.textContent = emojiValue;
                emoji.hidden = Boolean(flagSrc) || !emojiValue;
            }
            if (placeholder) {
                placeholder.hidden = Boolean(flagSrc || emojiValue);
            }

            for (const option of options) {
                const isSelected = option === selected;
                option.classList.toggle("is-selected", isSelected);
                option.setAttribute("aria-selected", String(isSelected));
            }

            toggle.title = selected?.dataset.mnemonic || "Select card language";
            toggle.setAttribute(
                "aria-label",
                selected?.dataset.mnemonic
                    ? `Card language: ${selected.dataset.mnemonic}`
                    : "Select card language"
            );
        }

        function closeMenu() {
            menu.hidden = true;
            toggle.setAttribute("aria-expanded", "false");
        }

        function openMenu() {
            menu.hidden = false;
            toggle.setAttribute("aria-expanded", "true");
            const rect = toggle.getBoundingClientRect();
            menu.classList.toggle(
                "opens-up",
                window.innerHeight - rect.bottom < 280 && rect.top > 280
            );
        }

        toggle.addEventListener("click", () => {
            if (menu.hidden) {
                openMenu();
            } else {
                closeMenu();
            }
        });

        for (const option of options) {
            option.addEventListener("click", () => {
                input.value = option.dataset.value || "";
                applyValue(input.value);
                closeMenu();
                toggle.focus();
            });
        }

        picker.addEventListener("keydown", (event) => {
            if (event.key !== "Escape") return;
            closeMenu();
            toggle.focus();
        });

        const handleDocumentClick = (event) => {
            if (!picker.isConnected) {
                document.removeEventListener("click", handleDocumentClick);
                return;
            }
            if (!picker.contains(event.target)) closeMenu();
        };
        document.addEventListener("click", handleDocumentClick);

        applyValue(input.value);
    }

    function initializeEnergyPickers(root) {
        for (const picker of root.querySelectorAll("[data-energy-picker]")) {
            const input = picker.querySelector('input[type="hidden"]');
            const toggle = picker.querySelector(".energy-picker-toggle");
            const menu = picker.querySelector(".energy-picker-menu");
            const toggleIcons = toggle?.querySelector(".energy-picker-toggle-icons");
            const toggleText = toggle?.querySelector(".energy-picker-toggle-text");
            const options = Array.from(picker.querySelectorAll(".energy-picker-option"));
            if (!input || !toggle || !menu) continue;

            function applyValue(value) {
                input.value = value || "";
                const selected = options.find(
                    (option) => option.dataset.value === input.value
                );
                if (toggleIcons) {
                    toggleIcons.replaceChildren();
                    if (selected) {
                        for (const image of selected.querySelectorAll("img")) {
                            toggleIcons.append(image.cloneNode());
                        }
                    }
                }
                if (toggleText) {
                    toggleText.textContent = selected?.dataset.label || "None";
                }
                for (const option of options) {
                    const isSelected = option === selected;
                    option.classList.toggle("is-selected", isSelected);
                    option.setAttribute("aria-selected", String(isSelected));
                }
                toggle.title = selected?.dataset.label || "None";
            }

            function closeMenu() {
                menu.hidden = true;
                toggle.setAttribute("aria-expanded", "false");
            }

            function openMenu() {
                menu.hidden = false;
                toggle.setAttribute("aria-expanded", "true");
                const rect = toggle.getBoundingClientRect();
                menu.classList.toggle(
                    "opens-up",
                    window.innerHeight - rect.bottom < 280 && rect.top > 280
                );
            }

            toggle.addEventListener("click", () => {
                if (menu.hidden) {
                    openMenu();
                } else {
                    closeMenu();
                }
            });

            for (const option of options) {
                option.addEventListener("click", () => {
                    if (option.getAttribute("aria-disabled") === "true") return;
                    applyValue(option.dataset.value || "");
                    closeMenu();
                    toggle.focus();
                });
            }

            picker.addEventListener("keydown", (event) => {
                if (event.key !== "Escape") return;
                closeMenu();
                toggle.focus();
            });

            const handleDocumentClick = (event) => {
                if (!picker.isConnected) {
                    document.removeEventListener("click", handleDocumentClick);
                    return;
                }
                if (!picker.contains(event.target)) closeMenu();
            };
            document.addEventListener("click", handleDocumentClick);

            picker.energyPickerRefresh = applyValue;
            applyValue(input.value);
        }
    }

    function initializeImagePreview(root) {
        const image = root.querySelector("[data-card-image-preview]");
        if (!image) return;

        const lightbox = document.createElement("div");
        lightbox.className = "card-editor-image-lightbox";
        lightbox.hidden = true;
        lightbox.setAttribute("role", "dialog");
        lightbox.setAttribute("aria-modal", "true");
        lightbox.setAttribute("aria-label", "Enlarged card image");

        const previewImage = document.createElement("img");
        previewImage.className = "card-editor-image-lightbox-img";
        previewImage.alt = image.alt || "Enlarged card image";
        lightbox.append(previewImage);

        const closeButton = document.createElement("button");
        closeButton.type = "button";
        closeButton.className = "card-editor-image-lightbox-close";
        closeButton.textContent = "\u00d7";
        closeButton.setAttribute("aria-label", "Close image preview");
        lightbox.append(closeButton);

        // Keep the overlay inside the editor root (the form in the modal,
        // the body on the standalone page) so it stays within any open
        // Bootstrap modal's focus trap.
        const host = root.nodeType === Node.ELEMENT_NODE ? root : document.body;
        let previousOverflow = "";

        function openPreview() {
            previewImage.src = image.currentSrc || image.src;
            host.append(lightbox);
            lightbox.hidden = false;
            previousOverflow = document.body.style.overflow;
            document.body.style.overflow = "hidden";
            closeButton.focus();
        }

        function closePreview() {
            lightbox.hidden = true;
            document.body.style.overflow = previousOverflow;
            if (image.isConnected) image.focus();
        }

        image.addEventListener("click", openPreview);
        image.addEventListener("keydown", (event) => {
            if (event.key !== "Enter" && event.key !== " ") return;
            event.preventDefault();
            openPreview();
        });
        lightbox.addEventListener("click", closePreview);
        lightbox.addEventListener("keydown", (event) => {
            if (event.key !== "Escape" || lightbox.hidden) return;
            // Capture-phase handling keeps Escape from also closing an
            // enclosing Bootstrap modal.
            event.stopPropagation();
            closePreview();
        }, true);
    }

    function initializeImageUpload(root) {
        for (const input of root.querySelectorAll("[data-card-image-upload]")) {
            const uploadGroup = input.closest(".card-editor-front-upload");
            const nameField = uploadGroup?.querySelector(
                "[data-card-image-upload-name]"
            );
            if (!nameField) continue;
            input.addEventListener("change", () => {
                const file = input.files && input.files[0];
                nameField.value = file ? file.name : "";
            });
        }
    }

    function initializeCardBackUpload(root) {
        const addBackButton = root.querySelector("#addCardBackButton");
        const backUpload = root.querySelector("[data-card-back-upload]");
        const backInput = backUpload?.querySelector(
            "[data-card-back-upload-input]"
        );
        if (!addBackButton || !backUpload || !backInput) return;

        addBackButton.addEventListener("click", () => {
            backUpload.hidden = false;
        });
        addBackButton.addEventListener("keydown", (event) => {
            if (event.key !== "Enter" && event.key !== " ") return;
            event.preventDefault();
            backUpload.hidden = false;
            backInput.click();
        });
    }

    function initializeCardEditor(root) {
        initializeLanguagePicker(root);
        initializeSetAutocomplete(root);
        initializeCardGroupsPicker(root);
        initializeEnergyPickers(root);
        initializeImagePreview(root);
        initializeImageUpload(root);
        initializeCardBackUpload(root);

        const cardTypeSelect = root.querySelector("#card-type");
        if (!cardTypeSelect) return;

        const cardTypeSections = root.querySelectorAll("[data-card-fields]");
        const pokemonNameInput = root.querySelector("#card-name");
        const pokedexIdIndicator = root.querySelector("#pokedex-id-indicator");
        const pokemonOptions = Array.from(
            root.querySelectorAll("#pokemon-name-options option")
        ).map((option) => ({
            id: option.dataset.pokedexId,
            name: normalizePokemonName(option.value)
        }));

        const displayNameInput = root.querySelector("#display-name");
        let displayNameManuallyEdited = Boolean(
            displayNameInput
            && displayNameInput.value
            && displayNameInput.value !== pokemonNameInput?.value
        );

        function syncDisplayNameFromCardName() {
            if (!pokemonNameInput || !displayNameInput) return;
            if (displayNameManuallyEdited) return;
            displayNameInput.value = pokemonNameInput.value;
        }

        if (displayNameInput) {
            displayNameInput.addEventListener("input", () => {
                displayNameManuallyEdited = Boolean(
                    displayNameInput.value
                    && displayNameInput.value !== pokemonNameInput?.value
                );
                if (!displayNameInput.value) {
                    syncDisplayNameFromCardName();
                }
            });
        }

        function updatePokedexIdIndicator() {
            if (!pokedexIdIndicator) return;
            const pokedexIds = cardTypeSelect.value === "pokemon" && pokemonNameInput
                ? pokemonIdsInName(pokemonNameInput.value, pokemonOptions)
                : [];
            if (!pokedexIds.length) {
                pokedexIdIndicator.textContent = "";
                pokedexIdIndicator.hidden = true;
                return;
            }
            pokedexIdIndicator.textContent = pokedexIds.map((id) => `#${id}`).join(", ");
            pokedexIdIndicator.hidden = false;
        }

        function updateCardTypeFields() {
            for (const section of cardTypeSections) {
                const visibleTypes = section.dataset.cardFields.split(",").map((type) => type.trim());
                const hidden = !visibleTypes.includes(cardTypeSelect.value);
                section.hidden = hidden;
                for (const field of section.querySelectorAll("input, select, textarea")) {
                    field.disabled = hidden;
                }
            }
            if (pokemonNameInput) {
                if (cardTypeSelect.value === "pokemon") {
                    pokemonNameInput.setAttribute("list", "pokemon-name-options");
                } else {
                    pokemonNameInput.removeAttribute("list");
                }
            }
            for (const picker of root.querySelectorAll("[data-energy-picker]")) {
                const rainbowAllowed = cardTypeSelect.value === "energy";
                for (const option of picker.querySelectorAll("[data-energy-only]")) {
                    option.hidden = !rainbowAllowed;
                    option.classList.toggle("is-disabled", !rainbowAllowed);
                    option.setAttribute("aria-disabled", String(!rainbowAllowed));
                }
                const input = picker.querySelector('input[type="hidden"]');
                if (!rainbowAllowed && input?.value === "Rainbow") {
                    picker.energyPickerRefresh?.("");
                }
            }
            updatePokedexIdIndicator();
        }

        const holoTypeSelect = root.querySelector("#holo-type");
        const holoPatternInput = root.querySelector("#holo-pattern");

        function updateHoloPatternState() {
            if (!holoPatternInput) return;
            holoPatternInput.disabled = !holoTypeSelect?.value;
        }

        if (holoTypeSelect) {
            holoTypeSelect.addEventListener("change", updateHoloPatternState);
        }
        updateHoloPatternState();

        cardTypeSelect.addEventListener("change", updateCardTypeFields);
        if (pokemonNameInput) {
            pokemonNameInput.addEventListener("input", updatePokedexIdIndicator);
            pokemonNameInput.addEventListener("change", updatePokedexIdIndicator);
            pokemonNameInput.addEventListener("input", syncDisplayNameFromCardName);
            pokemonNameInput.addEventListener("change", syncDisplayNameFromCardName);
        }
        updateCardTypeFields();
    }

    window.initializeCardEditor = initializeCardEditor;

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", () => initializeCardEditor(document));
    } else {
        initializeCardEditor(document);
    }
})();
