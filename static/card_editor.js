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

    function normalizeTotalValue(value) {
        const text = String(value || "").trim();
        return /^\d+$/.test(text) ? String(Number(text)) : text;
    }

    let setSuggestionDocumentListenerBound = false;

    function bindSetSuggestionDocumentListener() {
        if (setSuggestionDocumentListenerBound) return;
        setSuggestionDocumentListenerBound = true;
        document.addEventListener("click", (event) => {
            document.querySelectorAll(
                ".card-editor-set-suggestions:not([hidden])"
            ).forEach((suggestions) => {
                if (suggestions.parentElement?.contains(event.target)) return;
                suggestions.hidden = true;
                suggestions.replaceChildren();
                suggestions.parentElement
                    ?.querySelector("#set-name")
                    ?.setAttribute("aria-expanded", "false");
            });
        });
    }

    function initializeSetAutocomplete(root) {
        const setNameInput = root.querySelector("#set-name");
        const setCodeInput = root.querySelector("#set-code");
        const setTotalInput = root.querySelector("#total-number");
        const releaseYearInput = root.querySelector("#release-year");
        const setNameDatalist = root.querySelector("#card-set-name-options");
        const setCodeDatalist = root.querySelector("#card-set-code-options");
        const setNameSuggestions = root.querySelector("#set-name-suggestions");
        const setArtworkPanel = root.querySelector("[data-card-set-artwork]");
        const setArtworkLogo = setArtworkPanel?.querySelector("[data-set-artwork-logo]");
        const setArtworkIcon = setArtworkPanel?.querySelector("[data-set-artwork-icon]");
        const setNameOptions = Array.from(
            root.querySelectorAll("#card-set-name-options option")
        );
        const setCodeOptions = Array.from(
            root.querySelectorAll("#card-set-code-options option")
        );
        if (!setNameInput || !setCodeInput) return;

        let autoFilledValues = null;
        let suggestedSetOptions = [];
        let activeSuggestionIndex = -1;

        function showSetArtwork(option) {
            if (!setArtworkPanel) return;
            const logo = option?.dataset.setLogo || "";
            const icon = option?.dataset.setIcon || "";
            if (setArtworkLogo) {
                setArtworkLogo.hidden = !logo;
                if (logo) setArtworkLogo.src = logo;
                else setArtworkLogo.removeAttribute("src");
            }
            if (setArtworkIcon) {
                setArtworkIcon.hidden = !icon;
                if (icon) setArtworkIcon.src = icon;
                else setArtworkIcon.removeAttribute("src");
            }
            setArtworkPanel.hidden = !logo && !icon;
            if (option) {
                setArtworkPanel.setAttribute(
                    "aria-label",
                    `${option.value} set artwork`
                );
            }
        }

        function filterOptionsByTotal(options, datalist, total) {
            if (!datalist) return;
            const expectedTotal = normalizeTotalValue(total);
            datalist.replaceChildren(
                ...options.filter((option) => (
                    !expectedTotal
                    || normalizeTotalValue(option.dataset.displayTotal || "") === expectedTotal
                ))
            );
        }

        function applyTotalSuggestionFilter() {
            const total = setTotalInput ? setTotalInput.value : "";
            filterOptionsByTotal(setNameOptions, setNameDatalist, total);
            filterOptionsByTotal(setCodeOptions, setCodeDatalist, total);
            if (setNameSuggestions && !setNameSuggestions.hidden) {
                renderSetSuggestions();
            }
        }

        function matchingSetNameOptions() {
            const expectedTotal = normalizeTotalValue(
                setTotalInput ? setTotalInput.value : ""
            );
            const byTotal = setNameOptions.filter((option) => (
                !expectedTotal
                || normalizeTotalValue(option.dataset.displayTotal || "") === expectedTotal
            ));
            const query = normalizeSetValue(setNameInput.value);
            if (!query) return byTotal;
            return byTotal.filter((option) => (
                normalizeSetValue(option.value).includes(query)
                || normalizeSetValue(option.dataset.setCode || "").includes(query)
            ));
        }

        function setSuggestionMeta(option) {
            const parts = [];
            if (option.dataset.setCode) parts.push(option.dataset.setCode);
            if (option.dataset.displayTotal) {
                parts.push(`${option.dataset.displayTotal} cards`);
            }
            if (option.dataset.releaseYear) parts.push(option.dataset.releaseYear);
            return parts.join(" · ");
        }

        function hideSetSuggestions() {
            if (!setNameSuggestions) return;
            setNameSuggestions.hidden = true;
            setNameSuggestions.replaceChildren();
            suggestedSetOptions = [];
            activeSuggestionIndex = -1;
            setNameInput.setAttribute("aria-expanded", "false");
        }

        function updateActiveSuggestion() {
            if (!setNameSuggestions) return;
            Array.from(setNameSuggestions.children).forEach((child, index) => {
                child.classList?.toggle("is-active", index === activeSuggestionIndex);
            });
            setNameSuggestions.children[activeSuggestionIndex]?.scrollIntoView?.({
                block: "nearest"
            });
        }

        function selectSetSuggestion(option) {
            setNameInput.value = option.value;
            setCatalogValues(option, "name");
            hideSetSuggestions();
        }

        function renderSetSuggestions() {
            if (!setNameSuggestions) return;
            suggestedSetOptions = matchingSetNameOptions();
            activeSuggestionIndex = suggestedSetOptions.length ? 0 : -1;
            setNameSuggestions.replaceChildren();

            if (!suggestedSetOptions.length) {
                const expectedTotal = normalizeTotalValue(
                    setTotalInput ? setTotalInput.value : ""
                );
                const empty = document.createElement("div");
                empty.className = "card-editor-set-suggestion-meta";
                empty.textContent = expectedTotal && normalizeSetValue(setNameInput.value)
                    ? "No matching sets"
                    : expectedTotal
                        ? `No sets with ${expectedTotal} cards`
                        : "No matching sets";
                setNameSuggestions.append(empty);
            } else {
                suggestedSetOptions.forEach((option, index) => {
                    const suggestion = document.createElement("button");
                    suggestion.type = "button";
                    suggestion.className = "card-editor-set-suggestion"
                        + (index === activeSuggestionIndex ? " is-active" : "");
                    suggestion.setAttribute("role", "option");
                    suggestion.dataset.setNameValue = option.value;

                    const artwork = document.createElement("span");
                    artwork.className = "card-editor-set-suggestion-artwork";
                    if (option.dataset.setLogo) {
                        const logo = document.createElement("img");
                        logo.className = "card-editor-set-suggestion-logo";
                        logo.src = option.dataset.setLogo;
                        logo.loading = "lazy";
                        logo.decoding = "async";
                        logo.alt = "";
                        logo.setAttribute("aria-hidden", "true");
                        artwork.append(logo);
                    }
                    if (option.dataset.setIcon) {
                        const icon = document.createElement("img");
                        icon.className = "card-editor-set-suggestion-icon";
                        icon.src = option.dataset.setIcon;
                        icon.loading = "lazy";
                        icon.decoding = "async";
                        icon.alt = "";
                        icon.setAttribute("aria-hidden", "true");
                        artwork.append(icon);
                    }

                    const copy = document.createElement("span");
                    copy.className = "card-editor-set-suggestion-copy";
                    const name = document.createElement("span");
                    name.className = "card-editor-set-suggestion-name";
                    name.textContent = option.value;
                    const meta = document.createElement("span");
                    meta.className = "card-editor-set-suggestion-meta";
                    meta.textContent = setSuggestionMeta(option);
                    copy.append(name, meta);
                    suggestion.append(artwork, copy);
                    suggestion.addEventListener("mousedown", (event) => {
                        event.preventDefault();
                        selectSetSuggestion(option);
                    });
                    suggestion.addEventListener("click", () => {
                        selectSetSuggestion(option);
                    });
                    setNameSuggestions.append(suggestion);
                });
            }
            setNameSuggestions.hidden = false;
            setNameInput.setAttribute("aria-expanded", "true");
        }

        function showSetSuggestions() {
            applyTotalSuggestionFilter();
            renderSetSuggestions();
        }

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
            showSetArtwork(option);
            autoFilledValues = {
                name: setNameInput.value,
                code: setCodeInput.value,
                total: setTotalInput?.value || "",
                releaseYear: releaseYearInput?.value || ""
            };
            applyTotalSuggestionFilter();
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
            applyTotalSuggestionFilter();
        }

        function syncCodeFromName() {
            const name = normalizeSetValue(setNameInput.value);
            const option = setNameOptions.find(
                (candidate) => normalizeSetValue(candidate.value) === name
            );
            if (option) {
                setCatalogValues(option, "name");
                hideSetSuggestions();
                return;
            }
            showSetArtwork(null);
            if (
                autoFilledValues
                && name !== normalizeSetValue(autoFilledValues.name)
            ) {
                clearPreviousAutofill();
            }
            if (setNameSuggestions && document.activeElement === setNameInput) {
                renderSetSuggestions();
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

        if (setNameSuggestions) {
            setNameInput.removeAttribute("list");
        }
        const initialSetName = normalizeSetValue(setNameInput.value);
        const initialSetOption = setNameOptions.find(
            (option) => normalizeSetValue(option.value) === initialSetName
        );
        if (initialSetOption) showSetArtwork(initialSetOption);

        setNameInput.addEventListener("input", syncCodeFromName);
        setNameInput.addEventListener("change", syncCodeFromName);
        setNameInput.addEventListener("focus", showSetSuggestions);
        setNameInput.addEventListener("click", showSetSuggestions);
        setNameInput.addEventListener("keydown", (event) => {
            if (!setNameSuggestions) return;
            if (event.key === "ArrowDown") {
                event.preventDefault();
                if (setNameSuggestions.hidden) {
                    showSetSuggestions();
                } else if (suggestedSetOptions.length) {
                    activeSuggestionIndex = Math.min(
                        activeSuggestionIndex + 1,
                        suggestedSetOptions.length - 1
                    );
                    updateActiveSuggestion();
                }
            } else if (event.key === "ArrowUp") {
                event.preventDefault();
                if (suggestedSetOptions.length) {
                    activeSuggestionIndex = Math.max(activeSuggestionIndex - 1, 0);
                    updateActiveSuggestion();
                }
            } else if (event.key === "Enter") {
                if (
                    !setNameSuggestions.hidden
                    && suggestedSetOptions[activeSuggestionIndex]
                ) {
                    event.preventDefault();
                    selectSetSuggestion(suggestedSetOptions[activeSuggestionIndex]);
                }
            } else if (event.key === "Escape") {
                hideSetSuggestions();
            }
        });
        setNameInput.addEventListener("focusout", (event) => {
            if (!setNameSuggestions?.contains(event.relatedTarget)) {
                hideSetSuggestions();
            }
        });
        bindSetSuggestionDocumentListener();
        setCodeInput.addEventListener("input", syncNameFromCode);
        setCodeInput.addEventListener("change", syncNameFromCode);
        setCodeInput.addEventListener("focus", applyTotalSuggestionFilter);
        setCodeInput.addEventListener("click", applyTotalSuggestionFilter);
        if (setTotalInput) {
            setTotalInput.addEventListener("input", applyTotalSuggestionFilter);
            setTotalInput.addEventListener("change", applyTotalSuggestionFilter);
        }
        applyTotalSuggestionFilter();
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

    const LOWERCASE_CARD_NAME_WORDS = new Set([
        "a", "an", "and", "at", "da", "das", "de", "del", "do", "dos",
        "for", "in", "la", "le", "of", "on", "or", "the", "to", "van", "von"
    ]);

    function cardFilenameStem(filename) {
        const basename = String(filename || "")
            .replace(/\\/g, "/")
            .split("/")
            .pop() || "";
        const stem = basename
            .replace(/\.[A-Za-z0-9]*[A-Za-z][A-Za-z0-9]*$/, "")
            .replace(/\s*\(\d+\)$/, "");
        return stem.replace(/^\d{8}[_-]\d{6}[_-]/, "");
    }

    function parseCardFilename(filename) {
        const stem = cardFilenameStem(filename)
            .replace(/[–—]/g, "-")
            .replace(/\s+/g, " ")
            .trim();
        if (!stem) return null;

        const fullMatch = stem.match(
            /^(.+?)[\s_]*(\d+)\s*[_-]\s*(\d+)(?:[\s_]+(\d+(?:[.,]\d+)?))?$/
        );
        if (fullMatch) {
            const name = fullMatch[1].trim();
            if (!name) return null;
            return {
                name,
                number: fullMatch[2],
                total: fullMatch[3],
                price: fullMatch[4] ? fullMatch[4].replace(",", ".") : null
            };
        }

        const numberMatch = stem.match(/^(.+?)[\s_]+(\d+)$/);
        if (numberMatch) {
            const name = numberMatch[1].trim();
            if (!name) return null;
            return {
                name,
                number: numberMatch[2],
                total: null,
                price: null
            };
        }

        return {
            name: stem,
            number: null,
            total: null,
            price: null
        };
    }

    function normalizePokemonLookupName(name) {
        return normalizePokemonName(String(name || ""))
            .replace(/[.'’_\-:/]+/g, " ")
            .replace(/\s+/g, " ")
            .trim();
    }

    function titleCaseCardNameWord(word) {
        return String(word || "").replace(
            /[A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’][A-Za-zÀ-ÖØ-öø-ÿ]+)?/g,
            (part) => part.charAt(0).toLocaleUpperCase()
                + part.slice(1).toLocaleLowerCase()
        );
    }

    function formatDetectedCardName(rawName, pokemonNames) {
        const lookup = new Map();
        const entries = [];
        for (const pokemonName of pokemonNames) {
            const canonical = String(pokemonName || "").trim();
            const key = normalizePokemonLookupName(canonical);
            if (!canonical || !key) continue;
            if (!lookup.has(key)) {
                lookup.set(key, canonical);
                entries.push({ key, canonical });
            }
        }
        entries.sort((left, right) => right.key.length - left.key.length);

        const spacedName = String(rawName || "")
            .replace(/_/g, " ")
            .replace(/\s+/g, " ")
            .trim();
        const fullKey = normalizePokemonLookupName(spacedName);
        if (lookup.has(fullKey)) {
            return { name: lookup.get(fullKey), matched: true };
        }

        const words = spacedName.split(" ").filter(Boolean);
        const formattedWords = [];
        let matchedName = false;
        let index = 0;
        while (index < words.length) {
            let matchedEntry = null;
            for (const entry of entries) {
                const entryWords = entry.key.split(" ");
                if (index + entryWords.length > words.length) continue;
                const candidateKey = words
                    .slice(index, index + entryWords.length)
                    .map((word) => normalizePokemonLookupName(word))
                    .join(" ");
                if (candidateKey === entry.key) {
                    matchedEntry = entry;
                    break;
                }
            }
            if (matchedEntry) {
                formattedWords.push(matchedEntry.canonical);
                matchedName = true;
                index += matchedEntry.key.split(" ").length;
                continue;
            }
            const word = words[index];
            const lowerWord = word.toLocaleLowerCase();
            if (
                formattedWords.length > 0
                && LOWERCASE_CARD_NAME_WORDS.has(lowerWord)
            ) {
                formattedWords.push(lowerWord);
            } else {
                formattedWords.push(titleCaseCardNameWord(word));
            }
            index += 1;
        }
        return { name: formattedWords.join(" "), matched: matchedName };
    }

    function setDetectedFieldValue(root, selector, value) {
        const input = root.querySelector(selector);
        if (!input) return;
        input.value = value;
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.dispatchEvent(new Event("change", { bubbles: true }));
    }

    function updateCardFilenameDetectionStatus(root, detected) {
        const status = root.querySelector(
            "#cardFilenameDetectionStatus, #detectCardStatus"
        ) || document.querySelector(
            "#cardFilenameDetectionStatus, #detectCardStatus"
        );
        if (!status) return;
        status.textContent = detected
            ? "Detected card details from filename."
            : "Could not detect card details from the image filename.";
    }

    function applyCardFilenameDetection(root, filename) {
        const parsed = parseCardFilename(filename);
        if (!parsed) {
            updateCardFilenameDetectionStatus(root, false);
            return false;
        }

        const pokemonNames = Array.from(
            root.querySelectorAll("#pokemon-name-options option")
        ).map((option) => option.value);
        const formatted = formatDetectedCardName(parsed.name, pokemonNames);
        const hasFullNumbers = parsed.number !== null && parsed.total !== null;
        if (!hasFullNumbers && !formatted.matched) {
            updateCardFilenameDetectionStatus(root, false);
            return false;
        }

        setDetectedFieldValue(root, "#card-name", formatted.name);
        if (parsed.number !== null) {
            setDetectedFieldValue(root, "#number-in-set", parsed.number);
        }
        if (parsed.total !== null) {
            setDetectedFieldValue(root, "#total-number", parsed.total);
        }
        if (parsed.price !== null) {
            setDetectedFieldValue(root, "#value", parsed.price);
        }
        updateCardFilenameDetectionStatus(root, true);
        return true;
    }

    function applyCardFilenameOrNameDetection(root, filename) {
        if (applyCardFilenameDetection(root, filename)) return true;
        const cardName = root.querySelector("#card-name")?.value || "";
        if (cardName.trim()) {
            return applyCardFilenameDetection(root, cardName);
        }
        return false;
    }

    function initializeCardFilenameDetection(root) {
        const autoDetect = Boolean(
            root.matches?.("[data-card-filename-detect-on-upload]")
            || root.querySelector?.("[data-card-filename-detect-on-upload]")
        );
        const fileInputs = root.querySelectorAll(
            'input[type="file"][name="picture"], [data-card-filename-detect]'
        );
        for (const input of fileInputs) {
            if (!autoDetect) continue;
            input.addEventListener("change", () => {
                const file = input.files && input.files[0];
                if (file) applyCardFilenameOrNameDetection(root, file.name);
            });
        }

        const detectButton = root.querySelector("#detectCardButton");
        if (!detectButton) return;
        detectButton.addEventListener("click", () => {
            const frontInput = root.querySelector(
                'input[type="file"][name="picture"]'
            );
            const selectedFile = frontInput?.files?.[0];
            const nameField = root.querySelector("#pictureFileName");
            const filename = selectedFile?.name || nameField?.value || "";
            applyCardFilenameOrNameDetection(root, filename);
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
        initializeCardFilenameDetection(root);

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

    window.applyCardFilenameDetection = applyCardFilenameDetection;
    window.initializeCardEditor = initializeCardEditor;

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", () => initializeCardEditor(document));
    } else {
        initializeCardEditor(document);
    }
})();
