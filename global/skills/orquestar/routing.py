"""Conservative model recommendations. No model is invoked by Python."""
DEFAULT = {"explorador":"haiku","destilador":"haiku","arquitecto":"opus",
           "implementador":"sonnet","tester":"sonnet","code-reviewer":"sonnet"}
LEVELS = {"fast","standard","complex"}


def configuration(policy):
    c=policy.get("routing",{})
    if not isinstance(c,dict) or any(type(c.get(k,default)) is not bool for k,default in
        (("enabled",True),("allow_fast_writes",True))):
        raise ValueError("invalid routing configuration")
    return c.get("enabled",True),c.get("allow_fast_writes",True)


def retried(task):
    """A retry or a requested correction: never lower capability or effort for it."""
    return (bool(task.get("revision")) or task["attempts"]>1
            or (task["attempts"]>0 and task["status"] in {"PENDING","FAILED"}))


def effort(task, policy):
    """"low" only for explicit fast work on its first try. None keeps the user's own setting."""
    enabled,_=configuration(policy)
    if (not enabled or task.get("complexity")!="fast" or task["agent"] in {"arquitecto","code-reviewer"}
            or retried(task) or "**" in task["reads"]+task["writes"]):
        return None
    return "low"


def recommend(task, policy):
    enabled,fast_writes=configuration(policy)
    role=task["agent"]
    complexity=task.get("complexity","standard")
    scope=task["reads"]+task["writes"]
    unknown="**" in scope
    retry=retried(task)
    model=DEFAULT[role]
    reason=("Complejidad standard (implícita); modelo habitual del rol." if "complexity" not in task
            else f"Complejidad {complexity} explícita; modelo habitual del rol.")
    if not enabled:
        return {"model":None,"complexity":complexity,"reason":"Routing desactivado; usa modelo declarado."}
    if role=="arquitecto":
        reason="Decisiones de arquitectura: mantener Opus."
    elif complexity=="complex":
        model="opus" if role in {"implementador","tester","code-reviewer"} else "sonnet"
        reason="Complejidad explícita: elevar capacidad; requiere disponibilidad y presupuesto autorizado."
    elif retry or unknown:
        model="sonnet"
        reason="Reintento o alcance desconocido: nunca reducir capacidad."
    elif complexity=="fast" and role in {"implementador","tester"} and fast_writes and len(scope)<=3 and task["writes"]:
        model="haiku"
        reason="Fast explícito y acotado, con permiso de política; mantener todos los checks."
    elif complexity=="fast" and role in {"implementador","tester"} and task["writes"]:
        reason=("Fast explícito; Haiku de escritura desactivado por política." if not fast_writes
                else "Fast explícito; alcance excede el límite para Haiku.")
    return {"model":model,"complexity":complexity,"reason":reason}


def execution_mode(policy):
    mode = policy.get("execution_mode", "auto")
    if mode not in ("auto", "eco", "full"):
        raise ValueError("execution_mode must be auto, eco or full")
    return mode


def execution(task, policy):
    """Select a worker without invoking tools or changing model permissions."""
    mode = execution_mode(policy)
    if "specialist" in task or task.get("skills"):
        return "delegate"
    if task["agent"] != "implementador" or mode == "full":
        return "delegate"
    scope = task["reads"] + task["writes"]
    if (task.get("complexity", "standard") == "complex" or task["attempts"]
            or "**" in scope or len(task["writes"]) != 1
            or len(task["checks"]) != 1):
        return "delegate"
    if len(set(scope)) > (8 if mode == "eco" else 6):
        return "delegate"
    return "direct"
