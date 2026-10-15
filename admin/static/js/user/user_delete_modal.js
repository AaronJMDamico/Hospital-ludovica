document.addEventListener("DOMContentLoaded", function () {
    const modal = document.getElementById("user-delete-modal");
    const form = document.getElementById("user-delete-form");
    const userName = document.getElementById("user-delete-name");
    const title = document.getElementById("user-delete-title");

    if (!modal || !form || !userName || !title) {
        return;
    }

    document.querySelectorAll("[data-user-delete-open]").forEach(function (button) {
        button.addEventListener("click", function () {
            form.action = button.dataset.deleteUrl;
            userName.textContent = button.dataset.userName;
            modal.showModal();
            title.focus();
        });
    });

    modal.querySelectorAll("[data-user-delete-close]").forEach(function (button) {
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
