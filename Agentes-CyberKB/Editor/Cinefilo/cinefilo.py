"""Agente Cinefilo de CyberKB.

Convierte un video en texto: descarga sus subtitulos oficiales o, si no los tiene,
transcribe su audio. Comprueba que el material sea ciberseguridad, guarda el resultado
en JSON y se lo entrega al agente Escritor.

Para engancharlo en main.py. El repositorio de agentes es hermano del de la app y su
nombre lleva guion, asi que no se puede importar como paquete:

    import sys
    from pathlib import Path
    sys.path.insert(0, str(
        Path(__file__).resolve().parent.parent / "Agentes-CyberKB" / "Editor" / "Cinefilo"
    ))
    from cinefilo import router as cinefilo_router
    app.include_router(cinefilo_router)
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path
from shutil import rmtree
from urllib.parse import urlsplit

import anthropic
import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
# yt_dlp y openai se importan dentro de las funciones que los usan: juntos suman
# ~510 ms del arranque de la app (~18 %) y solo hacen falta al procesar un video
# (perfil del 2026-11-02, regla de imports perezosos del Perfilador).

# Coste y presupuesto, comun a los agentes del Editor: vive en la carpeta de arriba.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import presupuesto  # noqa: E402
import procesados  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))

CLASIFICADOR = CFG["clasificador"]
SUBTITULOS = CFG["subtitulos"]
TRANSCRIPCION = CFG["transcripcion"]
LIMITES = CFG["limites"]
RED = CFG["red"]
ERRORES = CFG["errores"]

# Cuelga de la carpeta del agente, no del directorio desde el que se arranque el
# proceso: asi los videos procesados viven siempre junto al Cinefilo.
SALIDA_DIR = Path(
    os.getenv("CINEFILO_OUTPUT_DIR") or BASE_DIR / CFG["salida"]["directorio"]
).resolve()
SALIDA_DIR.mkdir(parents=True, exist_ok=True)

ESCRITOR_URL = os.getenv("ESCRITOR_URL", CFG["escritor"]["url"])

router = APIRouter(prefix="/api/cinefilo", tags=["cinefilo"])


class PeticionVideo(BaseModel):
    url: str
    titulo: str | None = None
    # «Procesar de nuevo» desde el aviso de video ya procesado (mockup, artboard 5a).
    reprocesar: bool = False


ESQUEMA_CLASIFICACION = {
    "type": "object",
    "properties": {
        "es_ciberseguridad": {"type": "boolean"},
        "certeza": {"type": "number"},
        "temas": {"type": "array", "items": {"type": "string"}},
        "motivo": {"type": "string"},
    },
    "required": ["es_ciberseguridad", "certeza", "temas", "motivo"],
    "additionalProperties": False,
}


def _visibles(texto: str) -> int:
    """Cuenta solo caracteres con contenido.

    Descarta separadores (Z*) y caracteres de control o invisibles (C*): una
    transcripcion de un video mudo, o unos subtitulos rotos, pueden sumar miles
    de caracteres que no dicen nada y superar asi el minimo.
    """
    return sum(1 for c in texto if unicodedata.category(c)[0] not in "ZC")


def _error_url() -> HTTPException:
    return HTTPException(400, ERRORES["url_invalida"])


def _error_tema() -> HTTPException:
    return HTTPException(422, ERRORES["no_ciberseguridad"])


def _error_sin_subtitulos() -> HTTPException:
    """El video no tiene subtitulos oficiales usables y no hay OPENAI_API_KEY para
    transcribir su audio con Whisper, asi que no se puede sacar el texto."""
    return HTTPException(422, ERRORES["sin_subtitulos"])


def _error_generico() -> HTTPException:
    return HTTPException(500, ERRORES["generico"])


# --------------------------------------------------------------------------- red


def _validar_url(url: str) -> None:
    """Rechaza lo que no sea una URL publica http(s). Cierra la via SSRF mas obvia."""
    partes = urlsplit(url.strip())
    if partes.scheme not in RED["esquemas_permitidos"] or not partes.hostname:
        raise _error_url()

    if not RED["bloquear_direcciones_privadas"]:
        return

    try:
        resueltas = socket.getaddrinfo(partes.hostname, None)
    except socket.gaierror:
        raise _error_url()

    for familia in resueltas:
        ip = ipaddress.ip_address(familia[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise _error_url()


# ------------------------------------------------------------------------ yt-dlp


def _inspeccionar(url: str) -> dict:
    """Lee los metadatos del video sin descargarlo."""
    import yt_dlp

    opciones = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": LIMITES["timeout_descarga_segundos"],
    }
    try:
        with yt_dlp.YoutubeDL(opciones) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception:
        raise _error_url()

    if not info or info.get("_type") == "playlist":
        raise _error_url()

    duracion = info.get("duration")
    if not duracion or duracion <= 0:
        raise _error_url()
    if duracion > LIMITES["duracion_maxima_segundos"]:
        raise _error_url()

    return info


def _url_subtitulos(info: dict, automaticos: bool = False) -> str | None:
    """Localiza la pista de subtitulos oficiales o, con automaticos=True, la que YouTube
    genera por reconocimiento de voz en el idioma original del video."""
    if automaticos:
        # YouTube ofrece ~150 pistas automaticas, casi todas traducciones automaticas de
        # la original (verificado el 2026-10-31). Solo vale la original, marcada "-orig".
        pistas = {
            etiqueta: formatos
            for etiqueta, formatos in (info.get("automatic_captions") or {}).items()
            if etiqueta.lower().endswith("-orig")
        }
    elif SUBTITULOS["usar_oficiales"]:
        pistas = info.get("subtitles") or {}
        if SUBTITULOS["usar_automaticos"]:
            pistas = {**(info.get("automatic_captions") or {}), **pistas}
    else:
        return None

    for idioma in SUBTITULOS["idiomas"]:
        for etiqueta, formatos in pistas.items():
            if not etiqueta.lower().startswith(idioma):
                continue
            for formato in formatos:
                if formato.get("ext") == SUBTITULOS["formato"] and formato.get("url"):
                    return formato["url"]
    return None


def _descargar_subtitulos(url_pista: str) -> str | None:
    try:
        respuesta = httpx.get(
            url_pista,
            timeout=LIMITES["timeout_descarga_segundos"],
            follow_redirects=True,
        )
        respuesta.raise_for_status()
    except httpx.HTTPError:
        return None

    texto = _vtt_a_texto(respuesta.text)
    return texto or None


def _vtt_a_texto(vtt: str) -> str:
    """Extrae el dialogo de un WebVTT: sin marcas de tiempo, etiquetas ni repeticiones."""
    lineas: list[str] = []
    for linea in vtt.splitlines():
        linea = linea.strip()
        if not linea or "-->" in linea or linea.startswith(("WEBVTT", "NOTE", "STYLE", "Kind:", "Language:")):
            continue
        if linea.isdigit():
            continue
        linea = re.sub(r"<[^>]+>", "", linea).strip()
        # Los subtitulos rodantes repiten la linea anterior en cada fotograma de texto.
        if linea and (not lineas or lineas[-1] != linea):
            lineas.append(linea)
    return " ".join(lineas)


def _descargar_audio(url: str, destino: Path) -> Path:
    """Descarga la mejor pista de audio disponible."""
    import yt_dlp

    opciones = {
        "format": "bestaudio/best",
        "outtmpl": str(destino / "audio.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": LIMITES["timeout_descarga_segundos"],
    }
    try:
        with yt_dlp.YoutubeDL(opciones) as ydl:
            ydl.extract_info(url, download=True)
    except Exception:
        raise _error_url()

    descargados = list(destino.glob("audio.*"))
    if not descargados:
        raise _error_generico()
    return descargados[0]


# ------------------------------------------------------------------------ ffmpeg


def _ffmpeg(argumentos: list[str]) -> None:
    try:
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *argumentos],
            check=True,
            capture_output=True,
            timeout=LIMITES["timeout_ffmpeg_segundos"],
        )
    except (subprocess.SubprocessError, OSError):
        raise _error_generico()


def _preparar_audio(origen: Path) -> list[Path]:
    """Normaliza a mono 16 kHz —lo que espera un motor de voz— y trocea si hace falta.

    La normalizacion recorta el peso en mas de un orden de magnitud, de modo que la
    mayoria de videos caben en una sola peticion pese al limite de 25 MB.
    """
    normalizado = origen.parent / "normalizado.m4a"
    _ffmpeg(["-i", str(origen), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "aac", "-b:a", "32k", str(normalizado)])

    if normalizado.stat().st_size <= 24 * 1024 * 1024:
        return [normalizado]

    _ffmpeg([
        "-i", str(normalizado),
        "-f", "segment",
        "-segment_time", str(LIMITES["troceo_segundos"]),
        "-reset_timestamps", "1",
        "-c", "copy",
        str(origen.parent / "parte_%03d.m4a"),
    ])
    partes = sorted(origen.parent.glob("parte_*.m4a"))
    if not partes:
        raise _error_generico()
    return partes


# ------------------------------------------------------------------------- openai


def _transcribir(partes: list[Path]) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise _error_sin_subtitulos()
    from openai import OpenAI

    cliente = OpenAI(api_key=api_key, timeout=LIMITES["timeout_transcripcion_segundos"])

    trozos: list[str] = []
    for parte in partes:
        for intento in range(TRANSCRIPCION["max_reintentos"] + 1):
            try:
                with open(parte, "rb") as audio:
                    peticion = {
                        "model": TRANSCRIPCION["modelo"],
                        "file": audio,
                        "prompt": TRANSCRIPCION["terminos_dominio"],
                    }
                    if TRANSCRIPCION["idioma"]:
                        peticion["language"] = TRANSCRIPCION["idioma"]
                    trozos.append(cliente.audio.transcriptions.create(**peticion).text)
                break
            except Exception:
                if intento == TRANSCRIPCION["max_reintentos"]:
                    raise _error_generico()
    return " ".join(t.strip() for t in trozos if t.strip())


# ------------------------------------------------------------------------- claude


def _muestra(texto: str, limite: int = 12000) -> str:
    """Recorta conservando principio, centro y final: la materia util no siempre abre."""
    if len(texto) <= limite:
        return texto
    tercio = limite // 3
    centro = (len(texto) - tercio) // 2
    return (
        f"{texto[:tercio]}\n[...]\n"
        f"{texto[centro:centro + tercio]}\n[...]\n"
        f"{texto[-tercio:]}"
    )


CONSUMO_LOG = Path(os.getenv("CONSUMO_LOG") or BASE_DIR.parent / "consumo_tokens.jsonl")


def _prompt_sistema() -> str:
    """El prompt.md sin la nota para quien lo edita: lo que hay hasta la primera linea
    `---` no se envia al modelo (revision del 2026-10-31)."""
    texto = (BASE_DIR / "prompt.md").read_text(encoding="utf-8")
    partes = re.split(r"(?m)^---\s*$", texto, maxsplit=1)
    return partes[1].lstrip() if len(partes) == 2 else texto


def _registrar_consumo(respuesta, operacion: str) -> None:
    """Apunta tokens y coste de la llamada (ver presupuesto.py). Nunca rompe la peticion."""
    presupuesto.registrar("cinefilo", operacion, respuesta, CONSUMO_LOG)


def _llamar_clasificador(api_key: str, modelo: str, contenido: str, modo: str, reintento: bool):
    formato = {"type": "json_schema", "schema": ESQUEMA_CLASIFICACION}
    argumentos = dict(
        model=modelo,
        max_tokens=CLASIFICADOR["max_tokens"],
        system=_prompt_sistema(),
        messages=[{"role": "user", "content": f"MODO: {modo}\n\n{contenido}"}],
    )
    # Haiku 4.5 no soporta thinking adaptativo ni el parametro effort (verificado
    # contra la API real, 2026-09-28). Haiku 5.5 si, y sin effort razona a "medium"
    # por defecto: se manda siempre salvo en la familia 4.
    if not modelo.startswith("claude-haiku-4"):
        argumentos["thinking"] = {"type": "adaptive"}
        argumentos["output_config"] = {"effort": CLASIFICADOR["effort"], "format": formato}
    else:
        argumentos["output_config"] = {"format": formato}
    # No todos los modelos tienen un modelo de respaldo valido (Haiku y Sonnet
    # no tienen ninguno en esta cuenta, verificado via GET /v1/models/<id> con
    # el beta de fallback) -- el parametro solo se manda si hay uno configurado, y
    # nunca en el reintento: el respaldo es valido para el modelo principal, no para otro.
    if CLASIFICADOR.get("modelo_respaldo") and not reintento:
        argumentos["betas"] = ["server-side-fallback-2026-06-01"]
        argumentos["fallbacks"] = [{"model": CLASIFICADOR["modelo_respaldo"]}]

    try:
        respuesta = anthropic.Anthropic(api_key=api_key).beta.messages.create(**argumentos)
    except Exception as e:
        if presupuesto.error_de_cuenta(e):
            raise  # saldo o limite de la cuenta: _procesar lo traduce para el usuario
        raise _error_generico()
    _registrar_consumo(respuesta, f"clasificar-{modo}" + ("-reintento" if reintento else ""))
    return respuesta


def _clasificar(contenido: str, modo: str) -> dict:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise _error_generico()

    presupuesto.comprobar()
    respuesta = _llamar_clasificador(api_key, CLASIFICADOR["modelo"], contenido, modo, reintento=False)
    # Haiku 5.5 tiene un filtro de ciberseguridad propio y no admite respaldo en el
    # servidor: una charla legitima de red team o de exploits podria rechazarse y dar el
    # error generico siempre. Se repite una vez con un modelo sin ese filtro.
    if respuesta.stop_reason == "refusal" and CLASIFICADOR.get("modelo_si_rechaza"):
        presupuesto.comprobar()
        respuesta = _llamar_clasificador(api_key, CLASIFICADOR["modelo_si_rechaza"], contenido, modo, reintento=True)

    if respuesta.stop_reason == "refusal":
        raise _error_generico()

    # El parseo va dentro del control de errores: una respuesta que no sea JSON
    # valido debe salir como error del agente, no como excepcion sin tratar.
    try:
        return json.loads(next(b.text for b in respuesta.content if b.type == "text"))
    except (json.JSONDecodeError, StopIteration):
        raise _error_generico()


def _descarte_por_metadatos(info: dict) -> None:
    """Corta antes de gastar una transcripcion, pero solo ante un 'no' rotundo."""
    duracion = int(info.get("duration") or 0)
    capitulos = [c["title"] for c in info.get("chapters") or [] if c.get("title")]
    ficha = "\n".join(
        filter(None, [
            f"Titulo: {info.get('title', '')}",
            f"Canal: {info.get('uploader', '')}",
            f"Etiquetas: {', '.join(info.get('tags') or [])}",
            f"Descripcion: {(info.get('description') or '')[:2000]}",
            # Solo si el video los trae. Con ellos el clasificador reconoce los titulos
            # vagos de seguridad y descarta lo ajeno con margen sobre el umbral (prueba
            # A/B del 2026-10-30: certeza media en ajenos 0.83 -> 0.93).
            f"Categoria: {', '.join(info['categories'])}" if info.get("categories") else "",
            f"Duracion: {duracion // 60} min {duracion % 60} s" if duracion else "",
            f"Capitulos: {' · '.join(capitulos)}" if capitulos else "",
        ])
    )
    veredicto = _clasificar(ficha, "metadatos")
    if not veredicto["es_ciberseguridad"]:
        if veredicto["certeza"] >= CLASIFICADOR["certeza_minima_para_descartar"]:
            raise _error_tema()


# ----------------------------------------------------------------------- escritor


def _enviar_a_escritor(payload: dict, descripcion: str | None = None,
                       dudoso: bool = False, nota: dict | None = None) -> dict | None:
    """Devuelve la respuesta del Escritor (lleva `pdf_url`, el resumen de esta
    vuelta que la app ofrece para descargar), o None si no llego.

    `dudoso`: el clasificador dijo que no, pero sin certeza para descartar. Si el
    Escritor tambien lo rechaza (422), el usuario ve el mensaje de "no es
    ciberseguridad", no un aviso de entrega fallida."""
    if not ESCRITOR_URL:
        return None
    automaticos = payload["fuente_texto"] == "subtitulos_automaticos"
    try:
        respuesta = httpx.post(
            ESCRITOR_URL,
            json={
                "texto": payload["texto"],
                "titulo": payload["titulo"],
                "origen_id": payload["id"],
                "fuente": payload["fuente_texto"],
                # Con subtitulos automaticos, la descripcion que escribio el autor es la
                # referencia fiable para los nombres propios que la voz reconoce mal.
                "descripcion": (descripcion or "")[:2000] if automaticos else None,
                # Al reprocesar, la nota que ya existe: se actualiza en vez de duplicarla.
                "nota": nota,
            },
            timeout=CFG["escritor"]["timeout_segundos"],
        )
        if dudoso and respuesta.status_code == 422:
            raise _error_tema()
        respuesta.raise_for_status()
        return respuesta.json()
    except (httpx.HTTPError, ValueError):
        # El texto ya existe y esta guardado en disco: que el Escritor este caido o
        # rechace el material no invalida el trabajo de extraccion.
        return None


# ------------------------------------------------------------------ orquestacion


def _extraer_texto(url: str, info: dict, trabajo: Path) -> tuple[str, str]:
    """Devuelve (texto, fuente). Los subtitulos oficiales ganan: los revisa una persona."""
    pista = _url_subtitulos(info)
    if pista:
        texto = _descargar_subtitulos(pista)
        if texto and _visibles(texto) >= LIMITES["caracteres_minimos"]:
            return texto, "subtitulos"

    # Sin oficiales, los automaticos de YouTube: gratis y suficientes para resumir en la
    # prueba del 2026-10-31. Van antes que la transcripcion de pago. Su punto debil son
    # los nombres propios raros; el Escritor recibe aviso de la fuente (ver
    # _enviar_a_escritor).
    if SUBTITULOS.get("automaticos_como_respaldo"):
        pista = _url_subtitulos(info, automaticos=True)
        if pista:
            texto = _descargar_subtitulos(pista)
            if texto and _visibles(texto) >= LIMITES["caracteres_minimos"]:
                return texto, "subtitulos_automaticos"

    # Sin subtitulos oficiales usables: la unica via es transcribir el audio con
    # Whisper (OpenAI). Si no hay key, cortamos aqui con un mensaje claro en vez de
    # descargar el audio y el ffmpeg en balde para acabar fallando igual.
    if not os.getenv("OPENAI_API_KEY"):
        raise _error_sin_subtitulos()

    audio = _descargar_audio(url, trabajo)
    return _transcribir(_preparar_audio(audio)), "transcripcion"


try:
    import progreso  # progreso en vivo del pipeline (opcional: solo dentro de la app)
except Exception:
    progreso = None


def _procesar(url: str, titulo: str | None, reprocesar: bool = False) -> dict:
    """Red de seguridad: lo que falle de forma imprevista sale como error del
    agente, no como excepcion sin tratar. El Escritor y el Agrupador envuelven
    igual su proceso; sin esto, un JSON del modelo al que le falte una clave
    llega a la app como error interno en vez de como el mensaje de siempre.
    """
    try:
        return _ejecutar(url, titulo, reprocesar)
    except HTTPException:
        raise
    except Exception as e:
        # Saldo o presupuesto agotados: el usuario ve el motivo, no el error generico.
        if corte := presupuesto.error_de_cuenta(e):
            raise HTTPException(429, str(corte))
        raise _error_generico()


def _ejecutar(url: str, titulo: str | None, reprocesar: bool = False) -> dict:
    if progreso:
        progreso.set_paso("cinefilo")
    _validar_url(url)
    info = _inspeccionar(url)
    # Antes de cualquier llamada a un modelo: un video que ya esta en la BBDD no se
    # vuelve a pagar (procesados.py). El Escritor guarda la nota con el titulo del
    # video como origen, que es lo que se busca aqui.
    existente = procesados.nota_de_video(titulo or info.get("title") or url)
    if existente and not reprocesar:
        return {"ya_procesado": existente, "escritor_entregado": False,
                "titulo": titulo or info.get("title") or url}
    _descarte_por_metadatos(info)

    trabajo = Path(tempfile.mkdtemp(prefix="cinefilo_"))
    try:
        texto, fuente = _extraer_texto(url, info, trabajo)
    finally:
        rmtree(trabajo, ignore_errors=True)
    if progreso:
        progreso.comprobar()  # cancelado durante la descarga o la transcripción

    # Sin espacios: un video mudo puede dejar una transcripcion de puros blancos.
    if _visibles(texto) < LIMITES["caracteres_minimos"]:
        raise _error_tema()

    # Texto entero hasta un tope alto: con la muestra de 12.000 caracteres se leia ~20 %
    # de un video de una hora, y uno mixto con la seguridad en medio se descartaba sin
    # leerla. Con Haiku 5.5, 200.000 caracteres cuestan ~$0,005 (revision 2026-10-31).
    contenido = _muestra(texto, LIMITES["caracteres_clasificacion"])
    if fuente == "subtitulos_automaticos":
        # Sin puntuacion parecen una "transcripcion rota", y el prompt pide certeza
        # baja ante eso: el clasificador tiene que saber de donde viene el texto.
        contenido = "FUENTE: subtítulos automáticos de YouTube\n\n" + contenido
    veredicto = _clasificar(contenido, "texto")
    if progreso:
        progreso.comprobar()  # cancelado mientras clasificaba: se descarta el veredicto
    dudoso = False
    if not veredicto["es_ciberseguridad"]:
        # Igual que con los metadatos, solo un "no" rotundo descarta. Ante la duda
        # decide el Escritor, que vuelve a juzgar si el texto es de ciberseguridad.
        if veredicto["certeza"] >= CLASIFICADOR["certeza_minima_para_descartar"]:
            raise _error_tema()
        dudoso = True

    video_id = uuid.uuid4().hex
    payload = {
        "id": video_id,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "cinefilo",
        "video_url": url,
        "titulo": titulo or info.get("title") or url,
        "texto": texto,
        "fuente_texto": fuente,
        "duracion_segundos": info.get("duration"),
        "idioma_detectado": info.get("language"),
        "caracteres": len(texto),
        "temas": veredicto["temas"],
        "certeza_clasificacion": veredicto["certeza"],
        "motivo_clasificacion": veredicto["motivo"],
    }

    try:
        (SALIDA_DIR / f"{video_id}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        raise _error_generico()
    if progreso:
        progreso.registrar_fichero(SALIDA_DIR / f"{video_id}.json")  # se borra si se cancela

    escritor = _enviar_a_escritor(payload, info.get("description"), dudoso, existente)
    resultado = {
        **payload,
        "escritor_entregado": escritor is not None,
        "pdf_url": (escritor or {}).get("pdf_url"),
    }
    if escritor is not None:
        # Propagado por la cadena Escritor -> Agrupador -> Agente-BBDD: si Obsi (el
        # ultimo eslabon) no sincronizo, el frontend muestra "aviso" en vez de "hecho".
        resultado["obsi_entregado"] = escritor.get("obsi_entregado", False)
        resultado["obsi_ids"] = escritor.get("obsi_ids")
        # Si el Agrupador no guardo (p. ej. el modelo rechazo el contenido), el
        # frontend lo muestra como fallo de ese paso y no como aviso de Obsidian.
        resultado["agrupador_entregado"] = escritor.get("agrupador_entregado", False)
        if escritor.get("agrupador_rechazo"):
            resultado["agrupador_rechazo"] = escritor["agrupador_rechazo"]
    return resultado


@router.post("/transcribir")
def transcribir(peticion: PeticionVideo):
    """Entrada de la app: el usuario pega la URL de un video.

    Sincrono a proposito: el cuerpo hace trabajo bloqueante (yt-dlp, ffmpeg,
    llamadas de red sincronas) e incluye una llamada HTTP de vuelta a este
    mismo servidor (Escritor). Como `def` normal, Starlette lo ejecuta en un
    threadpool y libera el event loop para atender esa llamada; declarado
    `async def` sin awaits, bloquea el loop entero y esa llamada nunca se
    atiende hasta agotar el timeout (verificado con un video real, 2026-09-28).
    """
    if not progreso:
        return _procesar(peticion.url, peticion.titulo, peticion.reprocesar)
    try:
        progreso.iniciar()
    except progreso.Ocupado:
        raise HTTPException(409, progreso.MSG_OCUPADO)
    cancelado = False
    try:
        resultado = _procesar(peticion.url, peticion.titulo, peticion.reprocesar)
    except Exception:
        # Al cancelar, el agente corta con un error: no es un fallo, es lo pedido.
        if not progreso.cancelado():
            raise
    finally:
        cancelado = progreso.terminar()  # si se canceló, deshace todo lo hecho
    if cancelado:
        # 409 con `cancelado: true`, igual que /api/upload y /api/analyze.
        return JSONResponse(status_code=409,
                            content={"detail": progreso.MSG_CANCELADO, "cancelado": True})
    return resultado
