# -*- mode: python ; coding: utf-8 -*-
# Spec actualizado para la arquitectura por capas + cadena de agentes.
# Estrategia: el código del proyecto (helpers de raíz, layers/, agentes) se
# empaqueta como DATOS en disco y se importa desde sys._MEIPASS igual que en
# desarrollo. Así no se rompe la resolución de rutas por __file__ que usan los
# agentes para cargar su config.json / prompt.md. Solo se congelan las librerías
# de terceros (vía hiddenimports + hooks contrib).
import os

block_cipher = None

# ── Ficheros de datos a nivel raíz del bundle ──────────────────────────────────
datas = [
    ('index.html', '.'),
    ('.env.example', '.'),
    ('mitre_reference.json', '.'),
    # Módulos helper de la raíz (importados desde layers/ y agentes en runtime)
    ('claude_service.py', '.'),
    ('osint_tools.py', '.'),
    ('document_parser.py', '.'),
    ('progreso.py', '.'),
    ('models.py', '.'),
    ('database.py', '.'),
]

# ── Árbol de routers por capas (layers/, namespace package sin __init__) ───────
for _root, _dirs, _files in os.walk('layers'):
    if '__pycache__' in _root:
        continue
    for _f in _files:
        if _f.endswith('.py'):
            datas.append((os.path.join(_root, _f), _root))

# ── Cadena de agentes (código + config.json + prompt.md) ───────────────────────
# evals/: pruebas de los agentes (Escritor, Agrupador), no se usan en la app.
# Esto ya recoge presupuesto.py/.json, procesados.py y lotes.py, que viven en
# Editor/ y los agentes importan desde ahí.
_SKIP_DIRS = {'__pycache__', 'videos', 'resumenes', 'agrupaciones', 'evals'}
for _root, _dirs, _files in os.walk(os.path.join('Agentes-CyberKB', 'Editor')):
    _dirs[:] = [d for d in _dirs if d not in _SKIP_DIRS]
    for _f in _files:
        if _f.endswith(('.py', '.json', '.md')):
            datas.append((os.path.join(_root, _f), _root))

# ── Datos de paquetes de terceros que los necesitan en runtime ─────────────────
try:
    from PyInstaller.utils.hooks import collect_data_files
    datas += collect_data_files('reportlab')   # fuentes/recursos de reportlab
    datas += collect_data_files('certifi')      # bundle de CA para TLS (httpx/openai)
except Exception:
    pass

hiddenimports = [
    # FastAPI / Starlette
    'fastapi', 'starlette', 'starlette.middleware', 'starlette.middleware.cors',
    'starlette.responses', 'starlette.routing', 'starlette.staticfiles',
    # Uvicorn
    'uvicorn', 'uvicorn.logging', 'uvicorn.loops', 'uvicorn.loops.auto',
    'uvicorn.protocols', 'uvicorn.protocols.http', 'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets', 'uvicorn.protocols.websockets.auto',
    'uvicorn.lifespan', 'uvicorn.lifespan.on',
    # SQLAlchemy
    'sqlalchemy', 'sqlalchemy.dialects.sqlite', 'sqlalchemy.ext.declarative',
    'sqlalchemy.orm',
    # Pydantic
    'pydantic', 'pydantic_core',
    # IA
    'anthropic', 'openai',
    # Vídeo (agente Cinéfilo) — el hook contrib de yt_dlp recoge sus extractores
    'yt_dlp',
    # PDF / informes
    'reportlab', 'reportlab.pdfbase', 'reportlab.pdfbase._fontdata',
    'reportlab.lib.pagesizes', 'reportlab.lib.styles', 'reportlab.lib.units',
    'reportlab.platypus',
    # PDF / ODT (parser de documentos)
    'pdfplumber', 'pdfminer', 'pdfminer.six',
    'odf', 'odf.opendocument', 'odf.text', 'odf.teletype',
    # OSINT
    'whois', 'dns', 'dns.resolver',
    # HTTP / util
    'httpx', 'httpcore', 'certifi', 'aiofiles',
    'multipart', 'python_multipart', 'dotenv',
    # Stdlib que solo usan los agentes (PyInstaller no analiza sus .py)
    'xml.sax.saxutils', 'ipaddress', 'unicodedata', 'subprocess',
]
# yt_dlp y reportlab cargan submódulos de forma dinámica.
try:
    from PyInstaller.utils.hooks import collect_submodules
    hiddenimports += collect_submodules('yt_dlp') + collect_submodules('reportlab')
except Exception:
    pass

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'numpy', 'pandas', 'scipy'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='CyberKB',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,          # mantener True para ver errores
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
