"""Tokens de acceso de la API: emisión, validación, revocación y vencimiento."""
import logging
from datetime import timedelta

import pytest

from app.database.models import User
from app.database.models.access_token import AccessToken
from app.extensions import db
from app.services import api_token
from src.web import create_app
from tests.api_helpers import ahora_utc


@pytest.fixture
def usuario(flask_app, make_user):
    """Devuelve un usuario activo, con el contexto de la app abierto."""
    user_id = make_user("Sector Comedor")
    with flask_app.app_context():
        yield db.session.get(User, user_id)


@pytest.fixture
def entorno_app(monkeypatch, tmp_path):
    """Variables mínimas para llamar a create_app() directamente."""
    monkeypatch.setenv("SECRET_KEY", "clave-solo-para-tests")
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.chdir(tmp_path)  # evita crear carpetas de sesión en el repo
    monkeypatch.delenv("API_TOKEN_TTL_HOURS", raising=False)
    return monkeypatch


# --- hash_token -----------------------------------------------------------

def test_hash_token_es_sha256_hexadecimal_y_deterministico():
    h = api_token.hash_token("abc")
    assert len(h) == 64
    assert all(c in "0123456789abcdef" for c in h)
    assert h == api_token.hash_token("abc")
    assert h != api_token.hash_token("abd")


# --- emitir_token ---------------------------------------------------------

def test_emitir_devuelve_texto_plano_y_registro(usuario):
    token, registro = api_token.emitir_token(usuario)
    assert isinstance(token, str) and len(token) >= 32
    assert isinstance(registro, AccessToken)
    assert registro.usuario_id == usuario.id
    assert registro.revocado is False


def test_emitir_guarda_solo_el_hash(usuario):
    token, registro = api_token.emitir_token(usuario)
    assert registro.token_hash == api_token.hash_token(token)
    assert registro.token_hash != token
    guardados = db.session.execute(
        db.select(AccessToken.token_hash)).scalars().all()
    assert token not in guardados


def test_emitir_no_loguea_el_token_plano(usuario, caplog):
    with caplog.at_level(logging.DEBUG):
        token, _ = api_token.emitir_token(usuario)
    assert token not in caplog.text


def test_emitir_genera_tokens_y_filas_distintos(usuario):
    t1, r1 = api_token.emitir_token(usuario)
    t2, r2 = api_token.emitir_token(usuario)
    assert t1 != t2
    assert r1.id != r2.id
    assert r1.token_hash != r2.token_hash
    assert db.session.query(AccessToken).count() == 2


def test_emitir_usa_ttl_configurado(flask_app, usuario):
    flask_app.config["API_TOKEN_TTL_HOURS"] = 2
    _, registro = api_token.emitir_token(usuario)
    assert registro.fecha_expiracion - registro.fecha_creacion == timedelta(hours=2)


def test_emitir_usa_8_horas_si_la_config_no_existe(flask_app, usuario):
    flask_app.config.pop("API_TOKEN_TTL_HOURS", None)
    _, registro = api_token.emitir_token(usuario)
    assert registro.fecha_expiracion - registro.fecha_creacion == timedelta(hours=8)


def test_emitir_usa_fechas_utc_sin_zona(usuario):
    antes = ahora_utc()
    _, registro = api_token.emitir_token(usuario)
    despues = ahora_utc()
    assert registro.fecha_creacion.tzinfo is None
    assert registro.fecha_expiracion.tzinfo is None
    assert antes <= registro.fecha_creacion <= despues
    assert registro.fecha_expiracion > registro.fecha_creacion


# --- obtener_token_valido -------------------------------------------------

def test_token_valido_devuelve_el_registro(usuario):
    token, registro = api_token.emitir_token(usuario)
    encontrado = api_token.obtener_token_valido(token)
    assert encontrado is not None
    assert encontrado.id == registro.id
    assert encontrado.usuario.id == usuario.id


@pytest.mark.parametrize(
    "basura",
    [None, "", "   ", "no-existe", 123, b"bytes", "\x00", "á" * 1000, "A" * 10000],
)
def test_entradas_basura_devuelven_none_sin_excepcion(usuario, basura):
    api_token.emitir_token(usuario)  # hay al menos un token real en la base
    assert api_token.obtener_token_valido(basura) is None


def test_token_distinto_al_emitido_no_es_valido(usuario):
    token, _ = api_token.emitir_token(usuario)
    assert api_token.obtener_token_valido(token + "x") is None
    assert api_token.obtener_token_valido(token[:-1]) is None


def test_token_revocado_no_es_valido(usuario):
    token, registro = api_token.emitir_token(usuario)
    api_token.revocar_token(registro)
    assert api_token.obtener_token_valido(token) is None


def test_token_vencido_no_es_valido(usuario):
    token, registro = api_token.emitir_token(usuario)
    registro.fecha_expiracion = ahora_utc() - timedelta(seconds=1)
    db.session.commit()
    assert api_token.obtener_token_valido(token) is None


def test_token_que_vence_en_el_futuro_es_valido(usuario):
    token, registro = api_token.emitir_token(usuario)
    registro.fecha_expiracion = ahora_utc() + timedelta(minutes=1)
    db.session.commit()
    assert api_token.obtener_token_valido(token) is not None


def test_usuario_bloqueado_invalida_el_token(usuario):
    token, _ = api_token.emitir_token(usuario)
    usuario.activo = False
    db.session.commit()
    assert api_token.obtener_token_valido(token) is None


def test_desbloquear_al_usuario_rehabilita_el_token(usuario):
    token, _ = api_token.emitir_token(usuario)
    usuario.activo = False
    db.session.commit()
    usuario.activo = True
    db.session.commit()
    assert api_token.obtener_token_valido(token) is not None


# --- revocar_token --------------------------------------------------------

def test_revocar_marca_el_registro_como_revocado(usuario):
    _, registro = api_token.emitir_token(usuario)
    api_token.revocar_token(registro)
    assert registro.revocado is True
    db.session.refresh(registro)
    assert registro.revocado is True


def test_revocar_es_idempotente(usuario):
    token, registro = api_token.emitir_token(usuario)
    api_token.revocar_token(registro)
    api_token.revocar_token(registro)
    assert registro.revocado is True
    assert api_token.obtener_token_valido(token) is None


def test_revocar_solo_afecta_a_ese_token(usuario):
    t1, r1 = api_token.emitir_token(usuario)
    t2, _ = api_token.emitir_token(usuario)
    api_token.revocar_token(r1)
    assert api_token.obtener_token_valido(t1) is None
    assert api_token.obtener_token_valido(t2) is not None


# --- extraer_token_bearer -------------------------------------------------

@pytest.mark.parametrize(
    "encabezado, esperado",
    [
        ("Bearer abc123", "abc123"),
        ("bearer abc123", "abc123"),
        ("BEARER abc123", "abc123"),
        ("Bearer AbC-_x", "AbC-_x"),
        ("  Bearer abc123  ", "abc123"),
        (None, None),
        ("", None),
        ("   ", None),
        ("Bearer", None),
        ("Bearer ", None),
        ("Basic abc123", None),
        ("Token abc123", None),
        ("abc123", None),
        ("Bearer abc def", None),
        ("Bearer  abc  def", None),
        ("Bearerabc123", None),
    ],
)
def test_extraer_token_bearer(encabezado, esperado):
    assert api_token.extraer_token_bearer(encabezado) == esperado


def test_extraer_token_bearer_conserva_mayusculas_del_token():
    assert api_token.extraer_token_bearer("bEaReR AbCdEf") == "AbCdEf"


# --- configuración del TTL en create_app ----------------------------------

def test_ttl_por_defecto_es_8_horas(entorno_app):
    app = create_app()
    assert app.config["API_TOKEN_TTL_HOURS"] == 8


@pytest.mark.parametrize("valor, esperado", [("1", 1), ("2.5", 2.5), (" 12 ", 12)])
def test_ttl_valido_se_toma_del_entorno(entorno_app, valor, esperado):
    entorno_app.setenv("API_TOKEN_TTL_HOURS", valor)
    app = create_app()
    assert app.config["API_TOKEN_TTL_HOURS"] == esperado
    assert isinstance(app.config["API_TOKEN_TTL_HOURS"], (int, float))


@pytest.mark.parametrize(
    "valor", ["abc", "0", "-1", "-0.5", "", "   ", "nan", "inf", "-inf"]
)
def test_ttl_invalido_hace_fallar_el_arranque(entorno_app, valor):
    entorno_app.setenv("API_TOKEN_TTL_HOURS", valor)
    with pytest.raises(ValueError, match="API_TOKEN_TTL_HOURS"):
        create_app()