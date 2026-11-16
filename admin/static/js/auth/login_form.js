document.addEventListener("DOMContentLoaded", function () {
    const email = document.getElementById("email");
    const password = document.getElementById("password");
    const formulario = (email && email.form) || (password && password.form);

    if (!formulario) {
        return;
    }

    const limpiarErrorServidor = function (campo) {
        const errorServidor = campo.parentElement.querySelector("div.mt-2");
        if (errorServidor) {
            errorServidor.remove();
        }
    };

    const mostrarError = function (campo, mensaje) {
        limpiarErrorServidor(campo);
        let error = campo.parentElement.querySelector(
            "[data-client-validation-error]"
        );
        if (!error) {
            error = document.createElement("p");
            error.dataset.clientValidationError = "";
            error.className = "mt-2 text-sm text-red-600";
            error.setAttribute("role", "alert");
            campo.parentElement.appendChild(error);
        }
        error.textContent = mensaje;
        campo.setAttribute("aria-invalid", "true");
    };

    const limpiarError = function (campo) {
        const error = campo.parentElement.querySelector(
            "[data-client-validation-error]"
        );
        if (error) {
            error.remove();
        }
        campo.removeAttribute("aria-invalid");
    };

    const validarCampo = function (campo) {
        let mensaje = "";
        const estado = campo.validity;

        if (estado.valueMissing || !campo.value.trim()) {
            mensaje = "Este campo es obligatorio.";
        } else if (estado.typeMismatch && campo.type === "email") {
            mensaje = "El campo debe ser un correo electrónico.";
        } else if (estado.tooLong) {
            mensaje = `No debe exceder ${campo.maxLength} caracteres.`;
        }

        if (mensaje) {
            mostrarError(campo, mensaje);
            return false;
        }
        limpiarError(campo);
        return true;
    };

    let intentoEnvio = false;
    formulario.querySelectorAll("input").forEach(function (campo) {
        if (campo.type === "hidden" || campo.type === "submit") {
            return;
        }
        campo.addEventListener("blur", function () {
            validarCampo(campo);
        });
        campo.addEventListener("input", function () {
            limpiarErrorServidor(campo);
            if (intentoEnvio || campo.hasAttribute("aria-invalid")) {
                validarCampo(campo);
            }
        });
    });

    formulario.addEventListener("submit", function (event) {
        intentoEnvio = true;
        let primerInvalido = null;
        formulario.querySelectorAll("input").forEach(function (campo) {
            if (
                campo.type !== "hidden" &&
                campo.type !== "submit" &&
                !validarCampo(campo) &&
                !primerInvalido
            ) {
                primerInvalido = campo;
            }
        });
        if (primerInvalido) {
            event.preventDefault();
            primerInvalido.focus();
        }
    });
});
