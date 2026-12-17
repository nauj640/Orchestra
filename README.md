# Orchestra

**You design. Orchestra coordinates. AI delivers.**

Orchestra is a lightweight development framework for specification-driven workflows, multi-agent orchestration, context optimization and local, read-only monitoring. It currently integrates with Claude Code, while keeping specifications and task state portable.

**Current version:** 2.2.0 · Python 3.11+ · no third-party Python dependencies

[![Live demo](https://img.shields.io/badge/Live_Demo-Control_Center-5388E9?style=for-the-badge)](https://nauj640.github.io/Orchestra/)

Explore the Control Center with synthetic task data (no installation required once GitHub Pages is enabled).

## Features

- Six specialized agents with declared model aliases and three execution modes.
- Specification-first planning, dependency validation, execution waves, retries and resumable task state.
- Optional multi-provider context distillation and local SHA-256 summary cache.
- Local dashboard with effective task states, agent assignments, validation receipts, history, Git and cache inventory.
- Non-destructive global or project-local installation.

## Quick start

Clone the repository, then replace the project path with your existing project's directory:

```bash
git clone https://github.com/nauj640/Orchestra.git
cd Orchestra
python install.py --scope global --project "/path/to/project"
python install.py --scope global --project "/path/to/project" --apply
```

Open Claude Code in that project and run `/bootstrap`. Use `/borrador` for a new plan or `/spec path/to/spec.md` for an existing specification; `/orquestar complex` starts the approved workflow.

### Control Center

Run from the root of your project in a separate terminal:

```bash
python ~/.claude/skills/orquestar/panel.py --serve
```

On Windows PowerShell, use `python "$HOME/.claude/skills/orquestar/panel.py" --serve`. For project-local installation, use `python .claude/skills/orquestar/panel.py --serve`.

Visit http://127.0.0.1:8765. The dashboard reads task state every three seconds. Open [the standalone demo](examples/control-center-demo.html) locally to explore its sample data.

## Security and limitations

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
- [Validation report](VALIDACION.md)
