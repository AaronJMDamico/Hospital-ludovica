document.addEventListener("DOMContentLoaded", function () {
    const TIPO_RESIDENTE = "residente";
    const tipoPersonal = document.getElementById("tipo_personal_id");
    const sector = document.getElementById("sector_id");
    const dni = document.getElementById("dni");

    const esResidente = function () {
        const opcion = tipoPersonal && tipoPersonal.options[tipoPersonal.selectedIndex];
        return Boolean(opcion) && opcion.text.trim().toLowerCase() === TIPO_RESIDENTE;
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

        if (campo === sector && !esResidente()
            && (!campo.value || campo.value === "0")) {
            mensaje = "El personal fijo debe tener un sector asignado.";
        } else if (estado.valueMissing) {
            mensaje = "Este campo es obligatorio.";
        } else if (estado.tooShort) {
            mensaje = `Debe tener al menos ${campo.minLength} caracteres.`;
        } else if (estado.tooLong) {
            mensaje = `No debe exceder ${campo.maxLength} caracteres.`;
        } else if (estado.patternMismatch && campo === dni) {
            mensaje = "El DNI debe tener 7 u 8 dígitos numéricos.";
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

    if (tipoPersonal && sector) {
        const actualizarSector = function () {
            const residente = esResidente();
            sector.disabled = residente;
            sector.required = !residente;
            if (residente) {
                sector.value = "0";
                limpiarError(sector);
            }
        };
        tipoPersonal.addEventListener("change", actualizarSector);
        actualizarSector();
    }

    if (dni) {
        dni.addEventListener("input", function () {
            dni.value = dni.value.replace(/\D/g, "").slice(0, 8);
        });
    }

    const formulario = (tipoPersonal && tipoPersonal.form)
        || (sector && sector.form)
        || (dni && dni.form);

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
            return;
        }
        if (sector) {
            sector.disabled = false;
        }
    });
});