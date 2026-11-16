"""pedido_detalle.condicion_id nullable

Revision ID: 7c7dd610cada
Revises: c2d4f8e9a1b0
Create Date: 2026-11-15 19:24:43.229561

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7c7dd610cada'
down_revision = 'c2d4f8e9a1b0'
branch_labels = None
depends_on = None


def upgrade():
    """Permite solicitudes sin condición, como los almuerzos de residentes."""
    with op.batch_alter_table('pedido_detalle', schema=None) as batch_op:
        batch_op.alter_column('condicion_id',
               existing_type=sa.INTEGER(),
               nullable=True)


def downgrade():
    """Revierte la nulabilidad de la condición en cada solicitud."""
    with op.batch_alter_table('pedido_detalle', schema=None) as batch_op:
        batch_op.alter_column('condicion_id',
               existing_type=sa.INTEGER(),
               nullable=False)
