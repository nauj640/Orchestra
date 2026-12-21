"""Global Level 0 catalogue. No network or AI calls."""
import json
import os
import re
import tempfile
import uuid
from urllib.parse import urlsplit
from mission_state import home, lock, digest

LOCAL = {"ollama", "llamacpp", "lmstudio"}
# adapter: display, model, base API, official provider, model reference, developer, key env
STOCK = {
    "ollama": ("Ollama", "qwen2.5-coder:7b", "http://127.0.0.1:11434", "https://ollama.com", "https://ollama.com/library/qwen2.5-coder", "Alibaba", ""),
    "llamacpp": ("llama.cpp", "distilador", "http://127.0.0.1:9931/v1", "https://github.com/ggml-org/llama.cpp", "", "", ""),
    "lmstudio": ("LM Studio", "", "http://127.0.0.1:1234/v1", "https://lmstudio.ai", "", "", ""),
    "groq": ("Groq", "openai/gpt-oss-20b", "https://api.groq.com/openai/v1", "https://groq.com", "https://huggingface.co/openai/gpt-oss-20b", "OpenAI", "GROQ_FREE_API_KEY"),
    "gemini": ("Gemini", "", "https://generativelanguage.googleapis.com/v1beta", "https://ai.google.dev", "", "Google", "GEMINI_FREE_API_KEY"),
    "cerebras": ("Cerebras", "gpt-oss-120b", "https://api.cerebras.ai/v1", "https://cerebras.ai", "https://huggingface.co/openai/gpt-oss-120b", "OpenAI", "CEREBRAS_FREE_API_KEY"),
    "mistral": ("Mistral", "mistral-small-latest", "https://api.mistral.ai/v1", "https://mistral.ai", "", "Mistral AI", "MISTRAL_FREE_API_KEY"),
    "openrouter": ("OpenRouter", "nvidia/nemotron-3-ultra-550b-a55b:free", "https://openrouter.ai/api/v1", "https://openrouter.ai", "https://openrouter.ai/nvidia/nemotron-3-ultra-550b-a55b:free", "NVIDIA", "OPENROUTER_FREE_API_KEY"),
    "freellmapi": ("FreeLLMAPI", "auto", "http://127.0.0.1:3001/v1", "https://github.com/tashfeenahmed/freellmapi", "", "", "FREELLMAPI_API_KEY"),
}
LEGACY = {"ollama","llamacpp","lmstudio","groq","gemini"}
MODES = {"normal", "local", "off"}
FIELDS = {"id","name","adapter","model","developer","provider_url","model_url","api_url","privacy_url","pricing_url","license_url","notes","key_env","enabled","free_confirmed"}
URLS = ("provider_url","model_url","privacy_url","pricing_url","license_url")


def path():
    p = home().absolute() / "level0-models.json"
    if p.is_symlink() or p.parent.is_symlink():
        raise ValueError("Ruta de catálogo no permitida")
    return p


def check_url(value, *, loop=False):
    if not value:
        return
    u = urlsplit(value)
    try:
        port = u.port
    except ValueError:
        raise ValueError("Puerto inválido") from None
    if (u.scheme != "https" and not (loop and u.scheme == "http" and u.hostname == "127.0.0.1")
        or not u.hostname or u.username or u.password or u.fragment or u.query
        or any(c.isspace() or ord(c)<32 for c in value) or "\\" in value):
        raise ValueError("URL inválida: HTTPS o loopback autorizado, sin credenciales ni parámetros")
    if port == 0:
        raise ValueError("Puerto inválido")


def defaults():
    models = []
    for adapter,(name,model,api,provider,source,developer,key) in STOCK.items():
        models.append(dict(id=adapter, adapter=adapter,name=name,model=model,developer=developer,
            api_url=api,provider_url=provider,model_url=source,privacy_url="",pricing_url="",license_url="",
            notes="",key_env=key,enabled=adapter in LEGACY,free_confirmed=False))
    return dict(version=1, mode="normal", managed=False, models=models)


def validate(doc):
    if not isinstance(doc,dict) or set(doc)!={"version","mode","managed","models"} or type(doc["managed"]) is not bool or type(doc["version"]) is not int or doc["version"]!=1 or doc["mode"] not in MODES:
        raise ValueError("Catálogo inválido")
    items=doc["models"]
    if not isinstance(items,list) or len(items)>50:
        raise ValueError("Máximo 50 modelos")
    ids=set()
    for x in items:
        if not isinstance(x,dict) or set(x)!=FIELDS:
            raise ValueError("Ficha inválida")
        for k in FIELDS-{"enabled","free_confirmed"}:
            if not isinstance(x[k],str) or len(x[k])>(2000 if k=="notes" else 512) or any(ord(c)<32 for c in x[k]):
                raise ValueError("Campo inválido: "+k)
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",x["id"]) or x["id"] in ids:
            raise ValueError("ID inválido o duplicado")
        ids.add(x["id"])
        a=x["adapter"]
        if a not in STOCK and a!="custom":
            raise ValueError("Adaptador no admitido")
        if not x["name"].strip() or any(type(x[k]) is not bool for k in ("enabled","free_confirmed")):
            raise ValueError("Nombre o estado inválido")
        if x["key_env"] and not re.fullmatch(r"[A-Z][A-Z0-9_]{1,110}_(?:API_KEY|TOKEN)",x["key_env"]):
            raise ValueError("Usa el nombre de una variable de entorno, no una clave")
        if len(x["model"])>160:
            raise ValueError("Identificador de modelo demasiado largo")
        for k in URLS:
            check_url(x[k])
        check_url(x["api_url"],loop=a in LOCAL or a=="freellmapi")
        if not x["api_url"]:
            raise ValueError("URL base API obligatoria")
        u=urlsplit(x["api_url"])
        if a in LOCAL or a=="freellmapi":
            expected="" if a=="ollama" else "/v1"
            if u.scheme!="http" or u.hostname!="127.0.0.1" or u.port is None or u.path.rstrip("/")!=expected:
                raise ValueError("El adaptador local requiere 127.0.0.1, puerto y ruta compatibles")
            if a in LOCAL and any(v in x["model"].casefold() for v in ("cloud","://","@")):
                raise ValueError("Modelo local no verificable")
        elif a!="custom" and x["api_url"].rstrip("/")!=STOCK[a][2]:
            raise ValueError("API oficial fija del adaptador; usa Personalizado para otro destino")
        if a=="gemini" and x["model"] and not re.fullmatch(r"[A-Za-z0-9._-]+",x["model"]):
            raise ValueError("ID Gemini inválido")
        if a=="openrouter" and x["model"] and not (x["model"].endswith(":free") or x["model"]=="openrouter/free"):
            raise ValueError("OpenRouter solo admite modelos gratuitos")
        if a=="custom" and x["free_confirmed"]:
            raise ValueError("Proveedor personalizado: coste no verificable; registro informativo")
    return doc


def read():
    p=path()
    if not p.exists():
        return None
    if not p.is_file() or p.stat().st_size>262144:
        raise ValueError("Catálogo inválido")
    return validate(json.loads(p.read_text(encoding="utf-8")))


def snapshot():
    existing=read()
    doc=existing or defaults()
    return dict(revision=digest(doc),active=doc["managed"],**doc)


def update(payload):
    if not isinstance(payload,dict) or set(payload) not in ({"revision","mode","models"},{"revision","mode"}):
        raise ValueError("Orden de configuración inválida")
    p=path()
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with lock(p):
        current=snapshot()
        if payload["revision"]!=current["revision"]:
            raise ValueError("Configuración modificada; recarga antes de guardar")
        doc=validate(dict(version=1,mode=payload["mode"],managed="models" in payload or current["managed"],models=payload.get("models",current["models"])))
        old={x["id"]:x for x in current["models"]}
        for x in doc["models"]:
            before=old.get(x["id"])
            if before and any(before[k]!=x[k] for k in ("adapter","api_url","model","key_env")):
                x["free_confirmed"]=False
        fd,tmp=tempfile.mkstemp(prefix=".level0-",dir=p.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump(doc,f,indent=2,ensure_ascii=False)
            os.replace(tmp,p)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return snapshot()


def candidate_rows(doc, project, options):
    """The project still decides the external allowlist; catalogue restricts it."""
    if doc["mode"]=="off":
        return []
    chosen=project.get("model_ids")
    explicit=project.get("providers", [project["provider"]] if "provider" in project else None)
    if chosen is not None and (not isinstance(chosen,list) or any(not isinstance(i,str) for i in chosen)):
        raise ValueError("model_ids inválidos")
    mode=project.get("mode","normal")
    if mode not in MODES:
        raise ValueError("Modo de proyecto inválido")
    if mode=="off":
        return []
    rows=[]
    for x in doc["models"]:
        a=x["adapter"]
        if not x["enabled"] or not x["model"] or a=="custom":
            continue
        if chosen is not None and x["id"] not in chosen:
            continue
        if explicit is not None and a not in explicit:
            continue
        if a not in LOCAL and (doc["mode"]=="local" or mode=="local" or not x["free_confirmed"] or (chosen is None and explicit is None)):
            continue
        o={**options[a], "model":x["model"],"catalog_id":x["id"],"api_url":x["api_url"],"key_env":x["key_env"]}
        if a in LOCAL or a=="freellmapi":
            o["port"]=urlsplit(x["api_url"]).port
        else:
            o["free_account_confirmed"]=bool(o["free_account_confirmed"] and x["free_confirmed"])
        rows.append((a,o))
    return rows
