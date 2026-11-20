"""Lógica de negocio para el alta de personal (manual y por CSV)."""
import csv
import io
import logging

from sqlalchemy.exc import IntegrityError

from app.database.models.catalogues import MenuType, StaffType
from app.database.models.sector import Sector
from app.database.models.staff import Staff
from app.forms.staff.validators import clean_text, validate_staff_data

logger = logging.getLogger(__name__)

# ----------------------------------------------------------------------
# Constantes de dominio
# ----------------------------------------------------------------------

CSV_COLUMNS = ["dni", "nombre", "apellido", "tipo_personal", "tipo_menu", "sector"]
CSV_REQUIRED_COLUMNS = ["dni", "nombre", "apellido", "tipo_personal"]
MENU_POR_DEFECTO = "general"
MAX_FILAS_CSV = 2000
MAX_CSV_BYTES = 2 * 1024 * 1024


# ----------------------------------------------------------------------
# Catálogos para el formulario
# ----------------------------------------------------------------------

def get_form_catalogs():
    """Devuelve los catálogos que alimentan los selects del formulario de personal.

    Returns:
        dict: con las claves ``tipos_personal``, ``tipos_menu`` y
        ``sectores`` (solo sectores activos), listos para el template.
    """
    return {
        "tipos_personal": StaffType.listar(),
        "tipos_menu": MenuType.listar(),
        "sectores": Sector.listar_activos(),
    }


# ----------------------------------------------------------------------
# Reglas de negocio compartidas
# ----------------------------------------------------------------------

def _build_staff(data):
    """Aplica todas las reglas de negocio y arma (sin persistir) una persona.

    Valida los datos, verifica que el tipo de personal, el tipo de menú y el
    sector existan, que el sector sea coherente con el tipo de personal y
    que el DNI no esté en uso.

    Args:
        data (Mapping): datos crudos del formulario o de una fila del CSV.

    Returns:
        tuple[Staff | None, dict]: la instancia lista para agregar a la
        sesión, o ``None`` junto con el diccionario de errores por campo.
    """
    cleaned, errors = validate_staff_data(data)
    tipo = menu = sector = None

    if "tipo_personal_id" in cleaned:
        tipo = StaffType.find_by_id(cleaned["tipo_personal_id"])
        if tipo is None:
            errors["tipo_personal_id"] = "El tipo de personal seleccionado no existe."
    if "tipo_menu_id" in cleaned:
        menu = MenuType.find_by_id(cleaned["tipo_menu_id"])
        if menu is None:
            errors["tipo_menu_id"] = "El tipo de menú seleccionado no existe."

    sector_id = cleaned.get("sector_id")
    if tipo is not None and "sector_id" not in errors:
        if tipo.requiere_sector:
            if sector_id is None:
                errors["sector_id"] = "El personal fijo debe tener un sector asignado."
            else:
                sector = Sector.find_by_id(sector_id)
                if sector is None:
                    errors["sector_id"] = "El sector seleccionado no existe."
                elif not sector.activo:
                    errors["sector_id"] = (
                        "No se puede asignar personal a un sector inactivo."
                    )
                elif sector.es_residentes:
                    errors["sector_id"] = (
                        "No se puede asignar personal fijo al sector Residentes."
                    )
        elif sector_id is not None:
            errors["sector_id"] = "El personal de este tipo no tiene sector asignado."

    if "dni" in cleaned and Staff.dni_en_uso(cleaned["dni"]):
        errors["dni"] = "Ya existe una persona registrada con ese DNI."

    if errors:
        return None, errors

    staff = Staff(
        dni=cleaned["dni"],
        nombre=cleaned["nombre"],
        apellido=cleaned["apellido"],
        tipo_personal_id=tipo.id,
        tipo_menu_id=menu.id,
        sector_id=sector.id if sector else None,
        activo=True,
    )
    return staff, {}


# ----------------------------------------------------------------------
# Alta manual
# ----------------------------------------------------------------------

def create_staff(data, actor_id):
    """Da de alta una persona del personal y registra la operación.

    Args:
        data (Mapping): datos crudos del formulario.
        actor_id (int): id del usuario que realiza el alta.

    Returns:
        tuple[Staff | None, dict]: la persona creada (o ``None``) y los
        errores por campo.
    """
    staff, errors = _build_staff(data)
    if errors:
        return None, errors
    try:
        staff.alta(actor_id)
    except IntegrityError:
        logger.warning("Alta de personal rechazada por integridad: dni=%s", staff.dni)
        return None, {"dni": "Ya existe una persona registrada con ese DNI."}
    logger.info("Personal creado: id=%s por usuario_id=%s", staff.id, actor_id)
    return staff, {}


def update_staff(staff: Staff, *, actor_id: int, nombre, apellido, dni,
                 tipo_personal_id, tipo_menu_id, sector_id, usuario_id,
                 activo) -> dict:
    """Valida reglas de negocio, actualiza una persona del personal y audita.
    Args:
        staff: Instancia de ``Staff`` a modificar.
        actor_id: ID del usuario que realiza la modificación.
        nombre: Nombre de la persona.
        apellido: Apellido de la persona.
        dni: Documento nacional de identidad.
        tipo_personal_id: ID del tipo de personal seleccionado.
        tipo_menu_id: ID del tipo de menú seleccionado.
        sector_id: ID del sector seleccionado (0 o None si no aplica).
        usuario_id: ID del usuario asociado (0 o None si no tiene).
        activo: Estado activo/inactivo de la persona.
    Returns:
        dict: Diccionario de errores por campo (vacío si se actualizó con éxito).
    """
    cleaned, errors = validate_staff_data(
        {
            "dni": dni,
            "nombre": nombre,
            "apellido": apellido,
            "tipo_personal_id": tipo_personal_id or "",
            "tipo_menu_id": tipo_menu_id or "",
            "sector_id": sector_id or "",
        }
    )

    tipo = menu = sector = None
    if "tipo_personal_id" in cleaned:
        tipo = StaffType.find_by_id(cleaned["tipo_personal_id"])
        if tipo is None:
            errors["tipo_personal_id"] = "El tipo de personal seleccionado no existe."
    if "tipo_menu_id" in cleaned:
        menu = MenuType.find_by_id(cleaned["tipo_menu_id"])
        if menu is None:
            errors["tipo_menu_id"] = "El tipo de menú seleccionado no existe."

    sector_limpio = cleaned.get("sector_id")
    if tipo is not None and "sector_id" not in errors:
        if tipo.requiere_sector:
            if sector_limpio is None:
                errors["sector_id"] = "El personal fijo debe tener un sector asignado."
            else:
                sector = Sector.find_by_id(sector_limpio)
                if sector is None:
                    errors["sector_id"] = "El sector seleccionado no existe."
                elif not sector.activo:
                    errors["sector_id"] = (
                        "No se puede asignar personal a un sector inactivo."
                    )
                elif sector.es_residentes:
                    errors["sector_id"] = (
                        "No se puede asignar personal fijo al sector Residentes."
                    )
        elif sector_limpio is not None:
            errors["sector_id"] = "El personal de este tipo no tiene sector asignado."

    if "dni" in cleaned and Staff.dni_en_uso(cleaned["dni"], excluir_id=staff.id):
        errors["dni"] = "El DNI ya está registrado por otro miembro del personal."
    if usuario_id and Staff.usuario_en_uso(usuario_id, excluir_id=staff.id):
        errors["usuario_id"] = "Ese usuario ya está asociado a otra persona."

    if errors:
        return errors

    try:
        staff.actualizar(
            actor_id=actor_id,
            nombre=cleaned["nombre"],
            apellido=cleaned["apellido"],
            dni=cleaned["dni"],
            tipo_personal_id=tipo.id,
            tipo_menu_id=menu.id,
            sector_id=sector.id if sector else None,
            usuario_id=usuario_id or None,
            activo=bool(activo),
        )
    except IntegrityError:
        return {"dni": "El DNI ya está registrado por otro miembro del personal."}
    return {}


def deactivate_staff(staff: Staff, actor_id: int) -> bool:
    """Elimina físicamente la persona o la desactiva si tiene historial.

    Args:
        staff: Instancia de ``Staff`` a eliminar o dar de baja.
        actor_id: ID del usuario que realiza la operación.

    Returns:
        bool: ``True`` si tenía historial y quedó inactiva, ``False`` si se eliminó físicamente.
    """
    return staff.eliminar_o_desactivar(actor_id)

# ----------------------------------------------------------------------
# Importación por CSV
# ----------------------------------------------------------------------

def build_csv_template():
    """Devuelve el contenido del CSV de ejemplo (con BOM para Excel).

    Returns:
        str: texto del archivo, con el encabezado y dos filas de muestra.
    """
    filas = [
        ",".join(CSV_COLUMNS),
        "30123456,Juan,Pérez,personal fijo,general,Quirofano",
        "28987654,María,Gómez,residente,vegetariano,",
    ]
    return "\ufeff" + "\n".join(filas) + "\n"


def import_staff_csv(raw_bytes, actor_id):
    """Importa personal desde un CSV validando cada fila por separado.

    Las filas válidas se importan y las inválidas se rechazan informando
    el motivo; un error en una fila no frena a las demás.

    Args:
        raw_bytes (bytes): contenido del archivo subido.
        actor_id (int): id del usuario que realiza la importación.

    Returns:
        dict: ``procesados``, ``importados``, ``rechazados``, ``errores``
        (lista de ``{"fila", "dni", "motivos"}``) y ``error_archivo``
        (mensaje si el archivo completo es inutilizable, si no ``None``).
    """
    report = {
        "procesados": 0,
        "importados": 0,
        "rechazados": 0,
        "errores": [],
        "error_archivo": None,
    }

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        report["error_archivo"] = "El archivo debe estar codificado en UTF-8."
        return report

    lines = text.splitlines()
    if not lines or not lines[0].strip():
        report["error_archivo"] = "El archivo está vacío o no tiene encabezado."
        return report

    delimiter = ";" if lines[0].count(";") > lines[0].count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    reader.fieldnames = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
    faltantes = [c for c in CSV_REQUIRED_COLUMNS if c not in reader.fieldnames]
    if faltantes:
        report["error_archivo"] = (
            "Faltan columnas obligatorias: " + ", ".join(faltantes) + "."
        )
        return report

    tipos = {t.nombre.lower(): t.id for t in StaffType.listar()}
    menus = {m.nombre.lower(): m.id for m in MenuType.listar()}
    sectores = {s.nombre.lower(): s.id for s in Sector.all()}
    vistos = {}  # dni -> fila en la que se importó

    for fila, row in enumerate(reader, start=2):
        if fila - 1 > MAX_FILAS_CSV:
            report["error_archivo"] = (
                f"El archivo supera el máximo de {MAX_FILAS_CSV} filas; "
                "se procesaron las primeras."
            )
            break
        valores = [v for k, v in row.items() if k is not None]
        if not any(clean_text(v) for v in valores):
            continue  # fila en blanco

        report["procesados"] += 1
        dni = clean_text(row.get("dni")).replace(".", "")
        name_errors = {}

        tipo_nombre = clean_text(row.get("tipo_personal"))
        tipo_id = tipos.get(tipo_nombre.lower())
        if tipo_id is None:
            name_errors["tipo_personal_id"] = (
                f"El tipo de personal '{tipo_nombre}' no existe."
            )

        menu_nombre = clean_text(row.get("tipo_menu")) or MENU_POR_DEFECTO
        menu_id = menus.get(menu_nombre.lower())
        if menu_id is None:
            name_errors["tipo_menu_id"] = f"El tipo de menú '{menu_nombre}' no existe."

        sector_nombre = clean_text(row.get("sector"))
        sector_id = ""
        if sector_nombre:
            sector_id = sectores.get(sector_nombre.lower())
            if sector_id is None:
                name_errors["sector_id"] = f"El sector '{sector_nombre}' no existe."
                sector_id = ""

        staff, errors = _build_staff(
            {
                "dni": row.get("dni"),
                "nombre": row.get("nombre"),
                "apellido": row.get("apellido"),
                "tipo_personal_id": tipo_id or "",
                "tipo_menu_id": menu_id or "",
                "sector_id": sector_id,
            }
        )
        if name_errors:
            errors = {**errors, **name_errors}
            staff = None
        if dni and dni in vistos:
            errors["dni"] = f"DNI repetido en el archivo (ya importado en la fila {vistos[dni]})."
            staff = None

        if staff is not None:
            try:
                staff.alta_en_lote(actor_id)
            except IntegrityError:
                errors["dni"] = "Ya existe una persona registrada con ese DNI."
                staff = None

        if staff is None:
            report["rechazados"] += 1
            report["errores"].append(
                {"fila": fila, "dni": dni, "motivos": list(errors.values())}
            )
        else:
            report["importados"] += 1
            vistos[dni] = fila

    try:
        Staff.confirmar_lote()
    except Exception:
        logger.exception("Falló la confirmación de la importación de personal")
        report["error_archivo"] = "No se pudo guardar la importación. No se importó ninguna fila."
        report["importados"] = 0
        return report

    logger.info(
        "Importación de personal por usuario_id=%s: procesados=%s importados=%s rechazados=%s",
        actor_id,
        report["procesados"],
        report["importados"],
        report["rechazados"],
    )
    return report
