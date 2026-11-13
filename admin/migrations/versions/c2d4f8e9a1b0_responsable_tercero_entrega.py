"""Permite registrar responsables de entrega no registrados."""

from alembic import op
import sqlalchemy as sa


revision = "c2d4f8e9a1b0"
down_revision = "b71e6c4a2d90"
branch_labels = None
depends_on = None


def upgrade():
    """Agrega los datos opcionales del responsable externo."""
    with op.batch_alter_table("entrega", schema=None) as batch_op:
        batch_op.alter_column(
            "responsable_id",
            existing_type=sa.Integer(),
            nullable=True,
        )
        batch_op.add_column(sa.Column("responsable_dni", sa.String(length=10)))
        batch_op.add_column(sa.Column("responsable_nombre", sa.String(length=80)))
        batch_op.add_column(sa.Column("responsable_apellido", sa.String(length=80)))
    with op.batch_alter_table("pedido_detalle", schema=None) as batch_op:
        batch_op.alter_column(
            "condicion_id",
            existing_type=sa.Integer(),
            nullable=True,
        )


def downgrade():
    """Revierte los campos de responsables externos."""
    with op.batch_alter_table("entrega", schema=None) as batch_op:
        batch_op.drop_column("responsable_apellido")
        batch_op.drop_column("responsable_nombre")
        batch_op.drop_column("responsable_dni")
        batch_op.alter_column(
            "responsable_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
    with op.batch_alter_table("pedido_detalle", schema=None) as batch_op:
        batch_op.alter_column(
            "condicion_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
