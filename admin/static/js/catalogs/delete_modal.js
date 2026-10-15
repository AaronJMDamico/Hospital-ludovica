document.addEventListener("DOMContentLoaded", function () {
    const modal = document.getElementById("catalog-delete-modal");
    const form = document.getElementById("catalog-delete-form");
    const itemName = document.getElementById("catalog-delete-name");
    const title = document.getElementById("catalog-delete-title");

    if (!modal || !form || !itemName || !title) {
        return;
    }

    document.querySelectorAll("[data-catalog-delete-open]").forEach(function (button) {
        button.addEventListener("click", function () {
            form.action = button.dataset.deleteUrl;
            itemName.textContent = button.dataset.itemName;
            modal.showModal();
            title.focus();
        });
    });

    modal.querySelectorAll("[data-catalog-delete-close]").forEach(function (button) {
        button.addEventListener("click", function () {
            modal.close();
        });
    });

    modal.addEventListener("click", function (event) {
        if (event.target === modal) {
            modal.close();
        }
    });
});
