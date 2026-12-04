"""Coste y presupuesto de las llamadas a la API de Claude, comun a los agentes del Editor.

Cada agente apunta sus llamadas en su registro de siempre (`CONSUMO_LOG`, por defecto
`Editor/consumo_tokens.jsonl`; las evaluaciones lo cambian a su carpeta) y, ademas, en
`gasto_api.jsonl`, el libro comun que suma todo lo que se gasta: app y evaluaciones,
porque el saldo de Anthropic es uno solo. Antes de cada llamada, `comprobar()` corta si
se ha pasado el limite diario o mensual de `presupuesto.json`.

Motivo (2026-10-31): ese dia se agoto el saldo a mitad de una evaluacion y los agentes
solo devolvian el error generico. Ver `Agentes/reports/Reducir gasto APIs en CyberKB.md`.

Nunca rompe una peticion por un fallo propio: si no puede leer o escribir el libro,
deja pasar la llamada.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CFG = json.loads((BASE_DIR / "presupuesto.json").read_text(encoding="utf-8"))
MENSAJES = CFG["mensajes"]


class PresupuestoAgotado(Exception):
    """Se ha pasado el limite propio, o Anthropic ha cortado por saldo o por limite de
    la cuenta. No se reintenta: el mensaje es para el usuario tal cual."""


def _libro() -> Path:
    return Path(os.getenv("GASTO_LOG") or BASE_DIR / "gasto_api.jsonl")


def _limite(clave: str, variable: str) -> float:
    try:
        return float(os.getenv(variable) or CFG[clave])
    except (TypeError, ValueError):
        return float(CFG[clave])


def coste_usd(modelo: str | None, uso) -> float | None:
    """Coste de una llamada segun los tokens de `usage`. None si el modelo no tiene
    precio en presupuesto.json (se registra igual, sin coste)."""
    precio = None
    for nombre in sorted(CFG["precios"], key=len, reverse=True):  # opus-5-5 antes que opus-5
        if modelo and modelo.startswith(nombre):
            precio = CFG["precios"][nombre]
            break
    if precio is None:
        return None
    entrada = uso.input_tokens or 0
    lectura = getattr(uso, "cache_read_input_tokens", 0) or 0
    escritura = getattr(uso, "cache_creation_input_tokens", 0) or 0
    salida = uso.output_tokens or 0
    por_entrada = precio["entrada"]
    por_salida = precio["salida"]
    recargo = precio.get("recargo_contexto_largo")
    if recargo and entrada + lectura + escritura > recargo["desde_tokens"]:
        por_entrada *= recargo["multiplicador"]
        por_salida *= recargo["multiplicador"]
    por_lectura = precio.get("lectura_cache_fija", por_entrada * precio.get("lectura_cache", 0.1))
    return round((entrada * por_entrada + escritura * por_entrada * CFG["escritura_cache"]
                  + lectura * por_lectura + salida * por_salida) / 1e6, 6)


def registrar(agente: str, operacion: str, respuesta, registro: Path, lote: bool = False) -> None:
    """Apunta la llamada en el registro del agente y en el libro comun, con su coste.
    `lote`: vino de la Batch API, que cobra la mitad de todos los tokens."""
    try:
        uso = respuesta.usage
        linea = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "agente": agente,
            "operacion": operacion,
            "modelo": respuesta.model,
            "stop": respuesta.stop_reason,
            "entrada": uso.input_tokens,
            "salida": uso.output_tokens,
            "cache_lectura": uso.cache_read_input_tokens or 0,
            "cache_escritura": uso.cache_creation_input_tokens or 0,
            "coste_usd": coste_usd(respuesta.model, uso),
        }
        if lote:
            linea["lote"] = True
            if linea["coste_usd"] is not None:
                linea["coste_usd"] = round(linea["coste_usd"] * CFG["descuento_lote"], 6)
    except (AttributeError, TypeError):
        return
    libro = _libro()
    destinos = [registro] if Path(registro).resolve() == libro.resolve() else [registro, libro]
    for destino in destinos:
        try:
            with Path(destino).open("a", encoding="utf-8") as f:
                f.write(json.dumps(linea) + "\n")
        except OSError:
            pass


def gastado() -> tuple[float, float]:
    """(hoy, este mes) en dolares, segun el libro comun. Dias y meses en UTC, como las
    marcas de tiempo del registro."""
    ahora = datetime.now(timezone.utc)
    dia, mes = ahora.strftime("%Y-%m-%d"), ahora.strftime("%Y-%m")
    hoy = total_mes = 0.0
    try:
        with _libro().open(encoding="utf-8") as f:
            for linea in f:
                try:
                    d = json.loads(linea)
                    ts, coste = d.get("ts", ""), float(d.get("coste_usd") or 0)
                except (ValueError, TypeError, AttributeError):
                    continue
                if ts.startswith(mes):
                    total_mes += coste
                    if ts.startswith(dia):
                        hoy += coste
    except OSError:
        pass
    return hoy, total_mes


def estado() -> dict:
    """Gasto y limites, para mostrarlos (aviso al pasar `aviso_porcentaje`)."""
    hoy, mes = gastado()
    diario = _limite("limite_diario_usd", "CYBERKB_PRESUPUESTO_DIARIO")
    mensual = _limite("limite_mensual_usd", "CYBERKB_PRESUPUESTO_MENSUAL")
    uso = max(hoy / diario if diario else 0, mes / mensual if mensual else 0) * 100
    return {"hoy_usd": round(hoy, 4), "limite_diario_usd": diario,
            "mes_usd": round(mes, 4), "limite_mensual_usd": mensual,
            "porcentaje": round(uso, 1), "aviso": uso >= CFG["aviso_porcentaje"]}


def comprobar() -> None:
    """Llamar antes de cada peticion a la API. Corta con PresupuestoAgotado si las
    llamadas estan pausadas o se ha llegado al limite diario o mensual."""
    if os.getenv("CYBERKB_IA_PAUSADA", "").strip() in ("1", "true", "si", "sí"):
        raise PresupuestoAgotado(MENSAJES["pausa"])
    hoy, mes = gastado()
    diario = _limite("limite_diario_usd", "CYBERKB_PRESUPUESTO_DIARIO")
    mensual = _limite("limite_mensual_usd", "CYBERKB_PRESUPUESTO_MENSUAL")
    if hoy >= diario:
        raise PresupuestoAgotado(MENSAJES["diario"].format(gastado=hoy, limite=diario))
    if mes >= mensual:
        raise PresupuestoAgotado(MENSAJES["mensual"].format(gastado=mes, limite=mensual))


def error_de_cuenta(exc: BaseException) -> PresupuestoAgotado | None:
    """Traduce los errores de Anthropic que no se arreglan reintentando: saldo agotado
    (400 «credit balance is too low»), limite propio de la cuenta (400 «usage limits») y
    tope del nivel (429 `enforced_spend_limit_reached`). None para cualquier otro."""
    if isinstance(exc, PresupuestoAgotado):
        return exc
    estado_http = getattr(exc, "status_code", None)
    texto = str(exc).lower()
    if estado_http == 400 and "credit balance" in texto:
        return PresupuestoAgotado(MENSAJES["saldo"])
    if (estado_http == 400 and "usage limit" in texto) or \
            (estado_http == 429 and "spend_limit" in texto):
        return PresupuestoAgotado(MENSAJES["limite_cuenta"])
    return None
