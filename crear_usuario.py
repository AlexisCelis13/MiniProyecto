"""Crea (o restablece la contraseña de) un usuario de usuarios_sistema con hash bcrypt.

Uso:
    python crear_usuario.py --username admin --rol admin
    python crear_usuario.py --username admin --rol admin --restablecer
La contraseña se pide por teclado, así no queda en el historial de la terminal.
"""
import argparse
import getpass
import re
import sys

from app import db, security


def main():
    ap = argparse.ArgumentParser(description="Alta de usuarios del sistema")
    ap.add_argument("--username", required=True)
    ap.add_argument("--rol", required=True, choices=["admin", "analista"])
    ap.add_argument("--restablecer", action="store_true",
                    help="cambia la contraseña si el usuario ya existe")
    args = ap.parse_args()

    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,40}", args.username):
        sys.exit("El username debe tener de 3 a 40 caracteres (letras, números, _ . -)")

    pwd = getpass.getpass("Contraseña: ")
    if pwd != getpass.getpass("Repite la contraseña: "):
        sys.exit("Las contraseñas no coinciden")
    if len(pwd) < 10:
        sys.exit("La contraseña debe tener al menos 10 caracteres")
    if pwd.lower() == args.username.lower():
        sys.exit("La contraseña no puede ser igual al username")
    try:
        hash_pwd = security.hashear(pwd)
    except ValueError as e:
        sys.exit(str(e))

    with db.conexion() as cx, cx.cursor() as cur:
        cur.execute("SELECT id_usuario_sistema FROM usuarios_sistema WHERE username = %s", (args.username,))
        existe = cur.fetchone()
        if existe and not args.restablecer:
            sys.exit("Ese usuario ya existe. Usa --restablecer para cambiar su contraseña.")
        if existe:
            cur.execute("UPDATE usuarios_sistema SET password_hash = %s, rol = %s, activo = TRUE "
                        "WHERE username = %s", (hash_pwd, args.rol, args.username))
            print(f"Contraseña actualizada para {args.username}")
        else:
            cur.execute("INSERT INTO usuarios_sistema (username, password_hash, rol) VALUES (%s, %s, %s)",
                        (args.username, hash_pwd, args.rol))
            print(f"Usuario {args.username} creado con rol {args.rol}")
        cx.commit()


if __name__ == "__main__":
    main()
