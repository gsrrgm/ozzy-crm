// static/js/api.js
export const ApiService = {
    // Допоміжний метод для отримання токена Django
    getCsrfToken() {
        return document.cookie.split('; ')
            .find(row => row.startsWith('csrftoken='))
            ?.split('=')[1];
    },

    // Універсальний метод для POST та UPDATE
    async post(url, data) {
        try {
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken() //
                },
                body: JSON.stringify(data) //
            });

            const result = await response.json();

            if (!response.ok) {
                // Якщо Django повернув помилку (наприклад, валідація моделі)
                throw new Error(result.message || `Помилка сервера: ${response.status}`);
            }

            return result; // Повертаємо чисті дані для UI-менеджерів
        } catch (error) {
            console.error("API Error:", error);
            throw error; // Прокидаємо помилку далі в App.handleSave
        }
    },

    // Метод для видалення (якщо захочеш додати пізніше)
    async delete(url) {
        try {
            const response = await fetch(url, {
                method: 'DELETE',
                headers: {
                    'X-CSRFToken': this.getCsrfToken()
                }
            });
            
            if (!response.ok) throw new Error('Не вдалося видалити запис');
            return await response.json();
        } catch (error) {
            throw error;
        }
    }
};