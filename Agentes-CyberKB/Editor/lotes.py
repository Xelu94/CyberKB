"""Envio de peticiones por la Batch API de Anthropic, para las evaluaciones del Editor.

La Batch API cobra la mitad de todos los tokens a cambio de no responder al momento: la
mayoria de lotes termina en menos de una hora y caduca a las 24 h. Encaja con las
evaluaciones (Escritor y Agrupador), donde se fue el 98 % del gasto del 2026-10-31, y no
con el procesado en vivo de la app (informe «Reducir gasto APIs en CyberKB»).

El lote no admite el respaldo del servidor (`betas`/`fallbacks`): se quitan. El id del
lote se guarda en la carpeta de resultados, asi que si el proceso se corta, volver a
lanzarlo recoge el mismo lote en vez de pagar otro.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import presupuesto

# Campos de la peticion directa que el lote no acepta.
_SOLO_DIRECTO = ("betas", "fallbacks")


def parametros(argumentos: dict) -> dict:
    """La misma peticion que la llamada directa, sin lo que el lote no admite."""
    return {k: v for k, v in argumentos.items() if k not in _SOLO_DIRECTO}


def _salida_media(agente: str, operacion: str) -> float | None:
    """Tokens de salida medios de esa operacion, segun el libro de gasto (con el
    razonamiento incluido, que se cobra como salida). None si aun no hay historial."""
    try:
        vistos = [json.loads(l) for l in presupuesto._libro().read_text(encoding="utf-8").splitlines()]
    except (OSError, ValueError):
        return None
    salidas = [d["salida"] for d in vistos if d.get("agente") == agente
               and d.get("operacion") == operacion and isinstance(d.get("salida"), int)]
    return sum(salidas) / len(salidas) if salidas else None


def estimar(cliente, peticiones: dict[str, dict], agente: str, operacion: str, lote: bool = True) -> float:
    """Coste aproximado en dolares de enviar `peticiones`, antes de enviarlas.

    Entrada: el endpoint de recuento de tokens (gratis); si falla, ~3,5 caracteres por
    token. Salida: la media historica de esa operacion en el libro, o un cuarto de
    max_tokens si no hay historial. Sin cache: es el caso caro."""
    media = _salida_media(agente, operacion)
    total = 0.0
    for p in peticiones.values():
        p = parametros(p)
        try:
            entrada = cliente.messages.count_tokens(
                model=p["model"], system=p.get("system"), messages=p["messages"],
                **({"thinking": p["thinking"]} if "thinking" in p else {})).input_tokens
        except Exception:
            entrada = int(len(json.dumps([p.get("system"), p["messages"]], ensure_ascii=False)) / 3.5)
        salida = int(media if media is not None else p.get("max_tokens", 8000) / 4)
        uso = type("Uso", (), {"input_tokens": entrada, "output_tokens": salida,
                               "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0})()
        total += presupuesto.coste_usd(p["model"], uso) or 0
    return total * (presupuesto.CFG["descuento_lote"] if lote else 1)


def confirmar(coste: float, preguntar=input, aviso=print) -> bool:
    """Ensena la estimacion y decide si se lanza: no si no cabe en el presupuesto del
    dia o del mes; pregunta si pasa de `confirmar_evals_desde_usd`; si no, si."""
    estado = presupuesto.estado()
    queda = min(estado["limite_diario_usd"] - estado["hoy_usd"], estado["limite_mensual_usd"] - estado["mes_usd"])
    aviso(f"Coste estimado: ~{coste:.2f} $ · queda de presupuesto: {max(queda, 0):.2f} $ "
          f"(hoy {estado['hoy_usd']:.2f} de {estado['limite_diario_usd']:.2f} $)")
    if coste > queda:
        aviso("No cabe en el presupuesto: no se lanza. Sube el límite en Editor/presupuesto.json "
              "o lanza menos casos o rondas.")
        return False
    if coste >= presupuesto.CFG.get("confirmar_evals_desde_usd", 0.5):
        return preguntar("¿Lanzar? [s/N] ").strip().lower() in ("s", "si", "sí", "y", "yes")
    return True


def ejecutar(cliente, peticiones: dict[str, dict], agente: str, operacion: str,
             registro: Path, carpeta: Path, nombre: str = "lote",
             espera: float = 30, aviso=print) -> dict[str, object]:
    """Envia `peticiones` ({custom_id: argumentos}) en un lote, espera a que termine y
    devuelve {custom_id: Message}, o {custom_id: "motivo"} si esa peticion fallo.

    Cada respuesta se apunta en `registro` y en el libro comun con el descuento de lote.
    `carpeta/nombre.json` guarda el id del lote para poder retomarlo."""
    if not peticiones:
        return {}
    fichero = Path(carpeta) / f"{nombre}.json"
    if fichero.exists():
        lote_id = json.loads(fichero.read_text(encoding="utf-8"))["id"]
        aviso(f"Retomando el lote {lote_id} ({nombre}).")
    else:
        presupuesto.comprobar()
        lote = cliente.messages.batches.create(requests=[
            {"custom_id": cid, "params": parametros(p)} for cid, p in peticiones.items()])
        lote_id = lote.id
        fichero.write_text(json.dumps({"id": lote_id, "peticiones": len(peticiones)}), encoding="utf-8")
        aviso(f"Lote {lote_id} enviado: {len(peticiones)} peticiones ({nombre}). "
              "Suele tardar menos de una hora.")

    while True:
        lote = cliente.messages.batches.retrieve(lote_id)
        if lote.processing_status == "ended":
            break
        c = lote.request_counts
        aviso(f"  … {c.succeeded + c.errored + c.canceled + c.expired}/{len(peticiones)} listas")
        time.sleep(espera)

    resultados: dict[str, object] = {}
    for r in cliente.messages.batches.results(lote_id):
        if r.result.type == "succeeded":
            resultados[r.custom_id] = r.result.message
            presupuesto.registrar(agente, operacion, r.result.message, registro, lote=True)
        else:
            detalle = getattr(getattr(r.result, "error", None), "error", None)
            resultados[r.custom_id] = f"{r.result.type}: {getattr(detalle, 'message', '') or r.result.type}"
    for cid in peticiones:
        resultados.setdefault(cid, "sin resultado")
    return resultados
