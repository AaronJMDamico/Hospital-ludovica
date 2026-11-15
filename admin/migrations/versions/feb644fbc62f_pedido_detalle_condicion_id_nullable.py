"""pedido_detalle.condicion_id nullable

Revision ID: feb644fbc62f
Revises: 7c7dd610cada
Create Date: 2026-11-15 19:46:34.196054

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'feb644fbc62f'
down_revision = '7c7dd610cada'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('pedido_detalle', schema=None) as batch_op:
        batch_op.alter_column('condicion_id',
               existing_type=sa.INTEGER(),
               nullable=True)

    # Los almuerzos de residentes ya generados quedaron con condición
    # Excepción; el enunciado (pág. 59) dice que no tienen ninguna.
    # Todo pedido del sector Residentes lo genera POST /api/resident-lunches.
    op.execute("""
        UPDATE pedido_detalle
        SET condicion_id = NULL
        WHERE pedido_id IN (
            SELECT p.id FROM pedido p
            JOIN sector s ON s.id = p.sector_id
            WHERE s.nombre = 'Residentes'
        )
    """)


def downgrade():
    # Para volver a NOT NULL, las solicitudes sin condición pasan a Excepción
    # (como las dejaba la versión anterior de la generación de almuerzos).
    op.execute("""
        UPDATE pedido_detalle
        SET condicion_id = (
            SELECT id FROM condicion_solicitud WHERE nombre = 'Excepcion'
        )
        WHERE condicion_id IS NULL
    """)
    with op.batch_alter_table('pedido_detalle', schema=None) as batch_op:
        batch_op.alter_column('condicion_id',
               existing_type=sa.INTEGER(),
               nullable=False)