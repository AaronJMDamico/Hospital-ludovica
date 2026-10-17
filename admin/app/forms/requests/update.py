"""Formulario de edición de pedidos nominados."""
from app.forms.requests.create import PedidoForm


class PedidoUpdateForm(PedidoForm):
    """Hereda los renglones persona/comida y su validación de duplicados.

    La fecha del pedido no se edita, por eso se quitan los campos de
    periodicidad y fechas.
    """

    periodicidad = None
    fecha_inicio = None
    fecha_fin = None