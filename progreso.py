"""Progreso en vivo del pipeline de agentes.

La app corre en un solo proceso y atiende un pipeline a la vez, así que basta un
estado global (no hace falta un id de trabajo por petición). Cada agente marca su
paso al empezar y el frontend lo sondea con GET /api/progress para pintar la tira
de pasos en tiempo real. Todos los agentes viven en el mismo proceso (main.py monta
sus routers juntos), por eso este módulo compartido les vale a todos.
"""
import threading
import time
from pathlib import Path

_lock = threading.Lock()
# "aviso": texto para el frontend (p. ej. "reintentando…"), que lo pinta en amarillo.
# "cancelando": se pidió cancelar y la vuelta está parando.
# "cancelable": False desde que empieza a guardar (Agente-BBDD): ya no se puede cancelar.
_estado = {"paso": None, "activo": False, "ts": 0.0, "aviso": None,
           "cancelando": False, "cancelable": False}
_ocupado = False
_cancelar = False
_sin_retorno = False
_ficheros: list[Path] = []  # ficheros que ha creado esta vuelta (se borran si se cancela)

# Orden canónico de los pasos; el frontend mapea cada id a su etiqueta.
PASOS = ("cinefilo", "escritor", "agrupador", "bbdd", "obsi")
# Desde este paso la vuelta guarda en la BBDD y en el vault: ya no se puede cancelar.
PASO_SIN_RETORNO = "bbdd"

MSG_OCUPADO = "Ya hay un proceso en curso; espera a que termine."
MSG_CANCELADO = "Proceso cancelado. Se han borrado los datos que había generado."
MSG_SIN_PROCESO = "No hay ningún proceso en curso que cancelar."
MSG_GUARDANDO = "El proceso ya está guardando en la base de datos; no se puede cancelar."


class Ocupado(Exception):
    """Ya hay una vuelta del pipeline en marcha: el estado es global y dos a la
    vez se pisarían la tira de pasos (y la primera en acabar cortaría a la otra)."""


class Cancelado(Exception):
    """El usuario canceló la vuelta. Cada agente lo lanza al empezar su paso o al
    terminar una operación larga; main.py lo convierte en un 409 con
    `cancelado: true` para que el agente que lo llamó por HTTP no siga."""


# ─── Cancelar ─────────────────────────────────────────────────────────────────
# Solo se puede cancelar hasta que la vuelta empieza a guardar (Agente-BBDD). Hasta
# ahí no ha tocado la BBDD ni el vault: lo único que ha creado son sus propios
# ficheros (vídeo de Cinéfilo, resumen/PDF del Escritor, agrupación del Agrupador),
# que cada agente apunta con registrar_fichero() y se borran al cancelar. Así nunca
# se toca nada de otra persona (pensado para cuando haya usuarios y grupos), cosa que
# sí pasaba restaurando una copia entera de la BBDD.

def iniciar():
    """Arranca una vuelta nueva (borra el paso de la anterior). Lanza Ocupado si
    ya hay una en marcha; quien la llama debe llamar a terminar() al acabar."""
    global _ocupado, _cancelar, _sin_retorno
    with _lock:
        if _ocupado:
            raise Ocupado(MSG_OCUPADO)
        _ocupado = True
        _cancelar = False
        _sin_retorno = False
        _ficheros.clear()
        _estado.update(paso=None, activo=True, ts=time.time(), aviso=None,
                       cancelando=False, cancelable=True)


def registrar_fichero(ruta):
    """Un agente apunta un fichero que acaba de crear en esta vuelta."""
    with _lock:
        if _ocupado:
            _ficheros.append(Path(ruta))


def solicitar_cancelacion() -> str:
    """Pide parar la vuelta en curso. Devuelve "ok", "sin_proceso" o "guardando"."""
    global _cancelar
    with _lock:
        if not _ocupado:
            return "sin_proceso"
        if _sin_retorno:
            return "guardando"
        _cancelar = True
        _estado.update(cancelando=True, ts=time.time())
        return "ok"


def cancelado() -> bool:
    with _lock:
        return _ocupado and _cancelar


def comprobar():
    """Punto de corte: los agentes lo llaman entre pasos y tras cada operación
    larga (descarga, llamada a Claude). Una llamada ya lanzada no se puede cortar a
    mitad; su resultado se descarta aquí."""
    if cancelado():
        raise Cancelado(MSG_CANCELADO)


def set_paso(paso):
    """Marca el agente que está trabajando ahora mismo. Fuera de una vuelta del
    Editor (reindexar, re-extraer, forense) no marca "activo": nadie llamaría
    después a terminar() y el estado se quedaría colgado. Si se pidió cancelar, el
    agente no empieza su paso. Al llegar a Agente-BBDD la vuelta pasa a no
    cancelable, en el mismo bloqueo, para que no se cuele una cancelación justo ahí."""
    global _sin_retorno
    with _lock:
        if _ocupado and _cancelar:
            raise Cancelado(MSG_CANCELADO)
        if _ocupado and paso == PASO_SIN_RETORNO:
            _sin_retorno = True
        _estado.update(paso=paso, activo=_ocupado, ts=time.time(),
                       cancelable=_ocupado and not _sin_retorno)


def set_aviso(texto):
    """Mensaje transitorio para el frontend (p. ej. un reintento en curso)."""
    with _lock:
        _estado.update(aviso=texto, ts=time.time())


def limpiar_aviso():
    with _lock:
        _estado["aviso"] = None


def terminar() -> bool:
    """Cierra la vuelta. Si se canceló, borra los ficheros que creó y devuelve True
    para que el endpoint responda «cancelado» en vez del resultado."""
    global _ocupado, _cancelar, _sin_retorno
    with _lock:
        cancelar = _ocupado and _cancelar
        creados = list(_ficheros)
        _ficheros.clear()
    if cancelar:
        for f in creados:
            try:
                f.unlink(missing_ok=True)
            except OSError:
                pass
    with _lock:
        _ocupado = False
        _cancelar = False
        _sin_retorno = False
        _estado.update(activo=False, aviso=None, cancelando=False, cancelable=False)
    return cancelar


def get():
    with _lock:
        return dict(_estado)
