"""Conexión a TiDB Cloud. Misma lógica de conexión segura que usé en el ETL."""
from contextlib import contextmanager

import pymysql
import pymysql.cursors

from . import config


def _parametros():
    params = dict(
        host=config.DB_HOST, port=config.DB_PORT, user=config.DB_USER,
        password=config.DB_PASSWORD, database=config.DB_NAME,
        charset="utf8mb4", autocommit=False,
        cursorclass=pymysql.cursors.DictCursor,
    )
    if config.DB_SSL:
        import certifi
        params.update(ssl_ca=certifi.where(), ssl_verify_cert=True, ssl_verify_identity=True)
    return params


@contextmanager
def conexion():
    cx = pymysql.connect(**_parametros())
    try:
        yield cx
    finally:
        cx.close()


def buscar_usuario(username):
    """Devuelve la fila de usuarios_sistema o None si no existe."""
    with conexion() as cx, cx.cursor() as cur:
        cur.execute(
            "SELECT id_usuario_sistema, username, password_hash, rol, activo "
            "FROM usuarios_sistema WHERE username = %s",
            (username,),
        )
        return cur.fetchone()
