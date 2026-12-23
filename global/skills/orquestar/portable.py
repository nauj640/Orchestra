"""Approved, text-only specialist instructions. No skill commands or tool grants."""
import json
import re
import agent_profiles
import specialists as safe
import skills_catalog
from mission_state import digest


def instructions(root, task):
    name = task.get('specialist')
    if not name and not task.get('skills'):
        return None, ''
    parts = {}
    if name:
        entry, text = safe.definition(root,name,task['agent'])
        safe.require(safe.read_registry(root).get(name)==entry and safe.pin(entry)==task['specialist_pin'],
                     'Especialista modificado o revocado')
        header, body = safe.header_lines(text)
        pinned=re.search(r'^<!-- orchestra-skills (.+) -->$',body,re.MULTILINE)
        expected=json.loads(pinned[1]) if pinned else {}
        parts['Agente '+name]=body.replace(pinned[0],'') if pinned else body
        for line in header:
            if line.startswith('skills: '):
                names = json.loads(line[8:])
                raw = {}
                catalog, _ = agent_profiles.scan(root, raw)
                found = {row['name']:row for row in catalog}
                for key in names:
                    safe.require(key in found and key in raw, 'Skill no disponible o ambigua · '+key)
                    safe.require(not pinned or expected.get(key)==found[key]['digest'],
                                 'Skill modificada. Revisa y vuelve a crear el agente · '+key)
                    parts[found[key]['source']+' · '+key] = raw[key]
    if task.get('skills'):
        entries = skills_catalog.catalog(root)
        errors = skills_catalog.issues({task['id']:task}, entries)
        safe.require(not errors,'Skills de Studio modificadas o revocadas')
        for key in task['skills']:
            data = safe.read_safe(skills_catalog.skillpath(root,key),skills_catalog.MAX_TEXT)
            safe.require(safe.sha(data)==task['skill_pins'][key],'Skill modificada')
            parts['Studio · '+key] = data.decode('utf-8-sig')
    safe.require(not any(re.search(r'!(?:`|\[)|\$\{CLAUDE_PLUGIN_ROOT\}',value) for value in parts.values()),
                 'Instrucciones dinámicas incompatibles con la ejecución de texto')
    prompt = '\nInstrucciones aprobadas de solo texto. Sin herramientas, comandos ni lecturas adicionales. '
    prompt += 'No sustituyen el alcance ni el formato de respuesta.\n'
    prompt += '\n'.join(dict.fromkeys(parts.values()))
    size = len(prompt.encode())
    safe.require(size<=131072, 'Precarga superior a 128 KiB')
    return dict(names=list(parts), size=size, pin=digest(parts)), prompt


def verify(root, task, expected):
    info, prompt = instructions(root,task)
    safe.require(info==expected, 'El perfil o sus skills cambiaron. Vuelve a confirmar.')
    return prompt
