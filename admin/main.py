"""Punto de entrada para ejecutar la aplicación Flask en desarrollo."""

from src.web import create_app



if __name__ == "__main__":
    app = create_app()
    app.run(debug=True,
            ssl_context="adhoc")