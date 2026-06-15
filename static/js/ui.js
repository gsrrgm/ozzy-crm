// static/js/ui.js
export const UI = {
    // Додає новий рядок у будь-який список
    appendItem(type, itemData) {
        const list = document.querySelector(`#${type}-list`);
        if (!list) return;

        const li = document.createElement('li');
        li.className = 'list-group-item d-flex justify-content-between align-items-center';
        li.innerHTML = `
            ${itemData.name}
            <span class="badge bg-primary rounded-pill">Нове</span>
        `;
        list.prepend(li); // Додаємо в початок списку
    },

    // Показує повідомлення про помилку або успіх
    showAlert(message, isError = false) {
        alert(message); // Можна замінити на гарний Toast або Modal
    },

    // Очищає поле вводу
    clearInput(container) {
        const input = container.querySelector('input');
        if (input) input.value = '';
    }
};