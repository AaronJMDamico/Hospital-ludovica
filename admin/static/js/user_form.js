/**
 * Comportamiento compartido de los formularios de usuario (crear y editar).
 * - El campo Sector solo se muestra cuando el rol es "Jefe de Servicio".
 * - El DNI solo acepta dígitos mientras se escribe.
 * El servidor valida igual: esto es solo ayuda para el usuario.
 */
document.addEventListener("DOMContentLoaded", function () {
    const ROL_JEFE = "Jefe de Servicio";

    const rol = document.getElementById("rol_id");
    const sector = document.getElementById("sector_id");
    const wrapper = document.getElementById("sector-wrapper");
    const dni = document.getElementById("dni");
    const password = document.getElementById("password");
    const confirmPassword = document.getElementById("confirm_password");

    if (rol && sector && wrapper) {
        const toggleSector = function () {
            const opcion = rol.options[rol.selectedIndex];
            const esJefe = Boolean(opcion) && opcion.text.trim() === ROL_JEFE;
            wrapper.classList.toggle("hidden", !esJefe);
            sector.required = esJefe;
            if (!esJefe) {
                sector.value = "0";   // el servidor lo interpreta como "sin sector"
            }
        };
        rol.addEventListener("change", toggleSector);
        toggleSector();
    }

    if (dni) {
        dni.addEventListener("input", function () {
            dni.value = dni.value.replace(/\D/g, "").slice(0, 10);
        });
    }

    if (password && confirmPassword) {
        const validatePasswordMatch = function () {
            const missingConfirmation = password.value && !confirmPassword.value;
            const mismatch = confirmPassword.value && password.value !== confirmPassword.value;
            confirmPassword.setCustomValidity(
                missingConfirmation
                    ? "Confirma la nueva contraseña."
                    : mismatch
                        ? "Las contraseñas no coinciden."
                        : ""
            );
        };
        password.addEventListener("input", validatePasswordMatch);
        confirmPassword.addEventListener("input", validatePasswordMatch);
        validatePasswordMatch();
    }
});