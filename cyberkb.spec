# -*- mode: python ; coding: utf-8 -*-
import glob
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Agentes del Editor: van como ficheros fuente, cada uno en su carpeta, porque
# main.py los importa añadiendo esas carpetas a sys.path y cada agente lee su
# config.json/prompt.md junto a su .py. Si se congelaran como módulos sueltos
# acabarían todos en la misma carpeta y sus config.json chocarían.
_AGENTES = []
for _agente in ('Cinefilo', 'Escritor', 'Agrupador', 'Agente-BBDD', 'Obsi'):
    _dir = os.path.join('Agentes-CyberKB', 'Editor', _agente)
    for _f in glob.glob(os.path.join(_dir, '*.py')) + glob.glob(os.path.join(_dir, '*.json')) + glob.glob(os.path.join(_dir, 'prompt.md')):
        _AGENTES.append((_f, _dir))
# presupuesto.py/.json y procesados.py: comunes a los agentes (lo importan desde la
# carpeta Editor, la de arriba de cada agente).
for _f in ('presupuesto.py', 'presupuesto.json', 'procesados.py'):
    _AGENTES.append((os.path.join('Agentes-CyberKB', 'Editor', _f), os.path.join('Agentes-CyberKB', 'Editor')))

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('index.html', '.'),
        ('.env.example', '.'),
        ('mitre_reference.json', '.'),
    ] + _AGENTES + collect_data_files('reportlab'),
    hiddenimports=[
        # FastAPI / Starlette
        'fastapi',
        'starlette',
        'starlette.middleware',
        'starlette.middleware.cors',
        'starlette.responses',
        'starlette.routing',
        'starlette.staticfiles',
        # Uvicorn
        'uvicorn',
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
        # SQLAlchemy
        'sqlalchemy',
        'sqlalchemy.dialects.sqlite',
        'sqlalchemy.ext.declarative',
        'sqlalchemy.orm',
        # Pydantic
        'pydantic',
        'pydantic_core',
        # Anthropic
        'anthropic',
        # PDF / ODT
        'pdfplumber',
        'pdfminer',
        'pdfminer.six',
        'odf',
        'odf.opendocument',
        'odf.text',
        'odf.teletype',
        # OSINT
        'whois',
        'dns',
        'dns.resolver',
        # HTTP
        'httpx',
        'httpcore',
        # Other
        'aiofiles',
        'multipart',
        'python_multipart',
        'dotenv',
        # Dependencias que solo usan los agentes (PyInstaller no analiza sus .py)
        'openai',
        'xml.sax.saxutils',
        'ipaddress',
        'unicodedata',
        'subprocess',
        'progreso',
        'document_parser',
        'claude_service',
    ] + collect_submodules('yt_dlp') + collect_submodules('reportlab'),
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
    console=True,          # keep True so errors are visible
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
