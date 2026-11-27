"""Configuración leída de variables de entorno (o del archivo .env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent.parent
load_dotenv(BASE / ".env")


def _requerida(nombre):
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno {nombre}. Revisa tu archivo .env")
    return valor


DB_HOST = _requerida("DB_HOST")
DB_PORT = int(os.getenv("DB_PORT", "4000"))
DB_USER = _requerida("DB_USER")
DB_PASSWORD = _requerida("DB_PASSWORD")
DB_NAME = _requerida("DB_NAME")
DB_SSL = os.getenv("DB_SSL", "true").lower() != "false"

JWT_SECRET = _requerida("JWT_SECRET")
if len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET debe tener al menos 32 caracteres")
JWT_MINUTOS = int(os.getenv("JWT_MINUTOS", "60"))

COOKIE_NAME = "c360_token"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
