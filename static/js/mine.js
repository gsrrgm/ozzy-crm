// static/js/main.js
import { ApiService } from './api.js';
import { HeaderManager } from './ui/HeaderManager.js';
import { ListManager } from './ui/ListManager.js';
import { ActionManager } from './ui/ActionManager.js'; // Виправив імпорт (було з ListManager)

const App = {
    // Збір даних з форми (універсально)
    collectData(type) {
        const container = document.querySelector(`[data-type="${type}"]`);
        const header = container.querySelector('.main-input').value;
        const details = Array.from(container.querySelectorAll('.desc-input')).map(i => i.value);
        const editId = container.querySelector('.btn-save').dataset.editId;
        
        return { id: editId || null, header, details };
    },

    async handleSave(type) {
        const data = this.collectData(type);
        if (!data.header) return alert("Заповніть назву!");

        const isNew = !data.id;
        const url = isNew ? `/sandbox/api/${type}/add/` : `/sandbox/api/${type}/update/`;

        try {
            const response = await ApiService.post(url, data);
            // Використовуємо твої менеджери для оновлення UI
            ListManager.updateListView(type, response, isNew);
            ActionManager.reset(type);
            HeaderManager.updateStatus(type, false);
            alert(isNew ? "Створено!" : "Оновлено!");
        } catch (e) {
            alert(e.message);
        }
    }
};

// --- ОБРОБНИКИ ПОДІЙ ---
document.addEventListener('DOMContentLoaded', () => {
    
    document.addEventListener('click', (e) => {
        // 1. Клік по рядку (Редагування)
        const row = e.target.closest('.item-row');
        if (row) {
            const type = row.closest('.generic-component').dataset.type;
            const data = {
                id: row.dataset.id,
                header: row.dataset.header,
                details: row.dataset.details
            };
            ActionManager.fillForm(type, data);
            HeaderManager.updateStatus(type, true, data.header);
            return;
        }

        // 2. Клік по кнопці збереження
        const saveBtn = e.target.closest('.btn-save');
        if (saveBtn) {
            const type = saveBtn.closest('.generic-component').dataset.type;
            App.handleSave(type);
        }
    });
});