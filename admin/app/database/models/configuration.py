"""Modelo de parámetros generales configurables del sistema.

A diferencia de un esquema clave/valor, esta tabla se diseña para
contener una única fila con una columna por parámetro. Esto permite
que cada valor tenga su tipo real en la base de datos (entero,
booleano, texto), evitando el casteo manual que exige un modelo
clave/valor genérico.
"""
from datetime import datetime, time, timezone

from app.extensions import db


class Configuration(db.Model):
    """Parámetros generales del sistema, administrados por el rol Administrador.

    Se espera que exista una única fila en esta tabla durante toda la
    vida del sistema. La creación de esa fila inicial es responsabilidad
    exclusiva del script de seeding (``seeds.py``), no del modelo: el
    modelo no debe decidir cuándo persistir cambios en la base de datos.
    El acceso de lectura debe hacerse siempre mediante
    ``Configuration.obtener()`` en lugar de una consulta arbitraria.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "configuracion"

    __table_args__ = (
        db.CheckConstraint("items_por_pagina > 0",
                           name="ck_configuracion_items_positivos"),
    )

    id = db.Column(db.Integer, primary_key=True)
    items_por_pagina = db.Column(db.Integer, nullable=False, default=25)
    sitio_en_mantenimiento = db.Column(db.Boolean, nullable=False, default=False)
    mensaje_mantenimiento = db.Column(
        db.String(255),
        nullable=False,
        default="El sitio se encuentra en mantenimiento. Intente nuevamente más tarde.",
    )
    horario_desayuno_inicio = db.Column(
        db.Time, nullable=False, default=time(7, 0), server_default="07:00:00"
    )
    horario_desayuno_fin = db.Column(
        db.Time, nullable=False, default=time(10, 0), server_default="10:00:00"
    )
    horario_almuerzo_inicio = db.Column(
        db.Time, nullable=False, default=time(12, 0), server_default="12:00:00"
    )
    horario_almuerzo_fin = db.Column(
        db.Time, nullable=False, default=time(15, 0), server_default="15:00:00"
    )
    horario_merienda_inicio = db.Column(
        db.Time, nullable=False, default=time(15, 0), server_default="15:00:00"
    )
    horario_merienda_fin = db.Column(
        db.Time, nullable=False, default=time(18, 0), server_default="18:00:00"
    )
    horario_cena_inicio = db.Column(
        db.Time, nullable=False, default=time(19, 0), server_default="19:00:00"
    )
    horario_cena_fin = db.Column(
        db.Time, nullable=False, default=time(22, 0), server_default="22:00:00"
    )
    horario_corte = db.Column(
        db.Time, nullable=False, default=time(18, 0), server_default="18:00:00"
    )
    fecha_modificacion = db.Column(db.DateTime, onupdate=lambda: datetime.now(timezone.utc))

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible de la configuración para depuración."""
        return (
            f"<Configuration items_por_pagina={self.items_por_pagina} "
            f"sitio_en_mantenimiento={self.sitio_en_mantenimiento}>"
        )

    # ------------------------------------------------------------------
    # Búsquedas
    # ------------------------------------------------------------------

    @classmethod
    def obtener(cls):
        """Devuelve la única fila de configuración, o ``None`` si falta el seed.

        No crea la fila: eso es responsabilidad de ``seeds.py``. Solo
        consulta, sin abrir ni cerrar transacciones.

        Returns:
            Configuration | None: la instancia única de configuración
            del sistema, o ``None`` si el seed todavía no fue ejecutado.
        """
        return db.session.scalar(db.select(cls).order_by(cls.id).limit(1))

    # ------------------------------------------------------------------
    # Persistencia con auditoría
    # ------------------------------------------------------------------

    def guardar_con_auditoria(self, actor_id: int, diffs: dict) -> None:
        """Registra los cambios en auditoría y confirma la transacción."""
        from app.database.models.history import OperationHistory

        try:
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="configuracion",
                entidad_id=self.id,
                accion="actualizar",
                detalle=diffs,
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
