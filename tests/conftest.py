import os

# Valores falsos solo para las pruebas: no se toca la base real.
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_USER", "prueba")
os.environ.setdefault("DB_PASSWORD", "prueba")
os.environ.setdefault("DB_NAME", "prueba")
os.environ.setdefault("DB_SSL", "false")
os.environ.setdefault("JWT_SECRET", "x" * 40)
