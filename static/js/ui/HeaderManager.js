export const HeaderManager = {
    // Оновлює текст залежно від того, що ми робимо
    updateStatus(type, isEdit = false, name = '') {
        const titleEl = document.querySelector(`[data-type="${type}"] .section-title`);
        if (!titleEl) return;
        
        if (isEdit) {
            titleEl.innerHTML = `Редагування: <span class="text-warning">${name}</span>`;
        } else {
            titleEl.textContent = `Управління розділом: ${type}`;
        }
    }
};