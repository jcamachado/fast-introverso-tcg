function formatCardValue(value) {
    const locale = document.documentElement.lang === "pt-BR" ? "pt-BR" : "en-US";
    return new Intl.NumberFormat(locale, {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(value);
}

function parseCardValue(value) {
    let normalized = value.trim().replace(/\s|R\$/g, "");
    if (document.documentElement.lang === "pt-BR") {
        normalized = normalized.replace(/\./g, "").replace(",", ".");
    } else {
        normalized = normalized.replace(/,/g, "");
    }

    if (!/^\d+(\.\d{1,2})?$/.test(normalized)) return null;
    const amount = Number(normalized);
    return Number.isFinite(amount) ? amount : null;
}

function setInlineStatus(status, message, saved = false) {
    status.textContent = message;
    status.classList.toggle("is-saved", saved);
    if (saved) {
        window.setTimeout(() => {
            status.textContent = "";
            status.classList.remove("is-saved");
        }, 850);
    }
}

document.querySelectorAll(".card-item").forEach((card) => {
    let cardId = card.dataset.id;
    const quantity = card.querySelector("[data-card-quantity]");
    const quantityButtons = Array.from(card.querySelectorAll("[data-quantity-step]"));
    const quantityStatus = card.querySelector("[data-quantity-status]");
    const valueInput = card.querySelector("[data-card-value]");
    const valueSave = card.querySelector("[data-value-save]");
    const valueStatus = card.querySelector("[data-value-status]");
    let savedValue = Number(valueInput.value);
    let valueDirty = false;
    let quantitySaving = false;
    let valueSaving = false;

    function formatValueInput() {
        const parsed = Number(valueInput.dataset.savedValue);
        if (Number.isFinite(parsed)) valueInput.value = formatCardValue(parsed);
    }

    function updateQuantityButtons() {
        quantityButtons.forEach((button) => {
            button.disabled = quantitySaving
                || (button.dataset.quantityStep === "-1" && Number(quantity.textContent) <= 0);
        });
    }

    async function changeQuantity(step) {
        if (quantitySaving) return;
        const nextQuantity = Number(quantity.textContent) + step;
        if (nextQuantity < 0) return;

        quantitySaving = true;
        updateQuantityButtons();
        quantityStatus.textContent = "";
        try {
            const response = await fetch(`/api/cards/${cardId}/quantity`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ quantity: nextQuantity })
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Could not update quantity.");

            quantity.textContent = result.quantity;
            setInlineStatus(quantityStatus, "Saved", true);
        } catch (error) {
            setInlineStatus(quantityStatus, error.message);
        } finally {
            quantitySaving = false;
            updateQuantityButtons();
        }
    }

    quantityButtons.forEach((button) => {
        button.addEventListener("click", () => changeQuantity(Number(button.dataset.quantityStep)));
    });

    valueInput.dataset.savedValue = String(savedValue);
    formatValueInput();
    valueInput.addEventListener("input", () => {
        const parsed = parseCardValue(valueInput.value);
        valueDirty = parsed !== savedValue || parsed === null;
        valueSave.hidden = !valueDirty;
        valueStatus.textContent = "";
    });
    valueSave.addEventListener("click", async () => {
        const newValue = parseCardValue(valueInput.value);
        if (newValue === null) {
            setInlineStatus(valueStatus, "Enter a valid amount with up to 2 decimal places.");
            return;
        }
        if (valueSaving) return;

        valueSaving = true;
        valueSave.disabled = true;
        try {
            const response = await fetch(`/api/cards/${cardId}/value`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ value: newValue })
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Could not update value.");

            savedValue = result.value;
            valueDirty = false;
            valueInput.dataset.savedValue = String(savedValue);
            valueInput.value = formatCardValue(savedValue);
            valueSave.hidden = true;
            setInlineStatus(valueStatus, "Saved", true);
        } catch (error) {
            setInlineStatus(valueStatus, error.message);
        } finally {
            valueSaving = false;
            valueSave.disabled = false;
        }
    });

    window.addEventListener("app-language-change", () => {
        if (!valueDirty) valueInput.value = formatCardValue(savedValue);
    });

    window.addEventListener("card-edit-saved", (event) => {
        const updatedCard = event.detail;
        if (
            String(updatedCard.id) !== cardId
            && String(updatedCard.previous_id) !== cardId
        ) return;

        cardId = String(updatedCard.id);
        quantity.textContent = String(updatedCard.quantity);
        updateQuantityButtons();
        savedValue = Number(updatedCard.value);
        valueDirty = false;
        valueInput.dataset.savedValue = String(savedValue);
        valueInput.value = formatCardValue(savedValue);
        valueSave.hidden = true;
        quantityStatus.textContent = "";
        valueStatus.textContent = "";
    });
});
