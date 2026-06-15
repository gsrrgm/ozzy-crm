// static/js/ui/ActionManager.js
export const ActionManager = {
    fillForm(type, rowData) {
        const container = document.querySelector(`[data-type="${type}"]`);
        container.querySelector('.main-input').value = rowData.header;
        
        const descInputs = container.querySelectorAll('.desc-input');
        const detailsArray = rowData.details.split('|');

        descInputs.forEach((input, index) => {
            if (detailsArray[index] !== undefined) {
                input.value = detailsArray[index].trim();
            }
        });

        const btn = container.querySelector('.btn-save');
        btn.textContent = 'Оновити';
        btn.classList.replace('btn-success', 'btn-warning');
        btn.dataset.editId = rowData.id;
        
        // Показуємо кнопку скасування, якщо вона є
        container.querySelector('.btn-cancel')?.classList.remove('d-none');
    },

    reset(type) {
        const container = document.querySelector(`[data-type="${type}"]`);
        container.querySelector('.main-input').value = '';
        container.querySelectorAll('.desc-input').forEach(i => i.value = '');
        
        const btn = container.querySelector('.btn-save');
        btn.textContent = 'Зберегти';
        btn.classList.replace('btn-warning', 'btn-success');
        delete btn.dataset.editId;
        
        container.querySelector('.btn-cancel')?.classList.add('d-none');
        // Прибираємо активний клас з рядків
        container.querySelectorAll('.item-row').forEach(r => r.classList.remove('active', 'bg-light'));
    }
};