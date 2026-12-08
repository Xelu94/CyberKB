"""Progreso en vivo del pipeline de agentes.

La app corre en un solo proceso. Cada agente marca el paso dentro del workspace
activo y el frontend lo sondea con GET /api/progress?workspace_id=... para pintar
la tira de pasos en tiempo real. Todos los agentes viven en el mismo proceso
(main.py monta sus routers juntos), por eso este módulo compartido les vale a todos.
"""
import threading
import time

_lock = threading.Lock()
_estados: dict[int, dict] = {}

# Orden canónico de los pasos; el frontend mapea cada id a su etiqueta.
PASOS = ("cinefilo", "escritor", "agrupador", "bbdd", "obsi")


def _estado(workspace_id: int) -> dict:
    return _estados.setdefault(workspace_id, {"paso": None, "activo": False, "ts": 0.0})


def iniciar(workspace_id: int):
    """Arranca una vuelta nueva (borra el paso de la anterior)."""
    with _lock:
        _estado(workspace_id).update(paso=None, activo=True, ts=time.time())


def set_paso(paso, workspace_id: int):
    """Marca el agente que está trabajando ahora mismo."""
    with _lock:
        _estado(workspace_id).update(paso=paso, activo=True, ts=time.time())


def terminar(workspace_id: int):
    with _lock:
        _estado(workspace_id)["activo"] = False


def get(workspace_id: int):
    with _lock:
        return dict(_estado(workspace_id))
