from datetime import datetime, timezone

import pytest

from app import reglas

CANALES = {1: "Telegram", 2: "Facebook"}
TEMAS = {1: "arte", 2: "musica"}
ETIQUETAS = {"arte": 1, "aviso": 2}
CON_CONSENTIMIENTO = {"id_usuario": "U000001", "id_ubicacion": 20, "consentimiento_datos": "si"}
SIN_CONSENTIMIENTO = {"id_usuario": "U000002", "id_ubicacion": None, "consentimiento_datos": "no"}


def datos(**extra):
    base = {"id_usuario": "U000001", "id_canal": 2, "id_tema": 1, "tipo": "mensaje",
            "texto": "  Hola comunidad  ", "sentimiento": 0.456, "idioma": "es",
            "dispositivo": "Web", "reacciones_recibidas": 0, "etiquetas": ["Arte", "arte"]}
    base.update(extra)
    return base


def preparar(d, usuario=CON_CONSENTIMIENTO):
    return reglas.preparar(d, CANALES, TEMAS, ETIQUETAS, usuario)


def test_caso_correcto_normaliza():
    fila, etiquetas = preparar(datos())
    assert fila["texto"] == "Hola comunidad" and fila["longitud_texto"] == 14
    assert fila["sentimiento"] == 0.46
    assert etiquetas == [1]                      # sin repetidas y sin importar mayúsculas
    assert fila["id_ubicacion"] == 20


def test_usuario_sin_consentimiento_no_guarda_ubicacion():
    fila, _ = preparar(datos(id_usuario="U000002"), SIN_CONSENTIMIENTO)
    assert fila["id_ubicacion"] is None


def test_reaccion_sin_texto_y_longitud_cero():
    fila, _ = preparar(datos(tipo="reaccion", texto=None))
    assert fila["texto"] is None and fila["longitud_texto"] == 0


def test_reaccion_con_texto_se_rechaza():
    with pytest.raises(reglas.ReglaError):
        preparar(datos(tipo="reaccion"))


def test_mensaje_sin_texto_se_rechaza():
    with pytest.raises(reglas.ReglaError):
        preparar(datos(texto="   "))


def test_referencias_inexistentes_se_reportan_todas():
    with pytest.raises(reglas.ReglaError) as e:
        reglas.preparar(datos(id_canal=9, id_tema=9, etiquetas=["nada"]),
                        CANALES, TEMAS, ETIQUETAS, None)
    assert len(e.value.mensajes) == 4


def test_fecha_con_zona_horaria_se_pasa_a_utc():
    de_merida = datetime.fromisoformat("2026-11-10T08:00:00-06:00")
    fila, _ = preparar(datos(fecha_hora=de_merida))
    assert fila["fecha_hora"] == datetime(2026, 11, 10, 14, 0, 0)
    assert fila["fecha_hora"].tzinfo is None
    assert reglas._fecha_utc(None) <= datetime.now(timezone.utc).replace(tzinfo=None)
