# Orchestra

[P2 · MMO y Energía](P2.md) · `python3 p2.py`

[Gemini · Groq · OpenRouter · Claude Code](BATERIA.md) · `python3 bateria.py`

**2.9.0-rc.7 · Preview** — [Agent engines and review rounds (ES)](MOTORES.md) · [Loop lab (ES)](BUCLES.md) · [Group cards and manage local history](global/skills/orquestar/MISSION.md). The default installer still tracks stable releases.

[Installation and updates (ES)](INSTALACION.md) · [Mission Control installer](orchestra.py)

[Mission Control · local multi-project dashboard](global/skills/orquestar/MISSION.md)
**You design. Orchestra coordinates. AI delivers.**

Orchestra is a lightweight development framework for specification-driven workflows, multi-agent orchestration, context optimization and local monitoring with explicit analytics opt-in. It currently integrates with Claude Code, while keeping specifications and task state portable.

[![Orchestra demo with Mission Control, Control Center and Workflow Studio](docs/assets/orchestra-demo.gif)](https://nauj640.github.io/Orchestra/)

**[Mission Control · All projects](https://nauj640.github.io/Orchestra/)** · [Control Center · Single project](https://nauj640.github.io/Orchestra/monitor/) · [Workflow Studio](https://nauj640.github.io/Orchestra/studio/)

The Mission Control demo is the real page with a simulated backend: run, approve and retry tasks, read their diffs, browse files and link a sample folder. Everything uses invented data and runs in your browser, without installation or model calls.

**Version:** see [VERSION](VERSION) (candidate until validated) · Python 3.11+ · no third-party Python dependencies

**P5 measurements.** RC6 used 20 turns versus 23–24 for RC5 in three completed pairs. Estimated cost fell twice and rose once. Easel differed in every pair, so savings remain unconfirmed. [Measurements and limitations](benchmarks/p5/RESULTADOS-260.md)

The marketplace follows main. For the previous stable source, see [2.3.0](https://github.com/nauj640/Orchestra/tree/42dd4702a8449ff1eebcbce478f8ab5365a5e3fb). Do not enable two Orchestra copies simultaneously. See [RC2 notes](RC2.md).

## Design principles — token efficiency first

Orchestra is a lightweight orchestration layer, not a second implementation of Claude Code. Every proposed feature must justify its incremental token cost and its distinct value.

1. **Token efficiency first.** Minimize unnecessary context, redundant instructions, model calls and agent handoffs.
2. **Reuse before building.** Prefer native capabilities and established tools; implement only missing Orchestra-specific functionality.
3. **Choose the right model.** Use the least costly model that reliably meets the task's complexity, risk and acceptance criteria; escalate when evidence warrants it.
4. **Deterministic operations first.** Use local scripts for validation, dependency planning, aggregation and other deterministic work instead of model calls.
5. **Reuse verified results.** Prefer valid caches, scoped memory and compact context; do not reuse stale or incompatible evidence.
6. **Measure before optimizing.** Compare equivalent workloads and report observed token, cache, cost and timing data separately; distinguish missing data from zero.
7. **Protect quality, privacy and safety.** Never sacrifice verification, permissions, correctness or independent review merely to save tokens.

**Golden rule:** build only what creates distinct value and demonstrably justifies its token overhead. See the [roadmap acceptance criteria](ROADMAP.md#criterios-de-aceptación-transversales).

## Features

- Six official agent roles, per-task model recommendations and compact dispatch context.
- Workflow Studio: connected task graph, drag/reconnect, zoom, minimap, draft approval, reusable recipes and opt-in imported skill references. [Studio guide](global/skills/orquestar/STUDIO.md).
- Optional project specialists: create with `/orchestra:crear-agente`, review and assign to individual pending tasks with `/orchestra:flujo`. [P1 guide](global/skills/orquestar/SPECIALISTS.md).
- Local aggregate analytics and explicit preview/apply maintenance; no network telemetry.
- Specification-first planning, dependency validation, execution waves, retries and resumable task state.
- Optional multi-provider context distillation and local SHA-256 summary cache.
- Local dashboard with effective task states, agent assignments, validation receipts, history, Git and cache inventory.
- Native plugin or non-destructive standalone global/project installation.
- Three persistent dashboard themes: Claro (light violet), Oscuro (classic dark) and H (dark violet).

## Projects Edition (mobile)

[Orchestra Projects Edition](projects/README.md) is a separate, optional workflow for Claude Projects on a phone or tablet. Use the private artifact workflow or the [mobile JSON dashboard](https://nauj640.github.io/Orchestra/projects/). It does not change the native plugin or standalone installation.

## Quick start — native Claude Code plugin

Inside Claude Code:

```text
/plugin marketplace add nauj640/Orchestra
/plugin install orchestra@orchestra
```

Open your project and run `/orchestra:bootstrap` (preview and approve project files), then `/orchestra:doctor`. Python 3.11+ must be available; the SessionStart hook uses the `python` executable. Use `/orchestra:spec`, `/orchestra:orquestar` and `/orchestra:panel`. The plugin does not overwrite existing project files or install duplicate global agents. If migrating from standalone, remove only unmodified legacy copies after reviewing backups; do not enable both variants for the same project.

Update: `/plugin marketplace update orchestra`, then `/plugin update orchestra@orchestra`. For development from a clone: `claude --plugin-dir ./global`. Validate with `claude plugin validate ./global` and `claude plugin validate .`.

## Standalone installation

Clone the repository, then replace the project path with your existing project's directory:

```bash
git clone https://github.com/nauj640/Orchestra.git
cd Orchestra
python install.py --scope global --project "/path/to/project"
python install.py --scope global --project "/path/to/project" --apply
```

Open Claude Code in that project and run `/bootstrap`. Use `/borrador` for a new plan or `/spec path/to/spec.md` for an existing specification; `/orquestar complex` starts the approved workflow.

### Control Center

Plugin users: run `/orchestra:panel` for the local server command. The theme selector offers Claro, Oscuro and H, and stores the preference in the browser.

Run from the root of your project in a separate terminal:

```bash
python ~/.claude/skills/orquestar/panel.py --serve
```

On Windows PowerShell, use `python "$HOME/.claude/skills/orquestar/panel.py" --serve`. For project-local installation, use `python .claude/skills/orquestar/panel.py --serve`.

Visit http://127.0.0.1:8765. The dashboard reads task state every three seconds. Open [the standalone demo](examples/control-center-demo.html) locally to explore its sample data.

## Security and limitations

The native plugin includes a read-only SessionStart reminder and bounded prompt audit, plus opt-in local transcript observations on Stop, SubagentStop and SessionEnd. No model calls or automatic network; runtime coverage still requires Claude Code validation.

External providers are disabled by default; enabling them requires project policy and explicit consent. Filtered material may still be sensitive. Use approved accounts and providers only; the framework cannot certify free-tier billing. Do not expose the dashboard beyond localhost. The framework does not automatically verify live agent processes, actual model selection, token savings or API costs. Planned and observed state are distinguished.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Documentation

- [Spanish installation and usage guide](LEEME.md)
- [Task format and orchestration](global/skills/orquestar/FORMAT.md)
- [Context distillation and provider policies](global/skills/orquestar/DESTILACION.md)
- [Changelog](CHANGELOG.md)
- [Roadmap and improvement candidates](ROADMAP.md)
- [Validation report](VALIDACION.md)
- [Efficiency, analytics and maintenance](global/skills/orquestar/EFFICIENCY.md)
- [Historical RC1 P0 validation guide](PRUEBAS-P0.md)
- [RC2 changes and limitations](RC2.md)

### RC5 — Doctor, command wiki and analytics control
The local panel includes Doctor (Orchestra integrity checks), a searchable ES/EN command wiki and an explicit, reversible analytics opt-in. The only writable HTTP endpoint changes the canonical project policy analytics.auto_transcript; tasks, agents, skills and workflows remain read-only. Same-origin and per-server token checks protect the endpoint. Static exports cannot write. Run `/orchestra:doctor integrity` for Orchestra-specific checks, or Claude Code’s native `/doctor prompt-audit` (v2.1.283+, claude-api enabled; uses tokens). Standalone uses `/orchestra-doctor integrity`, avoiding the native name. The bundled baseline is not a remote update checker.


Maintenance / Mantenimiento: [MANTENIMIENTO.md](MANTENIMIENTO.md).
