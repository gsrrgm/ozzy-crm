(function () {
    "use strict";

    function initBodyElementOperationsFilter() {
        const opFrom = document.getElementById("id_operations_from");
        const opTo = document.getElementById("id_operations_to");
        const catTo = document.getElementById("id_categories_to");
        if (!opFrom || !opTo || !catTo || !window.SelectBox || !window.SelectFilter) {
            return;
        }

        let opCategoriesMap = {};
        try {
            opCategoriesMap = JSON.parse(opFrom.dataset.operationCategories || "{}");
        } catch (err) {
            return;
        }

        const fromCache = window.SelectBox.cache["id_operations_from"] || [];
        const toCache = window.SelectBox.cache["id_operations_to"] || [];
        const masterByValue = new Map();
        const masterOrder = [];

        [...fromCache, ...toCache].forEach(node => {
            const val = String(node.value);
            if (!masterByValue.has(val)) {
                masterByValue.set(val, { value: val, text: node.text });
                masterOrder.push(val);
            }
        });

        // Сортуємо за назвою для узгодженості з віджетом SelectFilter
        masterOrder.sort((a, b) => {
            const ta = masterByValue.get(a).text.toLowerCase();
            const tb = masterByValue.get(b).text.toLowerCase();
            return ta.localeCompare(tb);
        });

        const availableWrap = opFrom.closest(".selector-available");
        const opInput = document.getElementById("id_operations_input");

        let hintEl = document.getElementById("id_operations_category_hint");
        if (!hintEl && availableWrap) {
            hintEl = document.createElement("p");
            hintEl.id = "id_operations_category_hint";
            hintEl.className = "helptext";
            hintEl.style.padding = "4px 8px";
            hintEl.style.margin = "0";
            hintEl.style.color = "#666";
            availableWrap.insertBefore(hintEl, opFrom);
        }

        function getSelectedCategoryIds() {
            const catCache = window.SelectBox.cache["id_categories_to"] || [];
            return new Set(catCache.map(node => String(node.value)));
        }

        function getChosenOperationIds() {
            const chosenCache = window.SelectBox.cache["id_operations_to"] || [];
            return new Set(chosenCache.map(node => String(node.value)));
        }

        function syncOperationsBySelectedCategories() {
            const selectedCats = getSelectedCategoryIds();
            const chosenOps = getChosenOperationIds();
            const nextFrom = [];

            if (selectedCats.size > 0) {
                masterOrder.forEach(val => {
                    if (chosenOps.has(val)) return;
                    const catId = String(opCategoriesMap[val] || "");
                    if (selectedCats.has(catId)) {
                        const base = masterByValue.get(val);
                        nextFrom.push({ value: base.value, text: base.text, displayed: 1 });
                    }
                });
            }

            window.SelectBox.cache["id_operations_from"] = nextFrom;
            window.SelectBox.filter("id_operations_from", opInput ? opInput.value : "");
            window.SelectFilter.refresh_icons("id_operations");

            if (hintEl) {
                if (selectedCats.size === 0) {
                    hintEl.textContent = "Спочатку оберіть категорії у блоці «Категорії робіт» вище — тут з’являться відповідні роботи.";
                    hintEl.style.display = "block";
                } else if (nextFrom.length === 0) {
                    hintEl.textContent = "У вибраних категоріях немає доступних робіт.";
                    hintEl.style.display = "block";
                } else {
                    hintEl.style.display = "none";
                }
            }
        }

        if (!window.SelectBox.__ozzyCategorySyncPatched) {
            window.SelectBox.__ozzyCategorySyncPatched = true;
            const origMove = window.SelectBox.move.bind(window.SelectBox);
            const origMoveAll = window.SelectBox.move_all.bind(window.SelectBox);

            const shouldSync = (from, to) =>
                from.startsWith("id_categories") ||
                to.startsWith("id_categories") ||
                (from === "id_operations_to" && to === "id_operations_from");

            window.SelectBox.move = function (from, to) {
                origMove(from, to);
                if (shouldSync(from, to)) {
                    syncOperationsBySelectedCategories();
                }
            };
            window.SelectBox.move_all = function (from, to) {
                origMoveAll(from, to);
                if (shouldSync(from, to)) {
                    syncOperationsBySelectedCategories();
                }
            };
        }

        syncOperationsBySelectedCategories();
    }

    window.addEventListener("load", function () {
        setTimeout(initBodyElementOperationsFilter, 0);
    });
})();
