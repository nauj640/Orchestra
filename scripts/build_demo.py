"""Build the public demo (docs/index.html) from the real Mission Control page.

The demo is mission.html with a simulated backend and invented data, so it cannot fall behind
the product. Run this after changing the page; --check fails when the published copy is stale.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "global/skills/orquestar/mission.html"
FIXTURE = ROOT / "scripts/demo/fixture.json"
SHIM = ROOT / "scripts/demo/shim.js"
OUTPUT = ROOT / "docs/index.html"
BANNER = """<main>
<aside class="row" style="gap:10px;margin:0 0 18px;padding:9px 14px;border:1px dashed var(--amber);border-radius:10px;font-size:13px">
<b style="color:var(--amber)">Demostración</b><span style="flex:1 1 240px">Datos inventados. Puedes tocar todo: nada se ejecuta ni sale de tu navegador.</span>
<button id="demoReset" style="min-height:30px;padding:4px 10px">Restablecer</button>
<a href="studio/">Workflow Studio ↗</a><a href="monitor/">Control Center ↗</a><a href="https://github.com/nauj640/Orchestra">GitHub ↗</a>
</aside>"""


def replace(page, old, new, count=1):
    found = page.count(old)
    if found != count:
        raise ValueError(f"mission.html cambió: se esperaban {count} apariciones de {old!r} y hay {found}. Actualiza {Path(__file__).name}.")
    return page.replace(old, new)


def build():
    page = PAGE.read_text(encoding="utf-8")
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    # "</" would close the script element early.
    data = json.dumps(fixture, ensure_ascii=False, separators=(",", ":"), sort_keys=True).replace("</", "<\\/")
    shim = replace(SHIM.read_text(encoding="utf-8"), "__FIXTURE__", data)
    page = replace(page, "TOKEN_VALUE", "demo")
    page = replace(page, "BUILD_VERSION", version, page.count("BUILD_VERSION"))
    page = replace(page, "<script>\n'use strict';", "<script>\n" + shim + "</script>\n<script>\n'use strict';")
    page = replace(page, "<main>", BANNER)
    page = replace(page, '<button id="packsOpen">', '<button id="packsOpen" hidden>')  # packs download real files
    # Pages of the running product that do not exist on a static site.
    page = replace(page, '<a id="homeMonitor" href="/">Monitor de inicio</a><a id="homeStudio" href="/studio">Studio</a>',
                   '<a id="homeMonitor" href="monitor/">Monitor de inicio</a><a id="homeStudio" href="studio/">Studio</a>')
    page = replace(page, "link.href = '/mission/project/' + p.id + '/' + view;", "link.href = view + '/';")
    page = replace(page, "location.assign('/mission/project/'+x.id+'/monitor')", "location.assign('monitor/')")
    page = replace(page, "location.assign('/mission/project/'+p.id+'/monitor')", "location.assign('monitor/')")
    return replace(page, "<title>", "<title>Demo · ")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Solo comprobar que docs/index.html está al día")
    args = parser.parse_args()
    page = build()
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != page:
            raise SystemExit("La demo está desactualizada. Ejecuta: python scripts/build_demo.py")
        print("Demo al día")
    else:
        OUTPUT.write_text(page, encoding="utf-8", newline="\n")
        print(f"Escrito {OUTPUT.relative_to(ROOT)} · {len(page.encode())} bytes")


if __name__ == "__main__":
    main()
