export const ListManager = {
    // Створює HTML-код одного рядка (універсально)
    generateRowHTML(data) {
        const details = data.details.join(' • ');
        const dataAttr = data.details.join('|');
        return `
            <button type="button" class="list-group-item list-group-item-action item-row"
                    data-id="${data.id}" data-header="${data.header}" data-details="${dataAttr}">
                <div class="d-flex w-100 justify-content-between">
                    <h6 class="mb-1 fw-bold">${data.header}</h6>
                    <small>#${data.id}</small>
                </div>
                <p class="mb-1 small text-muted">${details}</p>
            </button>`;
    },

    // Додає або оновлює рядок у списку
    updateListView(type, data, isNew = true) {
        const list = document.querySelector(`#${type}-list`);
        if (isNew) {
            list.insertAdjacentHTML('afterbegin', this.generateRowHTML(data));
        } else {
            const oldRow = list.querySelector(`[data-id="${data.id}"]`);
            if (oldRow) oldRow.outerHTML = this.generateRowHTML(data);
        }
    }
};