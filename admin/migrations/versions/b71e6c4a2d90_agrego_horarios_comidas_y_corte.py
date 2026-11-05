"""Agrega horarios de comidas y horario de corte a la configuración.

Revision ID: b71e6c4a2d90
Revises: 94fb250f1c74
Create Date: 2026-11-02
"""
from alembic import op
import sqlalchemy as sa


revision = "b71e6c4a2d90"
down_revision = "94fb250f1c74"
branch_labels = None
depends_on = None


def upgrade():
    """Agrega horarios tipados y defaults compatibles con filas existentes.

    Returns:
        None.
    """
    horarios = (
        ("horario_desayuno_inicio", "07:00:00"),
        ("horario_desayuno_fin", "10:00:00"),
        ("horario_almuerzo_inicio", "12:00:00"),
        ("horario_almuerzo_fin", "15:00:00"),
        ("horario_merienda_inicio", "15:00:00"),
        ("horario_merienda_fin", "18:00:00"),
        ("horario_cena_inicio", "19:00:00"),
        ("horario_cena_fin", "22:00:00"),
        ("horario_corte", "18:00:00"),
    )
    for nombre, valor in horarios:
        op.add_column(
            "configuracion",
            sa.Column(
                nombre,
                sa.Time(),
                nullable=False,
                server_default=sa.text(f"'{valor}'"),
            ),
        )


def downgrade():
    """Elimina las columnas de horarios agregadas por esta revisión.

    Returns:
        None.
    """
    for nombre in (
        "horario_corte",
        "horario_cena_fin",
        "horario_cena_inicio",
        "horario_merienda_fin",
        "horario_merienda_inicio",
        "horario_almuerzo_fin",
        "horario_almuerzo_inicio",
        "horario_desayuno_fin",
        "horario_desayuno_inicio",
    ):
        op.drop_column("configuracion", nombre)
