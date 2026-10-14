document.addEventListener("DOMContentLoaded", function () {
    const ROL_JEFE = "Jefe de Servicio";
    const rol = document.getElementById("rol_id");
    const sector = document.getElementById("sector_id");
    const wrapper = document.getElementById("sector-wrapper");
    const dni = document.getElementById("dni");
    const password = document.getElementById("password");
    const confirmPassword = document.getElementById("confirm_password");

    const rolEsJefe = function () {
        const opcion = rol && rol.options[rol.selectedIndex];
        return Boolean(opcion) && opcion.text.trim() === ROL_JEFE;
    };

    const mostrarError = function (campo, mensaje) {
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

        if (campo === sector && rolEsJefe()
            && (!campo.value || campo.value === "0")) {
            mensaje = "Selecciona un sector para el Jefe de Servicio.";
        } else if (campo === confirmPassword && password && password.value
            && !campo.value) {
            mensaje = "Debes confirmar la contraseña.";
        } else if (campo === confirmPassword && password && campo.value
            && campo.value !== password.value) {
            mensaje = "Las contraseñas deben coincidir.";
        } else if (estado.valueMissing) {
            mensaje = campo === confirmPassword
                ? "Debes confirmar la contraseña."
                : "Este campo es obligatorio.";
        } else if (estado.typeMismatch && campo.type === "email") {
            mensaje = "El campo debe ser un correo electrónico.";
        } else if (estado.tooShort) {
            mensaje = `Debe tener al menos ${campo.minLength} caracteres.`;
        } else if (estado.tooLong) {
            mensaje = `No debe exceder ${campo.maxLength} caracteres.`;
        } else if (estado.patternMismatch && campo === dni) {
            mensaje = "Solo números (7 a 10 dígitos).";
        } else if (estado.patternMismatch) {
            mensaje = "Use solo letras, espacios, apóstrofes o guiones.";
        }

        if (mensaje) {
            mostrarError(campo, mensaje);
            return false;
        }
        limpiarError(campo);
        return true;
    };

    if (rol && sector && wrapper) {
        const actualizarSector = function () {
            const esJefe = rolEsJefe();
            wrapper.classList.toggle("hidden", !esJefe);
            sector.required = esJefe;
            if (!esJefe) {
                sector.value = "0";
                limpiarError(sector);
            }
        };
        rol.addEventListener("change", actualizarSector);
        actualizarSector();
    }

    if (dni) {
        dni.addEventListener("input", function () {
            dni.value = dni.value.replace(/\D/g, "").slice(0, 10);
        });
    }

    const formulario = (rol && rol.form)
        || (sector && sector.form)
        || (password && password.form);

    if (!formulario) {
        return;
    }

    let intentoEnvio = false;
    formulario.querySelectorAll("input, select, textarea").forEach(function (campo) {
        if (campo.type === "hidden" || campo.type === "submit") {
            return;
        }
        const revalidar = function () {
            if (intentoEnvio || campo.hasAttribute("aria-invalid")) {
                validarCampo(campo);
            }
            if (campo === password && confirmPassword
                && (intentoEnvio || confirmPassword.hasAttribute("aria-invalid"))) {
                validarCampo(confirmPassword);
            }
        };
        campo.addEventListener("input", revalidar);
        campo.addEventListener("change", revalidar);
    });

    formulario.addEventListener("submit", function (event) {
        intentoEnvio = true;
        let primerInvalido = null;
        formulario.querySelectorAll("input, select, textarea").forEach(function (campo) {
            if (campo.type !== "hidden" && campo.type !== "submit"
                && !validarCampo(campo) && !primerInvalido) {
                primerInvalido = campo;
            }
        });
        if (primerInvalido) {
            event.preventDefault();
            primerInvalido.focus();
        }
    });
});
