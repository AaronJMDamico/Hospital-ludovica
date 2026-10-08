from flask import render_template

from app.controllers.user import user_bp
from app.utils.decorators import permission_required


@user_bp.get("/")
@permission_required("usuario_index")
def index():
    return render_template("users/index.html")