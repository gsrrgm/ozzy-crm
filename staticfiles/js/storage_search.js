$(document).ready(function() {
    // 1. Оживляємо Select2 після того, як HTMX додав рядок
    document.body.addEventListener('htmx:afterOnLoad', function(evt) {
        if (evt.detail.target.id === 'materials-container') {
            // Шукаємо в новому контенті всі елементи, які мають ініціалізуватися як DAL
            $(evt.detail.target).find('[data-autocomplete-light-function=select2]').each(function() {
                $(this).trigger('autocompleteLight:initialization');
            });

            // Оновлюємо TOTAL_FORMS для коректного збереження Formset
            const rowsCount = $('.material-form-row').length;
            $('input[name$="-TOTAL_FORMS"]').val(rowsCount);
        }
    });

    // 2. Видалення рядків (через делегування подій jQuery)
    $('#materials-container').on('click', '.remove-row', function() {
        const row = $(this).closest('.material-form-row');
        // Якщо форма вже існує в БД, позначаємо на видалення
        const deleteInput = row.find('input[name$="-DELETE"]');
        
        if (deleteInput.length > 0) {
            deleteInput.prop('checked', true);
            row.hide();
        } else {
            // Якщо це новий порожній рядок — просто видаляємо
            row.remove();
        }

        // Оновлюємо TOTAL_FORMS
        const rowsCount = $('.material-form-row:visible').length;
        // Тут краще не зменшувати TOTAL_FORMS, якщо видаляємо існуючі, 
        // Django сам розбереться через hidden DELETE інпут.
    });
});