import os
import json
import re
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv(encoding="utf-8", override=True)

client = None  # lazy-init so key changes at runtime take effect

def _get_client():
    global client
    if client is None:
        client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))
    return client

CATEGORIES = [
    "reconocimiento",   # OSINT, footprinting, scanning
    "enumeracion",      # port/service/user enumeration
    "explotacion",      # exploits, RCE, shellcode
    "post-explotacion", # privesc, persistence, lateral movement
    "web-hacking",      # XSS, SQLi, CSRF, LFI/RFI, SSRF
    "redes",            # protocols, traffic analysis, routing
    "criptografia",     # encryption, hashing, crypto attacks
    "forense",          # digital forensics, incident response
    "malware",          # malware analysis, RE, sandbox
    "osint",            # OSINT techniques and tools
    "ingenieria-social",# phishing, pretexting, vishing
    "herramienta",      # tool documentation/setup
    "comandos",         # commands, scripts, cheatsheets
    "vulnerabilidad",   # CVEs, advisories
    "metodologia",      # frameworks, pentest methodology
    "teoria",           # concepts, definitions, fundamentals
]

# Tools that are websites/platforms, not installable software
WEB_RESOURCES: set[str] = {
    "shodan", "censys", "fofa", "zoomeye", "binaryedge", "dehashed",
    "haveibeenpwned", "hibp", "hunter.io", "phonebook.cz", "intelx",
    "virustotal", "urlscan", "anyrun", "hybrid analysis", "joe sandbox",
    "crt.sh", "dnsdumpster", "exploitdb", "exploit-db", "nvd",
    "hackthebox", "tryhackme", "vulnhub", "picoctf", "ctftime",
    "crackstation", "hashkiller", "osint framework", "grep.app",
    "publicwww", "builtwith", "wappalyzer", "pentest-tools",
    "opensense", "dehashed.com", "shodan.io", "censys.io",
    "maltego", "spiderfoot",
}

# Heuristic OS detection for commands
_WIN_HINTS = {"ipconfig", "netstat /", "net use", "net user", "reg add", "reg query",
              "icacls", "wmic", "schtasks", "mshta", "certutil", "bitsadmin",
              "rundll32", "regsvr32", "cmd /c", "whoami /", "systeminfo",
              "tasklist", "taskkill", "sc query", "sc config", "type c:\\", "dir c:\\"}
_LIN_HINTS  = {"sudo ", "chmod ", "chown ", "grep ", "/bin/", "/etc/", "/usr/",
               "apt ", "yum ", "dnf ", "systemctl ", "service ", "bash ", "sh -",
               "python3 ", "perl ", "ruby ", "awk ", "sed '", "cat /", "ls -",
               "id && ", "uname ", "ps aux", "netstat -", "ss -", "curl -", "wget "}
_GOOGLE_HINTS = {
    "site:", "inurl:", "intitle:", "intext:", "filetype:", "ext:",
    "allinurl:", "allintitle:", "allintext:", "cache:", "related:",
    "-inurl:", "-site:", "inurl:?id=", "inurl:?page=", "inurl:?file=",
    "filetype:sql", "filetype:env", "filetype:log", "filetype:xls",
}
_PS_HINTS   = {"get-childitem", "get-item", "get-process", "get-service", "get-content",
               "set-content", "write-host", "write-output", "$env:", "foreach-object",
               "where-object", "select-object", ".ps1", "param(", "invoke-expression",
               " iex ", "add-type", "import-module", "new-object ", "convertto-",
               "convertfrom-", "out-file", "export-csv", "import-csv",
               "get-wmiobject", "get-ciminstance", "start-process", "stop-process",
               "[system.net", "[convert]", "powershell -e", "powershell.exe",
               "get-acl", "set-acl", "get-localuser", "get-localgroupmember",
               "invoke-webrequest", "invoke-restmethod", "get-netadapter",
               "get-aduser", "get-adgroup", "get-adcomputer", "get-domainuser"}


def detect_command_os(cmd: str) -> str:
    c = cmd.lower()
    goo = sum(1 for h in _GOOGLE_HINTS if h in c)
    ps  = sum(1 for h in _PS_HINTS if h in c)
    win = sum(1 for h in _WIN_HINTS if h in c)
    lin = sum(1 for h in _LIN_HINTS if h in c)
    if goo >= 2:  # at least 2 Google operators = definitely a dork
        return "google"
    if ps > 0 and ps >= win:
        return "powershell"
    if win > lin:
        return "windows"
    if lin > win:
        return "linux"
    return "both"


# Herramientas con interfaz gráfica propia: no se usan desde la terminal
GUI_APPS: set[str] = {
    "burp suite", "burp", "burpsuite", "wireshark", "bloodhound", "owasp zap", "zap",
    "zaproxy", "ghidra", "maltego", "autopsy", "ida", "ida pro", "x64dbg", "ollydbg",
    "postman", "nessus", "openvas", "cobalt strike", "armitage", "beef", "dnspy",
    "process hacker", "process monitor", "procmon", "regshot", "putty", "winscp",
}

TOOL_TYPES = ("terminal", "aplicacion", "web")


def normalize_tool_type(name: str, proposed: str | None = None) -> str:
    """terminal | aplicacion | web. Acepta el antiguo 'software' y lo reparte."""
    clave = (name or "").strip().lower()
    if clave in WEB_RESOURCES:
        return "web"
    p = (proposed or "").strip().lower()
    if p in ("app", "aplicación"):
        p = "aplicacion"
    if p in TOOL_TYPES:
        return p
    return "aplicacion" if clave in GUI_APPS else "terminal"


def detect_tool_type(name: str) -> str:
    return normalize_tool_type(name)


KNOWN_TOOLS: dict[str, str | None] = {
    "nmap": "https://nmap.org",
    "metasploit": "https://www.metasploit.com",
    "msfconsole": "https://www.metasploit.com",
    "msfvenom": "https://www.metasploit.com",
    "burp suite": "https://portswigger.net/burp",
    "burpsuite": "https://portswigger.net/burp",
    "burp": "https://portswigger.net/burp",
    "wireshark": "https://www.wireshark.org",
    "tshark": "https://www.wireshark.org",
    "sqlmap": "https://sqlmap.org",
    "hydra": "https://github.com/vanhauser-thc/thc-hydra",
    "john": "https://www.openwall.com/john/",
    "john the ripper": "https://www.openwall.com/john/",
    "hashcat": "https://hashcat.net",
    "aircrack-ng": "https://www.aircrack-ng.org",
    "aircrack": "https://www.aircrack-ng.org",
    "nikto": "https://cirt.net/Nikto2",
    "gobuster": "https://github.com/OJ/gobuster",
    "dirb": "https://github.com/v0re/dirb",
    "ffuf": "https://github.com/ffuf/ffuf",
    "feroxbuster": "https://github.com/epi052/feroxbuster",
    "masscan": "https://github.com/robertdavidgraham/masscan",
    "rustscan": "https://github.com/RustScan/RustScan",
    "shodan": "https://www.shodan.io",
    "censys": "https://censys.io",
    "fofa": "https://fofa.info",
    "zoomeye": "https://www.zoomeye.org",
    "binaryedge": "https://www.binaryedge.io",
    "dehashed": "https://dehashed.com",
    "haveibeenpwned": "https://haveibeenpwned.com",
    "hibp": "https://haveibeenpwned.com",
    "maltego": "https://www.maltego.com",
    "recon-ng": "https://github.com/lanmaster53/recon-ng",
    "theharvester": "https://github.com/laramies/theHarvester",
    "spiderfoot": "https://www.spiderfoot.net",
    "bloodhound": "https://github.com/BloodHoundAD/BloodHound",
    "sharphound": "https://github.com/BloodHoundAD/SharpHound",
    "mimikatz": "https://github.com/gentilkiwi/mimikatz",
    "impacket": "https://github.com/fortra/impacket",
    "crackmapexec": "https://github.com/Porchetta-Industries/CrackMapExec",
    "cme": "https://github.com/Porchetta-Industries/CrackMapExec",
    "evil-winrm": "https://github.com/Hackplayers/evil-winrm",
    "netcat": "https://github.com/diegocr/netcat",
    "socat": "https://github.com/3ndG4me/socat",
    "tcpdump": "https://www.tcpdump.org",
    "beef": "https://beefproject.com",
    "owasp zap": "https://www.zaproxy.org",
    "zaproxy": "https://www.zaproxy.org",
    "volatility": "https://www.volatilityfoundation.org",
    "ghidra": "https://ghidra-sre.org",
    "ida pro": "https://hex-rays.com/ida-pro/",
    "radare2": "https://rada.re",
    "x64dbg": "https://x64dbg.com",
    "gdb": "https://www.gnu.org/software/gdb/",
    "pwntools": "https://github.com/Gallopsled/pwntools",
    "nuclei": "https://github.com/projectdiscovery/nuclei",
    "subfinder": "https://github.com/projectdiscovery/subfinder",
    "amass": "https://github.com/owasp-amass/amass",
    "linpeas": "https://github.com/carlospolop/PEASS-ng",
    "winpeas": "https://github.com/carlospolop/PEASS-ng",
    "peass": "https://github.com/carlospolop/PEASS-ng",
    "cyberchef": "https://gchq.github.io/CyberChef/",
    "virustotal": "https://www.virustotal.com",
    "urlscan": "https://urlscan.io",
    "anyrun": "https://any.run",
    "hybrid analysis": "https://www.hybrid-analysis.com",
    "yara": "https://virustotal.github.io/yara/",
    "crt.sh": "https://crt.sh",
    "dnsdumpster": "https://dnsdumpster.com",
    "exploitdb": "https://www.exploit-db.com",
    "exploit-db": "https://www.exploit-db.com",
    "searchsploit": "https://www.exploit-db.com/searchsploit",
    "nvd": "https://nvd.nist.gov",
    "mitre att&ck": "https://attack.mitre.org",
    "mitre attack": "https://attack.mitre.org",
    "hackthebox": "https://www.hackthebox.com",
    "tryhackme": "https://tryhackme.com",
    "vulnhub": "https://www.vulnhub.com",
    "wfuzz": "https://github.com/xmendez/wfuzz",
    "opensense": "https://opensense.com",
    "snort": "https://www.snort.org",
    "suricata": "https://suricata.io",
    "zeek": "https://zeek.org",
    "wazuh": "https://wazuh.com",
    "splunk": "https://www.splunk.com",
    "hunter.io": "https://hunter.io",
    "intelx": "https://intelx.io",
    "phonebook.cz": "https://phonebook.cz",
    "osint framework": "https://osintframework.com",
    "dnstwist": "https://github.com/elceef/dnstwist",
    "wappalyzer": "https://www.wappalyzer.com",
    "crackstation": "https://crackstation.net",
    "hashkiller": "https://hashkiller.io",
    "powerview": "https://github.com/PowerShellMafia/PowerSploit",
    "responder": "https://github.com/lgandx/Responder",
    "enum4linux": "https://github.com/CiscoCXSecurity/enum4linux",
    "smbclient": None,
    "rpcclient": None,
    "ldapsearch": None,
    "netstat": None,
    "curl": None,
    "wget": None,
}


def _call_claude(prompt: str, max_tokens: int = 2048) -> str:
    msg = _get_client().messages.create(
        model="claude-sonnet-4-6",
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text.strip()


def analyze_content(text: str) -> dict:
    """Full analysis: category, summary, commands, tools, CVEs, tags, gaps."""
    prompt = f"""Eres un experto en ciberseguridad analizando apuntes de clase/documentos de seguridad.
Analiza el siguiente contenido y responde EXCLUSIVAMENTE con JSON válido (sin markdown, sin explicaciones).

CONTENIDO:
---
{text[:6000]}
---

Responde con este JSON exacto:
{{
  "category": "<una de: reconocimiento|enumeracion|explotacion|post-explotacion|web-hacking|redes|criptografia|forense|malware|osint|ingenieria-social|herramienta|comandos|vulnerabilidad|metodologia|teoria>",
  "subcategory": "<tema específico, ej: 'SQL Injection', 'Privilege Escalation Linux', 'Nmap scanning'>",
  "summary": "<resumen técnico de 2-4 frases>",
  "tags": ["tag1", "tag2", "tag3"],
  "commands": [
    {{
      "command": "<comando exacto>",
      "description": "<qué hace>",
      "tool": "<herramienta>",
      "os": "<linux|windows|powershell|google|both>",
      "flags": ["<flag1>", "<flag2>"]
    }}
  ],
  "tools": [
    {{
      "name": "<nombre exacto de la herramienta>",
      "description": "<para qué sirve en contexto del documento>"
    }}
  ],
  "cves": [
    {{
      "id": "CVE-XXXX-XXXXX",
      "description": "<descripción breve>"
    }}
  ],
  "mitre_techniques": [
    {{
      "id": "<T1055 o T1555.003 — ID exacto de ATT&CK>",
      "name": "<nombre de la técnica>",
      "tactic": "<táctica: Initial Access|Execution|Persistence|Privilege Escalation|Defense Evasion|Credential Access|Discovery|Lateral Movement|Collection|Command and Control|Exfiltration|Impact|Reconnaissance|Resource Development>",
      "snippet": "<frase o fragmento del documento donde se menciona>"
    }}
  ],
  "knowledge_gaps": ["<concepto mencionado que podría necesitar más estudio>"]
}}

REGLAS ESTRICTAS:
- category: NO usar "teoria" si el contenido es claramente sobre una técnica específica
- commands: solo si hay comandos reales (con binario ejecutable), máximo 15
- tools: herramientas de seguridad con nombre propio, no comandos genéricos
- cves: solo CVEs con formato CVE-XXXX-XXXXX explícitos en el texto
- mitre_techniques: solo si se menciona explícitamente una técnica ATT&CK (por ID T#### o por nombre reconocible como "Process Injection", "Pass the Hash", "Spearphishing"…). Si no hay ninguna, devuelve array vacío.
- JSON puro, sin comentarios, sin markdown"""

    raw = _call_claude(prompt, max_tokens=3500)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
    try:
        data = json.loads(raw)
    except Exception:
        data = {
            "category": "teoria",
            "subcategory": None,
            "summary": "Análisis no disponible.",
            "tags": [],
            "commands": [],
            "tools": [],
            "cves": [],
            "mitre_techniques": [],
            "knowledge_gaps": [],
        }
    # Validate category
    if data.get("category") not in CATEGORIES:
        data["category"] = "teoria"
    # Enrich tools with known URLs and type
    for tool in data.get("tools", []):
        name_lower = tool["name"].lower()
        if name_lower in KNOWN_TOOLS and KNOWN_TOOLS[name_lower]:
            tool["url"] = KNOWN_TOOLS[name_lower]
        else:
            tool["url"] = None
        tool["tool_type"] = detect_tool_type(tool["name"])
    # Enrich commands with OS detection fallback
    for cmd in data.get("commands", []):
        if not cmd.get("os") or cmd["os"] not in ("linux", "windows", "both"):
            cmd["os"] = detect_command_os(cmd.get("command", ""))
    return data


VALID_ENTITY_TYPES = {"attack", "defense", "tool", "protocol", "vuln", "methodology", "concept", "mitre"}


def extract_entities(text: str) -> dict:
    """Extract named cybersecurity entities and their relations from text."""
    prompt = f"""Eres un experto en ciberseguridad analizando apuntes técnicos.
Extrae ENTIDADES REALES de ciberseguridad del texto. Responde SOLO con JSON válido.

TEXTO:
---
{text[:5000]}
---

JSON exacto (sin markdown):
{{
  "entities": [
    {{
      "name": "<nombre canónico, máx 35 chars>",
      "type": "<tipo>",
      "description": "<descripción técnica en 1-2 frases>"
    }}
  ],
  "relations": [
    ["<nombre_entidad_A>", "<nombre_entidad_B>"]
  ]
}}

TIPOS VÁLIDOS:
- attack:      técnicas ofensivas (SQL Injection, XSS, Buffer Overflow, Pass-the-Hash, Kerberoasting, SSRF, RCE, LFI...)
- defense:     técnicas/controles defensivos (WAF, IDS/IPS, MFA, Zero Trust, Patch Management, SIEM, EDR...)
- tool:        herramientas con nombre propio (nmap, Burp Suite, Metasploit, sqlmap, Wireshark, BloodHound...)
- protocol:    protocolos y estándares (TCP/IP, HTTP/S, SMB, DNS, LDAP, Kerberos, TLS, SSH, SNMP...)
- vuln:        CVEs y vulns específicas (CVE-2021-44228, Log4Shell, EternalBlue, BlueKeep, PrintNightmare...)
- methodology: frameworks y metodologías (OWASP Top 10, MITRE ATT&CK, Kill Chain, PTES, NIST, ISO 27001...)
- concept:     conceptos fundamentales (CIA Triad, Zero Trust Architecture, Defense in Depth, AAA, Least Privilege...)
- mitre:       técnicas MITRE ATT&CK con ID explícito (T1055 Process Injection, T1059 Command Scripting, T1003 OS Credential Dumping...)

REGLAS ESTRICTAS:
- Máximo 30 entidades por texto
- Solo entidades con NOMBRE PROPIO reconocible en ciberseguridad
- Relaciones solo entre entidades presentes en la lista anterior
- Normaliza nombres: "SQL Injection" no "SQLi", "Cross-Site Scripting" o "XSS" (el más común)
- CVEs en formato CVE-XXXX-XXXXX
- NO incluir: "sistema", "red", "usuario", "servidor", "datos", "ataque genérico"
- Las relaciones indican que las entidades aparecen juntas en contexto técnico"""

    raw = _call_claude(prompt, max_tokens=2000)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
    try:
        data = json.loads(raw)
        # Validate entity types
        for e in data.get("entities", []):
            if e.get("type") not in VALID_ENTITY_TYPES:
                e["type"] = "concept"
        return data
    except Exception:
        return {"entities": [], "relations": []}


def chat_with_context(question: str, context_notes: list[dict]) -> str:
    """Answer a question using stored notes as context."""
    ctx = "\n\n".join(
        f"[{n.get('category','')}] {n.get('title','')}: {n.get('summary') or n.get('content','')[:400]}"
        for n in context_notes[:10]
    )
    prompt = f"""Eres un asistente de ciberseguridad. Responde en español de forma técnica y precisa.

CONTEXTO DE LA BASE DE CONOCIMIENTO DEL ESTUDIANTE:
{ctx}

PREGUNTA: {question}

Responde de forma concisa y técnica. Si el contexto no cubre la pregunta, responde con tu conocimiento general de ciberseguridad."""
    return _call_claude(prompt, max_tokens=1500)


def generate_cheatsheet(tool_name: str, commands: list[dict]) -> str:
    """Generate a formatted cheatsheet for a tool."""
    cmds_text = "\n".join(f"- {c.get('command','')} # {c.get('description','')}" for c in commands[:20])
    prompt = f"""Genera un cheatsheet completo de {tool_name} en formato Markdown.
Incluye los siguientes comandos ya documentados y añade los más importantes que falten:

{cmds_text}

Formato: secciones por caso de uso, comandos con explicación breve, flags importantes.
Responde solo con el Markdown del cheatsheet."""
    return _call_claude(prompt, max_tokens=2000)


FICHA_INTERFACES = ("terminal", "aplicacion", "web")


def generate_tool_ficha(name: str, description: str | None, category: str | None,
                        url: str | None, existing_commands: list[str],
                        existing_use_cases: list[str] | None = None) -> dict:
    """Genera la ficha ampliada de una herramienta.

    Las de terminal llevan comandos (que luego se guardan en el módulo Comandos);
    las aplicaciones con interfaz y las webs llevan unos pocos pasos de uso cortos.
    Lanza ValueError si la respuesta no es un JSON válido.
    """
    ya = "\n".join(f"- {c}" for c in existing_commands[:30]) or "(ninguno)"
    usos = "\n".join(f"- {u}" for u in (existing_use_cases or [])[:15]) or "(ninguno)"
    prompt = f"""Eres un pentester experto. Escribe la ficha de la herramienta de ciberseguridad «{name}».
Datos que ya tenemos (pueden estar incompletos): descripción: {description or "-"}; categoría: {category or "-"}; URL: {url or "-"}.
Comandos que el usuario ya tiene guardados de esta herramienta (no los repitas):
{ya}
Casos de uso que ya tiene apuntados (no los repitas ni los reformules):
{usos}

Responde SOLO con un JSON válido, sin texto alrededor, con esta forma:
{{
  "interfaz": "terminal" | "aplicacion" | "web",
  "que_es": "<qué es y para qué sirve, máximo 2 frases>",
  "casos_uso": ["<situación concreta en la que se usa, máximo 10 palabras>"],
  "requiere_api": true | false,
  "fases": ["<fases del pentest donde se usa, de: reconocimiento, enumeracion, explotacion, post-explotacion, web-hacking, osint, forense, malware>"],
  "instalacion": "<una línea: comando de instalación en Kali/Linux, o dónde descargarla o acceder>",
  "comandos": [{{"command": "<comando exacto>", "description": "<qué hace, una frase>", "os": "linux" | "windows" | "powershell" | "both"}}],
  "uso": ["<paso corto>"],
  "ruido": "bajo" | "medio" | "alto",
  "ruido_nota": "<por qué, una frase corta>",
  "alternativas": ["<nombre>"]
}}

Reglas:
- "interfaz": "terminal" si se usa principalmente desde línea de comandos; "aplicacion" si tiene interfaz gráfica (p. ej. Burp Suite, Wireshark); "web" si es un servicio en el navegador (p. ej. VirusTotal).
- Si es "terminal": entre 4 y 6 comandos reales y útiles, de lo básico a lo avanzado, con marcadores como TARGET, IP, PUERTO, URL o WORDLIST. "uso" vacío.
- Si es "aplicacion" o "web": "comandos" vacío y "uso" con 3 a 5 pasos de máximo 12 palabras cada uno.
- No inventes opciones ni flags: si dudas de uno, no lo pongas.
- "casos_uso": entre 0 y 4, solo los que aporten algo nuevo respecto a los ya apuntados; son PARA QUÉ sirve, no pasos de uso.
- "requiere_api": true solo si necesita una API key para su función principal.
- Máximo 3 alternativas. Todo en español."""
    raw = _call_claude(prompt, max_tokens=1500).strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
    try:
        data = json.loads(raw)
    except Exception as e:
        raise ValueError("La IA no devolvió una ficha válida") from e

    interfaz = data.get("interfaz") if data.get("interfaz") in FICHA_INTERFACES else "terminal"
    comandos = []
    if interfaz == "terminal":
        for c in data.get("comandos") or []:
            cmd = (c.get("command") or "").strip() if isinstance(c, dict) else ""
            if not cmd:
                continue
            os_ = c.get("os")
            if os_ not in ("linux", "windows", "powershell", "both"):
                os_ = detect_command_os(cmd)
            comandos.append({"command": cmd, "description": (c.get("description") or "").strip(), "os": os_})
    return {
        "interfaz": interfaz,
        "que_es": (data.get("que_es") or "").strip(),
        "casos_uso": [str(u).strip() for u in (data.get("casos_uso") or []) if str(u).strip()][:4],
        "requiere_api": data.get("requiere_api") is True,
        "fases": [f for f in (data.get("fases") or []) if f in CATEGORIES],
        "instalacion": (data.get("instalacion") or "").strip(),
        "comandos": comandos,
        "uso": [] if interfaz == "terminal" else [str(u).strip() for u in (data.get("uso") or [])][:5],
        "ruido": data.get("ruido") if data.get("ruido") in ("bajo", "medio", "alto") else None,
        "ruido_nota": (data.get("ruido_nota") or "").strip(),
        "alternativas": [str(a).strip() for a in (data.get("alternativas") or [])][:3],
        "origen": "ia",
    }


def generate_audit_report(audit_type: str, items: list[dict], progress: int) -> dict:
    """Generate technical and executive audit reports from checklist data."""
    # Build items text
    done = [i for i in items if i.get("done")]
    pending = [i for i in items if not i.get("done")]

    def fmt_items(lst):
        lines = []
        for it in lst:
            note = f" — Nota: {it['notes']}" if it.get("notes") else ""
            sev = f" [{it.get('severity','medium').upper()}]" if it.get("severity") else ""
            lines.append(f"- [{it.get('id','')}]{sev} {it.get('text','')}{note}")
        return "\n".join(lines) if lines else "Ninguno"

    items_block = f"""COMPLETADOS ({len(done)}):\n{fmt_items(done)}\n\nPENDIENTES ({len(pending)}):\n{fmt_items(pending)}"""

    prompt = f"""Eres un consultor senior de ciberseguridad. Genera un informe de auditoría en español basado en el siguiente checklist.

TIPO DE AUDITORÍA: {audit_type}
PROGRESO: {progress}% completado ({len(done)}/{len(done)+len(pending)} ítems)

CHECKLIST:
{items_block}

Responde SOLO con JSON válido (sin markdown):
{{
  "technical": "<informe técnico en Markdown — incluye: Resumen Técnico, Alcance, Hallazgos por severidad (Crítico/Alto/Medio/Bajo), Recomendaciones específicas con comandos si aplica>",
  "executive": "<informe ejecutivo en Markdown — sin tecnicismos, orientado a dirección: Resumen Ejecutivo, Nivel de Riesgo Global (Crítico/Alto/Medio/Bajo), Impacto en Negocio, Próximos Pasos priorizados (máx 5)>"
}}

REGLAS:
- Informe técnico: detallado, con secciones ##, bullets de hallazgos con severidad, comandos sugeridos en bloques de código
- Informe ejecutivo: lenguaje claro para no técnicos, sin comandos, énfasis en riesgo empresarial y ROI de las correcciones
- Ambos en español
- Basarte en los ítems completados para documentar hallazgos y en los pendientes para riesgos abiertos"""

    raw = _call_claude(prompt, max_tokens=4000)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
    try:
        data = json.loads(raw)
        return {
            "technical": data.get("technical", "Error generando informe técnico."),
            "executive": data.get("executive", "Error generando informe ejecutivo."),
        }
    except Exception:
        # fallback: return raw as technical
        return {"technical": raw, "executive": "Error al parsear la respuesta de IA."}


def generate_forensic_note(hash_str: str, vt: dict, mb: dict, anyrun: dict) -> dict:
    """Synthesize VirusTotal + MalwareBazaar + Any.run data into a structured forensic note."""
    vt_summary = json.dumps({k: v for k, v in vt.items() if k != "stats"}, ensure_ascii=False)[:3000]
    mb_summary = json.dumps(mb, ensure_ascii=False)[:1500]
    anyrun_summary = json.dumps(anyrun, ensure_ascii=False)[:1500]

    prompt = f"""Eres un analista de malware senior. Genera un informe forense completo en español para el siguiente hash SHA256.

HASH SHA256: {hash_str}

DATOS VIRUSTOTAL:
{vt_summary}

DATOS MALWAREBAZAAR:
{mb_summary}

DATOS ANY.RUN:
{anyrun_summary}

Responde SOLO con JSON válido (sin markdown):
{{
  "title": "Análisis forense — <nombre_malware_o_hash_corto> — <fecha_hoy>",
  "summary": "<resumen de 2-3 frases del malware>",
  "content": "<contenido completo en Markdown con secciones: ## Identificación, ## Detección, ## Comportamiento, ## Indicadores de Compromiso (IOCs), ## Técnicas MITRE, ## Recomendaciones>",
  "tags": ["<tag1>", "<tag2>"],
  "cves": [
    {{"id": "CVE-XXXX-XXXXX", "description": "<descripción breve>"}}
  ],
  "mitre_techniques": [
    {{"id": "T1055", "name": "<nombre>", "tactic": "<táctica>", "snippet": "<contexto>"}}
  ],
  "timeline": {{
    "created": "<fecha ISO o vacío>",
    "first_submission": "<fecha ISO o vacío>",
    "first_seen_itw": "<fecha ISO o vacío>",
    "last_analysis": "<fecha ISO o vacío>"
  }}
}}

REGLAS:
- Usar solo datos presentes en las fuentes — no inventar IOCs ni hashes
- Si no hay CVEs mencionados explícitamente, dejar lista vacía
- Tags: familia de malware, tipo (trojan/ransomware/rat/etc.), táctica principal ATT&CK
- Content en Markdown con secciones claras, listas de IOCs en bloques de código
- El campo timeline debe usar las fechas de VirusTotal si están disponibles"""

    raw = _call_claude(prompt, max_tokens=4000)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
    try:
        data = json.loads(raw)
        return {
            "title":            data.get("title", f"Análisis forense — {hash_str[:12]}"),
            "summary":          data.get("summary", ""),
            "content":          data.get("content", raw),
            "tags":             data.get("tags", []),
            "cves":             data.get("cves", []),
            "mitre_techniques": data.get("mitre_techniques", []),
            "timeline":         data.get("timeline", {}),
        }
    except Exception:
        return {
            "title":            f"Análisis forense — {hash_str[:12]}",
            "summary":          "",
            "content":          raw,
            "tags":             [],
            "cves":             [],
            "mitre_techniques": [],
            "timeline":         {},
        }
