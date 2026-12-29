import json
import os
import time
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "global/skills/orquestar"))
import app_mode
import mission
import packs
import portable
import specialists
import web_claude


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t",
                    "-c", "commit.gpgsign=false", *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def second_pack(folder):
    """A made-up second sector, built from Marketing: enough to test a project with two packs."""
    target = folder / "obra"
    shutil.copytree(folder / "marketing", target)
    for path in [p for p in target.rglob("*") if p.is_file()]:
        text = path.read_text(encoding="utf-8").replace("marketing-", "obra-")
        if path.name == "pack.json":
            data = json.loads(text) | dict(id="obra", nombre="Obra de prueba")
            text = json.dumps(data, ensure_ascii=False)
        elif path.name == "criterios.md":
            text = "# Criterios de revisión · Obra de prueba\n"
        elif path.name == "preguntas.json":
            text = json.dumps([dict(id="tono", pregunta="¿Cómo habla la marca?"),
                               dict(id="avisos", pregunta="¿Qué avisos legales van?")], ensure_ascii=False)
        path.write_text(text, encoding="utf-8")
        if path.parent.name == "agentes":
            path.rename(path.with_name(path.name.replace("marketing-", "obra-")))


class Packs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.origin = self.base / "origin"
        shutil.copytree(REPO / "packs", self.origin / "packs")
        second_pack(self.origin / "packs")
        git(self.origin, "init", "-q")
        self.publish("marketing", "1.0.0")
        patcher = patch.dict(os.environ, ORCHESTRA_HOME=str(self.base / "profile"),
                             ORCHESTRA_PACKS_SOURCE=str(self.origin))
        patcher.start()
        self.addCleanup(patcher.stop)

    def publish(self, pack_id, version):
        meta = self.origin / "packs" / pack_id / "pack.json"
        data = json.loads(meta.read_text(encoding="utf-8"))
        data["version"] = version
        meta.write_text(json.dumps(data), encoding="utf-8")
        git(self.origin, "add", "-A")
        git(self.origin, "commit", "-q", "--allow-empty", "-m", "p")
        git(self.origin, "tag", f"pack-{pack_id}-{version}")

    def act(self, op, **cmd):
        return packs.action(dict(op=op, **cmd), mission.managed_root)

    def install(self, pack_id="marketing", version="1.0.0"):
        shown = self.act("show", id=pack_id, version=version)
        self.act("install", id=pack_id, version=version, confirm=shown["confirm"])
        return shown

    def project(self, name="p", **extra):
        made = app_mode.create_project(name, str(self.base / "work"), mission.change, **extra)
        return made["project"], Path(made["root"])

    def test_shipped_packs_are_valid_and_cannot_run_commands(self):
        for folder in (REPO / "packs").iterdir():
            pack = packs.load(folder)
            for agent in pack["agents"].values():
                tools = agent["content"].split("tools: ")[1].split("\n")[0]
                self.assertNotIn("Bash", tools)

    def test_listing_show_and_install(self):
        rows = self.act("list")["packs"]
        self.assertEqual([(r["id"], r["instalado"], r["disponible"]) for r in rows], [("marketing", False, "1.0.0")])
        shown = self.act("show", id="marketing", version="1.0.0")
        self.assertIn("agentes/marketing-copywriter.md", shown["files"])
        with self.assertRaises(ValueError):
            self.act("install", id="marketing", version="1.0.0", confirm="otro")
        self.assertFalse((self.base / "profile/packs/marketing").exists())
        self.install()
        self.assertNotIn("disponible", self.act("list")["packs"][0])

    def test_offline_keeps_showing_what_is_installed(self):
        self.install()
        with patch.dict(os.environ, ORCHESTRA_PACKS_SOURCE=str(self.base / "nothing")):
            listed = self.act("list")
        self.assertTrue(listed["offline"])
        self.assertTrue(listed["packs"][0]["instalado"])

    def test_bad_packs_are_rejected_without_leftovers(self):
        source = self.origin / "packs/marketing"
        agent = source / "agentes/marketing-copywriter.md"
        original = agent.read_text(encoding="utf-8")
        for number, change in enumerate((
                lambda: (source / "run.py").write_text("print(1)"),
                lambda: (source / ".hidden.md").write_text("x"),
                lambda: agent.write_text(original.replace("Write,", "Write, Bash,"), encoding="utf-8"),
                lambda: agent.write_text(original.replace("sonnet", "haiku"), encoding="utf-8"),
                lambda: agent.write_text(original + "\n!`rm -rf /`\n", encoding="utf-8"),
                lambda: (source / "encargos/landing.json").write_text(json.dumps(dict(
                    nombre="x", descripcion="x", tarjetas=[dict(id="a", agente="copywriter", title="t", acceptance="a",
                                                                checks=["c"], writes=["../x.md"])]))),
        )):
            shutil.rmtree(source)
            shutil.copytree(REPO / "packs/marketing", source)
            change()
            version = f"1.0.{number + 1}"
            self.publish("marketing", version)
            with self.assertRaises(ValueError):
                self.act("show", id="marketing", version=version)
        self.assertFalse((self.base / "profile/packs").exists())
        for bad in ("../x", "A", "", None):
            with self.assertRaises(ValueError):
                self.act("remove", id=bad)

    def test_project_of_a_type_is_born_with_approved_agents(self):
        shown = self.install()
        key, root = self.project(chosen=[shown], answers=dict(negocio="Pan de masa madre"))
        catalog = specialists.catalog(root)
        self.assertEqual(len(catalog), 5)
        self.assertTrue(all(entry["valid"] for entry in catalog.values()))
        self.assertIn("Pan de masa madre", (root / "negocio.md").read_text(encoding="utf-8"))
        self.assertEqual(self.act("project", project=key)["packs"][0]["id"], "marketing")
        with self.assertRaises(ValueError):
            self.project("q", chosen=[dict(id="marketing", confirm="stale")])
        self.assertFalse((self.base / "work/q").exists())
        self.assertEqual(self.project("general")[1].joinpath("negocio.md").exists(), False)

    def order(self, key, root, order="landing", brief="Página para el pan del domingo"):
        row = next(p for p in mission.board()["projects"] if p["id"] == key)
        mission.change(dict(op="pack-order", project=key, id="marketing", order=order, brief=brief,
                            request="o-" + order + row["rev"][:8], rev=row["rev"]))
        return mission.load(root)[0]["mission"]["drafts"]

    def test_an_order_creates_assigned_drafts_with_the_business_context(self):
        shown = self.install()
        key, root = self.project(chosen=[shown], answers=dict(negocio="Pan de masa madre"))
        drafts = self.order(key, root)
        self.assertEqual(len(drafts), 4)
        review = next(t for t in drafts.values() if t["agent"] == "code-reviewer")
        self.assertEqual(review["specialist"], "marketing-revisor")
        self.assertIn("criterios-marketing.md", review["reads"])
        for task in drafts.values():
            self.assertIn("negocio.md", task["reads"])
            self.assertIn("entregas/landing-1/encargo.md", task["reads"])
        first = next(t for t in drafts.values() if t["title"] == "Brief de la página")
        docs = web_claude.bundle(root, first)
        self.assertIn("Pan de masa madre", docs["negocio.md"])
        self.assertIn("pan del domingo", docs["entregas/landing-1/encargo.md"])
        self.assertIn("estratega de marketing", portable.instructions(root, first)[1])
        row = next(p for p in mission.board()["projects"] if p["id"] == key)
        work = [i for i, t in drafts.items() if t["agent"] != "code-reviewer"]
        mission.change(dict(op="approve", project=key, ids=work, request="ap", rev=row["rev"]))
        row = next(p for p in mission.board()["projects"] if p["id"] == key)
        self.assertNotIn("error", row)
        self.assertEqual(sorted(t["status"] for t in row["tasks"]), ["DRAFT"] + ["PENDING"] * 3)
        self.assertEqual([t.get("profileError") for t in row["tasks"]], [None] * 4)
        self.order(key, root)  # a second order gets its own folder
        self.assertTrue((root / "entregas/landing-2/encargo.md").exists())

    def run_task(self, key, root, ident, **answer):
        view = mission.snapshot(root)
        shown = next(t for t in view["tasks"] if t["id"] == ident)  # what the person confirms on screen
        with patch.object(web_claude, "allowed", return_value="claude"), patch.object(mission, "execute") as job:
            mission.web_action(dict(project=key, op="run", task=ident, confirm=True, rev=view["rev"], request="r" + ident,
                                    route29=shown.get("route29"), profile29=shown.get("profile29"), verify_mode=shown.get("verification")))
            for _ in range(200):
                if job.called:
                    break
                time.sleep(.01)
        packet = job.call_args.args[1][3]
        with patch.object(web_claude, "allowed", return_value="claude"), patch.object(
                web_claude, "ask", return_value=dict(answer=json.dumps(answer), warning="")) as ask:
            ok, receipt = web_claude.worker(root, packet)
        self.assertTrue(ok, receipt["summary"])
        with mission.lock(mission.ledger(root)):  # what the runner does when the process ends
            doc, tasks, _ = mission.load(root)
            task = tasks[packet["task"]["id"]]
            del task["worker"]
            mission.plan.close_task(task, receipt, ok, mission.now())
            mission.save(root, doc)
        return ask.call_args.args[2], receipt

    def test_a_landing_order_runs_to_the_review(self):
        shown = self.install()
        key, root = self.project(chosen=[shown], answers=dict(negocio="Pan de masa madre"))
        drafts = self.order(key, root)
        by_title = {t["title"]: i for i, t in drafts.items()}
        row = next(p for p in mission.board()["projects"] if p["id"] == key)
        work = [i for i, t in drafts.items() if t["agent"] != "code-reviewer"]
        mission.change(dict(op="approve", project=key, ids=work, request="ap", rev=row["rev"]))
        for title, output in (("Brief de la página", "BRIEF-1"), ("Textos de la página", "TEXTOS-1"),
                              ("Página HTML", "<p>PAGINA-1</p>")):
            ident = by_title[title]
            task = mission.load(root)[1][ident]
            prompt, receipt = self.run_task(key, root, ident, ok=True, summary="Hecho", content=output,
                                            evidence={check: "ok" for check in task["checks"]})
            self.assertIn("Pan de masa madre", prompt)
            self.assertEqual((root / task["writes"][0]).read_text(encoding="utf-8"), output)
        review = by_title["Revisar antes de publicar"]
        row = next(p for p in mission.board()["projects"] if p["id"] == key)
        mission.change(dict(op="approve", project=key, ids=[review], request="ap2", rev=row["rev"]))
        task = mission.load(root)[1][review]
        prompt, receipt = self.run_task(
            key, root, review, ok=True, summary="Revisado", issues=[],
            evidence={check: "ok" for check in task["checks"]},
            findings={ref: "Cumple" for ref in task["references"]})
        for expected in ("Criterios de revisión · Marketing", "PAGINA-1", "TEXTOS-1", "Eres quien revisa"):
            self.assertIn(expected, prompt)
        self.assertEqual(mission.load(root)[1][review]["status"], "DONE")

    def test_every_order_of_every_pack_is_accepted_by_the_panel(self):
        self.publish("obra", "1.0.0")
        for pack_id in ("marketing", "obra"):
            shown = self.install(pack_id)
            key, root = self.project(pack_id, chosen=[shown])
            for order in shown["encargos"]:
                row = next(p for p in mission.board()["projects"] if p["id"] == key)
                mission.change(dict(op="pack-order", project=key, id=pack_id, order=order["id"], brief="x",
                                    request=order["id"], rev=row["rev"]))

    def test_add_update_and_remove_never_touch_what_the_person_changed(self):
        shown = self.install()
        key, root = self.project()
        mine = root / ".claude/agents/marketing-copywriter.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("---\nname: marketing-copywriter\n---\nmine\n", encoding="utf-8")
        added = self.act("add", project=key, id="marketing", confirm=shown["confirm"])
        self.assertEqual(added["kept"], ["marketing-copywriter"])
        self.assertIn("mine", mine.read_text(encoding="utf-8"))
        edited = root / ".claude/agents/marketing-estratega.md"
        edited.write_text(edited.read_text(encoding="utf-8") + "\nMy rule.\n", encoding="utf-8")
        for name in ("copywriter", "estratega", "guionista"):
            path = self.origin / f"packs/marketing/agentes/marketing-{name}.md"
            path.write_text(path.read_text(encoding="utf-8") + "\nNueva regla.\n", encoding="utf-8")
        self.publish("marketing", "1.1.0")
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file() and ".git" not in p.parts}
        self.install(version="1.1.0")
        self.assertEqual(before, {p: p.read_bytes() for p in before})  # installing changes no project
        self.assertTrue(self.act("project", project=key)["packs"][0]["actualizable"])
        view = self.act("update", project=key, id="marketing")
        self.assertEqual(view["changes"], ["marketing-guionista"])
        self.act("update", project=key, id="marketing", confirm=view["confirm"])
        self.assertIn("Nueva regla", (root / ".claude/agents/marketing-guionista.md").read_text(encoding="utf-8"))
        self.assertIn("My rule", edited.read_text(encoding="utf-8"))
        self.act("remove", id="marketing")
        self.assertTrue((root / ".claude/agents/marketing-guionista.md").exists())
        self.assertFalse(self.act("project", project=key)["packs"][0]["instalado"])

    def test_own_criteria_survive_an_update(self):
        shown = self.install()
        key, root = self.project(chosen=[shown])
        criteria = root / "criterios-marketing.md"
        own = criteria.read_bytes() + b"\n- Aviso legal propio.\n"
        criteria.write_bytes(own)
        source = self.origin / "packs/marketing/criterios.md"
        source.write_text(source.read_text(encoding="utf-8") + "\n- Regla nueva.\n", encoding="utf-8")
        self.publish("marketing", "1.1.0")
        self.install(version="1.1.0")
        view = self.act("update", project=key, id="marketing")
        self.assertIn("criterios-marketing.md", view["kept"])
        self.act("update", project=key, id="marketing", confirm=view["confirm"])
        self.assertEqual(criteria.read_bytes(), own)

    def test_untouched_criteria_are_updated_even_with_windows_line_endings(self):
        shown = self.install()
        key, root = self.project(chosen=[shown])
        criteria = root / "criterios-marketing.md"
        criteria.write_bytes(criteria.read_bytes().replace(b"\n", b"\r\n"))
        source = self.origin / "packs/marketing/criterios.md"
        source.write_text(source.read_text(encoding="utf-8") + "\n- Regla nueva.\n", encoding="utf-8")
        self.publish("marketing", "1.1.0")
        self.install(version="1.1.0")
        view = self.act("update", project=key, id="marketing")
        self.assertIn("criterios-marketing.md", view["changes"])

    def test_agents_survive_a_clone_that_converts_line_endings(self):
        shown = self.install()
        _, root = self.project(chosen=[shown])
        clone = self.base / "clone"
        subprocess.run(["git", "-c", "core.autocrlf=true", "clone", "-q", str(root), str(clone)], check=True)
        catalog = specialists.catalog(clone)
        self.assertEqual(len(catalog), 5)
        self.assertTrue(all(entry["valid"] for entry in catalog.values()))

    def test_installed_list_needs_no_network(self):
        self.install()
        with patch.object(packs, "git", side_effect=AssertionError("network")):
            self.assertEqual([p["id"] for p in self.act("installed")["packs"]], ["marketing"])

    def test_two_packs_in_one_project(self):
        self.publish("obra", "1.0.0")
        first, second = self.install("marketing"), self.install("obra")
        key, root = self.project(chosen=[first, second],
                                 answers=dict(tono="Cercano", avisos="AVISO-LEGAL", negocio="Pisos"))
        text = (root / "negocio.md").read_text(encoding="utf-8")
        self.assertEqual(text.count("Cercano"), 1)  # asked and written once
        self.assertEqual(text.count("¿Cómo"), 1)
        self.assertIn("AVISO-LEGAL", text)
        self.assertIn("tono", self.act("project", project=key)["answered"])
        row = next(p for p in mission.board()["projects"] if p["id"] == key)
        mission.change(dict(op="pack-order", project=key, id="marketing", order="landing", brief="x",
                            also=["obra"], request="two", rev=row["rev"]))
        drafts = mission.load(root)[0]["mission"]["drafts"].values()
        review = next(t for t in drafts if t["agent"] == "code-reviewer")
        self.assertIn("criterios-obra.md", review["reads"])
        self.assertIn("criterios-obra.md", review["acceptance"])
        self.assertIn("Criterios de revisión · Obra de prueba",
                      web_claude.bundle(root, review | dict(reads=["criterios-obra.md"]))["criterios-obra.md"])
        for wrong in (["marketing"], ["nada"], ["../x"], "constructora"):
            row = next(p for p in mission.board()["projects"] if p["id"] == key)
            with self.assertRaises(ValueError):
                mission.change(dict(op="pack-order", project=key, id="marketing", order="video", brief="x",
                                    also=wrong, request="bad" + str(wrong), rev=row["rev"]))
        self.assertFalse((root / "entregas/video-1").exists())

    def test_a_blank_common_question_is_written_once(self):
        self.publish("obra", "1.0.0")
        _, root = self.project(chosen=[self.install("marketing"), self.install("obra")])
        text = (root / "negocio.md").read_text(encoding="utf-8")
        self.assertEqual(text.count("**¿Cómo"), 1)

    def test_installed_packs_are_part_of_the_profile_that_is_backed_up(self):
        import profile_data
        self.assertIn("packs", profile_data.CONFIG)


if __name__ == "__main__":
    unittest.main()
