"""Évolution autonome des skills et agents (lot 4) : créer, tester, améliorer, versionner, revenir en arrière.

Garde-fous techniques (aucun filtre de contenu) :
- le modèle ne reçoit aucun accès aux fichiers : il produit du texte, que ce module écrit uniquement
  dans ``skills/_brouillons``, puis dans les créations personnelles une fois validé ;
- le pack Atlas (lecture seule), les skills importés et les réglages d'autonomie ne sont jamais
  modifiés par le modèle ; seul l'utilisateur change le niveau d'autonomie, par l'interface ;
- chaque écriture crée une version (copie datée + commit git local si git est installé) et une ligne
  dans le journal ; n'importe quelle version se restaure ;
- un skill créé par Atlas ne contient que du Markdown : aucun script.
"""
import json
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .online import local_only
from . import variantes
from .skills import parse, render, validate, slug
from .skill_select import Selector, context_block, query_words

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

LEVELS = ("proposer", "semi", "auto")
DEFAULT = {"level": "semi", "auto_from_studio": True, "improve_hours": 24, "last_improve": 0, "min_score": 0.6}
PROTECTED = {"security", "env-manager", "backup", "cto"}
MAX_TESTS = 12

WRITER = """Tu rédiges un SKILL pour l'assistant local Atlas. Réponds UNIQUEMENT par un objet JSON valide :
{"name": "nom-en-minuscules-avec-tirets", "description": "ce que fait le skill ET quand l'utiliser (1 à 2 phrases)",
 "body": "instructions en Markdown : étapes numérotées, exemples, erreurs à éviter",
 "tests": [{"question": "demande type d'un utilisateur", "expect": ["mot attendu", "autre mot"]}]}
Écris en français. 3 à 5 tests : chaque question doit déclencher ce skill, et chaque mot attendu doit
apparaître dans une bonne réponse. Aucun script, aucune commande à exécuter automatiquement."""

IMPROVER = """Tu améliores un SKILL existant d'Atlas d'après ses tests échoués. Réponds UNIQUEMENT par un objet JSON :
{"description": "...", "body": "..."}. Garde le même objectif, corrige ce qui fait échouer les tests,
reste concis. Écris en français. Aucun script."""


def parse_tests(value):
    """Tests au format liste de {question, expect} ou texte « question => mot1, mot2 » (une ligne par test)."""
    if isinstance(value, str):
        rows = []
        for line in value.splitlines():
            if "=>" in line:
                q, e = line.split("=>", 1)
                rows.append({"question": q.strip(), "expect": [x.strip() for x in e.split(",") if x.strip()]})
        value = rows
    if not isinstance(value, list):
        raise ValueError("Tests : liste attendue.")
    out = []
    for t in value[:MAX_TESTS]:
        if not isinstance(t, dict):
            continue
        q = " ".join(str(t.get("question", "")).split())[:500]
        expect = [str(x).strip()[:80] for x in (t.get("expect") or []) if str(x).strip()][:8]
        if len(q) >= 5:
            out.append({"question": q, "expect": expect})
    return out


def extract_json(text):
    text = str(text).strip()
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("Le modèle n'a pas renvoyé de JSON.")
    data = json.loads(m.group(0))
    if not isinstance(data, dict):
        raise ValueError("Objet JSON attendu.")
    return data


class Evolver:
    def __init__(self, path, library, engine=None, lock=None, selector=None):
        self.path = Path(path)
        self.library = library
        self.engine = engine
        self.direction = None  # fonction facultative branchée par le serveur (direction.py)
        self.lock = lock or threading.Lock()  # verrou de génération partagé avec le chat
        self.selector = selector or Selector(path, library, engine)
        self.drafts = library.dirs["skill"] / "_brouillons"
        self.versions = self.path / "skills_versions"
        self.variants = variantes.Archive(self.path / "skills_variantes")       # v0.87.0
        self.journal_path = self.path / "skills_journal.jsonl"
        self.config_path = self.path / "skills_evolution.json"
        self.config = dict(DEFAULT)
        try:
            self.config.update(json.loads(self.config_path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            pass
        self.state_lock = threading.RLock()
        self.running = None
        self.message = "Aucune tâche en cours."
        self.stop_event = threading.Event()
        self.git = shutil.which("git")
        self.halted = lambda: False            # v0.68.0 : « Tout arrêter », branché par le serveur
        self.thread = threading.Thread(target=self._scheduler, daemon=True)
        self.thread.start()

    # ----- réglages (utilisateur uniquement) -----
    def configure(self, data):
        with self.state_lock:
            if "level" in data:
                if data["level"] not in LEVELS:
                    raise ValueError("Niveau d'autonomie : proposer, semi ou auto.")
                self.config["level"] = data["level"]
            if "auto_from_studio" in data:
                self.config["auto_from_studio"] = bool(data["auto_from_studio"])
            if "improve_hours" in data:
                h = int(data["improve_hours"])
                if not 1 <= h <= 720:
                    raise ValueError("Intervalle d'amélioration : 1 à 720 heures.")
                self.config["improve_hours"] = h
            self._save_config()
            self.log("réglages", "", "", "user", f"niveau {self.config['level']}")
            return self.status()

    def _save_config(self):
        tmp = self.config_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.config, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.config_path)

    def status(self):
        return {**self.config, "running": self.running, "message": self.message, "git": bool(self.git),
                "drafts": self.list_drafts(), "journal": self.journal(40)}

    # ----- journal et versions -----
    def log(self, action, kind, name, by, detail="", version=""):
        row = {"time": int(time.time()), "action": action, "kind": kind, "name": name, "by": by, "detail": detail[:300], "version": version}
        with self.journal_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    def journal(self, limit=100):
        try:
            lines = self.journal_path.read_text(encoding="utf-8").splitlines()[-limit:]
        except OSError:
            return []
        out = []
        for l in reversed(lines):
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
        return out

    def _snapshot(self, kind, name, by, reason):
        """Copie datée du skill/agent personnel avant modification, plus commit git si disponible."""
        target = self._user_file(kind, name)
        if not target.exists():
            return ""
        vid = time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"
        dest = self.versions / kind / name / vid
        dest.mkdir(parents=True, exist_ok=True)
        if kind == "skill":
            shutil.copytree(target.parent, dest, dirs_exist_ok=True)
        else:
            shutil.copy2(target, dest / target.name)
            t = target.with_suffix(".tests.json")
            if t.exists():
                shutil.copy2(t, dest / t.name)
        self._git_commit(f"{by} : {reason} ({kind} {name})")
        return vid

    def _git_commit(self, message):
        if not self.git:
            return
        try:
            repo = self.path
            if not (repo / ".git").exists():
                subprocess.run([self.git, "init", "-q"], cwd=repo, check=True, timeout=20, capture_output=True, creationflags=NO_WINDOW)
                (repo / ".gitignore").write_text("/*\n!/.gitignore\n!/skills/\n!/agents/\n/skills/_bibliotheque/\n/agents/_bibliotheque/\n", encoding="utf-8")
            subprocess.run([self.git, "add", "-A", "skills", "agents", ".gitignore"], cwd=repo, timeout=60, capture_output=True, creationflags=NO_WINDOW)
            subprocess.run([self.git, "-c", "user.name=Atlas", "-c", "user.email=atlas@localhost", "commit", "-q", "-m", message],
                           cwd=repo, timeout=60, capture_output=True, creationflags=NO_WINDOW)
        except (OSError, subprocess.SubprocessError):
            pass

    def versions_of(self, kind, name):
        d = self.versions / kind / slug(name)
        return sorted((p.name for p in d.iterdir() if p.is_dir()), reverse=True) if d.is_dir() else []

    def restore(self, kind, name, version):
        name = slug(name)
        if kind not in ("skill", "agent") or not re.fullmatch(r"[0-9-]{15,25}", str(version)):
            raise ValueError("Version invalide.")
        src = self.versions / kind / name / version
        if not src.is_dir():
            raise ValueError("Version introuvable.")
        current = self._snapshot(kind, name, "user", "avant restauration")
        target = self._user_file(kind, name)
        if kind == "skill":
            if target.parent.exists():
                shutil.rmtree(target.parent)
            shutil.copytree(src, target.parent)
        else:
            for f in src.iterdir():
                shutil.copy2(f, self.library.dirs["agent"] / f.name)
        self.library.reload()
        self._git_commit(f"user : restauration {kind} {name} {version}")
        self.log("restauration", kind, name, "user", f"version {version} (état précédent : {current})", version)
        return {"ok": True}

    def _user_file(self, kind, name):
        return self.library.dirs["skill"] / name / "SKILL.md" if kind == "skill" else self.library.dirs["agent"] / f"{name}.md"

    # ----- tests -----
    def tests_path(self, kind, name, draft=False):
        if kind == "skill":
            return (self.drafts if draft else self.library.dirs["skill"]) / name / "tests.json"
        return (self.drafts / "_agents" if draft else self.library.dirs["agent"]) / f"{name}.tests.json"

    def read_tests(self, kind, name, draft=False):
        try:
            return parse_tests(json.loads(self.tests_path(kind, name, draft).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return []

    def save_tests(self, kind, name, tests):
        tests = parse_tests(tests)
        p = self.tests_path(kind, slug(name))
        if not p.parent.exists():
            raise ValueError("Crée d'abord le skill ou l'agent.")
        p.write_text(json.dumps(tests, ensure_ascii=False, indent=1), encoding="utf-8")
        self.log("tests", kind, slug(name), "user", f"{len(tests)} test(s)")
        return tests

    def evaluate(self, kind, name, description, body, tests, use_model=True):
        """Score de 0 à 1 : le skill est-il choisi pour ses questions, et la réponse contient-elle les mots attendus ?"""
        if not tests:
            return {"score": None, "details": [], "message": "Aucun test."}
        details, total = [], 0.0
        probe = {"id": "probe", "kind": kind, "name": name, "description": description, "category": "", "origin": "user"}
        index = self.selector._build([probe] + [i for i in self.library.active(kind) if i["name"] != name])
        model = None
        if use_model and self.engine:
            try:
                model, ctx, _, _ = self.engine.resolve("auto")
            except Exception:
                model = None
        for t in tests:
            scores = {i: r[0] for i, r in self.selector._bm25(index, query_words(t["question"])).items()}
            best = max(scores, key=scores.get) if scores else None
            chosen = best == "probe"
            ok_words = None
            if model and t["expect"]:
                block = context_block(None, [{"name": name, "description": description, "body": body}], 8192) if kind == "skill" else \
                    context_block({"name": name, "body": body}, [], 8192)
                answer = self.engine.chat(model, [{"role": "system", "content": "Tu es Atlas. Réponds en français.\n\n" + block},
                                                  {"role": "user", "content": t["question"]}], num_ctx=8192, num_predict=700)
                low = answer.lower()
                ok_words = sum(1 for w in t["expect"] if w.lower() in low) / len(t["expect"])
            part = (0.5 * chosen + 0.5 * ok_words) if ok_words is not None else float(chosen)
            total += part
            details.append({"question": t["question"], "choisi": chosen, "mots": ok_words, "score": round(part, 2)})
        score = round(total / len(tests), 3)
        return {"score": score, "details": details, "model": model or "",
                "message": f"Score {round(score * 100)} %" + ("" if model else " (sélection seulement : aucun modèle local)")}

    # ----- brouillons -----
    def list_drafts(self):
        out = []
        if self.drafts.is_dir():
            for d in sorted(self.drafts.iterdir()):
                f = d / "SKILL.md"
                if d.is_dir() and not d.name.startswith("_") and f.is_file():
                    meta, body = parse(f.read_text(encoding="utf-8"))
                    info = {}
                    try:
                        info = json.loads((d / "draft.json").read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        pass
                    out.append({"kind": "skill", "name": d.name, "description": meta.get("description", ""), "body": body,
                                "tests": self.read_tests("skill", d.name, True), **info})
        return out

    def write_draft(self, data, origin, evaluation=None, hold=False):
        """``evaluation`` : essai déjà fait par l'appelant. ``hold`` : la personne doit accepter, quel que soit le niveau d'autonomie."""
        name, description, body = validate("skill", data.get("name", ""), data.get("description", ""), data.get("body", ""))
        if name in PROTECTED or f"builtin:skill:{name}" in self.library._all():
            name = f"{name}-atlas"
        d = self.drafts / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(render({"name": name, "description": description, "category": "atlas"}, body), encoding="utf-8")
        tests = parse_tests(data.get("tests", []))
        (d / "tests.json").write_text(json.dumps(tests, ensure_ascii=False, indent=1), encoding="utf-8")
        result = evaluation or self.evaluate("skill", name, description, body, tests)
        info = {"origin": origin, "created": int(time.time()), "evaluation": result}
        (d / "draft.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
        self.log("brouillon", "skill", name, "atlas", f"{origin} · {result['message']}")
        level = self.config["level"]
        if not hold and (level == "auto" or level == "semi" and result["score"] is not None and result["score"] >= self.config["min_score"]):
            return {**self.accept(name, by="atlas"), "evaluation": result}
        return {"draft": name, "evaluation": result, "activated": False}

    def accept(self, name, by="user"):
        name = slug(name)
        d = self.drafts / name
        if not (d / "SKILL.md").is_file():
            raise ValueError("Brouillon introuvable.")
        meta, body = parse((d / "SKILL.md").read_text(encoding="utf-8"))
        exists = self._user_file("skill", name).exists()
        version = self._snapshot("skill", name, by, "avant remplacement") if exists else ""
        item = self.library.save({"kind": "skill", "name": name, "description": meta.get("description", ""), "body": body,
                                  "category": "atlas"}, overwrite=True)
        if (d / "tests.json").exists():
            shutil.copy2(d / "tests.json", self._user_file("skill", name).parent / "tests.json")
        shutil.rmtree(d)
        self.library.set_enabled(item["id"], True)
        self._snapshot("skill", name, by, "activation")
        self.log("activation", "skill", name, by, "brouillon activé" + (f", ancienne version {version}" if version else ""), version)
        return {"draft": name, "activated": True, "id": item["id"]}

    def reject(self, name):
        name = slug(name)
        d = self.drafts / name
        if not d.is_dir():
            raise ValueError("Brouillon introuvable.")
        trash = self.versions / "_rejetes" / f"{name}-{int(time.time())}"
        trash.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(d), str(trash))
        self.log("rejet", "skill", name, "user", "brouillon rejeté (conservé dans skills_versions/_rejetes)")
        return {"ok": True}

    # ----- génération par le modèle (en arrière-plan) -----
    def _model(self):
        if not self.engine:
            raise ValueError("Aucun moteur local.")
        model, ctx, _, _ = self.engine.resolve("auto")
        return model, ctx

    def _background(self, label, fn):
        with self.state_lock:
            if self.running:
                raise ValueError("Atlas travaille déjà sur un skill.")
            self.running = label
            self.message = label + "…"

        def run():
            got = self.lock.acquire(timeout=600)
            try:
                if not got:
                    raise ValueError("Le modèle est occupé.")
                result = fn()
                self.message = label + " : " + (("activé" if result.get("activated") else "brouillon à valider") if isinstance(result, dict) and "activated" in result else "terminé")
                if isinstance(result, dict) and result.get("evaluation"):
                    self.message += " · " + result["evaluation"]["message"]
            except Exception as exc:
                self.message = label + " : échec — " + str(exc)[:300]
            finally:
                if got:
                    self.lock.release()
                self.running = None
        threading.Thread(target=run, daemon=True).start()
        return {"started": True}

    def _guidance(self):
        """Direction choisie par l'utilisateur : oriente les skills créés, sans changer le format attendu."""
        text = self.direction() if self.direction else ""
        return "\n\n" + text if text else ""

    def _write_with_model(self, request, origin):
        model, ctx = self._model()
        text = self.engine.chat(model, [{"role": "system", "content": WRITER + self._guidance()}, {"role": "user", "content": request[:12000]}],
                                json_mode=True, num_ctx=min(max(ctx, 4096), 16384), num_predict=2500)
        return self.write_draft(extract_json(text), origin)

    def create_from_request(self, request):
        request = str(request).strip()
        if len(request) < 10:
            raise ValueError("Décris le skill voulu en une phrase au moins.")
        return self._background("Création d'un skill", lambda: self._write_with_model("Compétence demandée par l'utilisateur :\n" + request, "demande"))

    def create_from_chat(self, memory, chat):
        rows = memory.messages(int(chat))[-6:]
        if not rows:
            raise ValueError("Conversation vide.")
        convo = "\n\n".join(f"{r['role']}: {r['content'][:2500]}" for r in rows)
        return self._background("Skill tiré de la conversation", lambda: self._write_with_model(
            "Transforme la méthode utilisée dans cet échange réussi en skill réutilisable :\n" + convo, "conversation"))

    def from_studio(self, report, root):
        """Appelé après un projet du Studio réussi : propose un skill à partir de la méthode employée."""
        if not self.config.get("auto_from_studio"):
            return None
        files = []
        for p in sorted(Path(root).rglob("*"))[:6]:
            if p.is_file():
                files.append(f"--- {p.name}\n{p.read_text(encoding='utf-8', errors='replace')[:2000]}")
        request = (f"Projet réussi (tests passés) en {report.get('runtime')} : {report.get('spec', '')[:1500]}\n"
                   "Fichiers :\n" + "\n".join(files))
        # Exécuté dans le fil du Studio, qui détient déjà le verrou du modèle.
        try:
            return self.write_draft(extract_json(self.engine.chat(self.engine.resolve(local_only(report.get("model")))[0], [
                {"role": "system", "content": WRITER + self._guidance()}, {"role": "user", "content": request}],
                json_mode=True, num_ctx=int(report.get("context") or 8192), num_predict=2000)), "studio")
        except Exception as exc:
            self.log("échec", "skill", "", "atlas", "Studio : " + str(exc)[:200])
            return None

    def improve(self, ident):
        it = self.library.get(ident)
        if it["origin"] != "user":
            raise ValueError("Atlas n'améliore que tes créations (copie d'abord un skill intégré ou importé).")
        if it["kind"] != "skill":
            raise ValueError("L'amélioration automatique concerne les skills.")
        name = Path(self.library._all()[ident]["file"]).parent.name
        return self._background(f"Amélioration de {name}", lambda: self._improve(name, it))

    def _improve(self, name, it):
        tests = self.read_tests("skill", name)
        if not tests:
            raise ValueError("Ajoute d'abord des tests à ce skill.")
        # v0.87.0 : la question mise de côté n'est jamais montrée à l'IA. Elle dit si la fiche a progressé, ou seulement appris ses tests.
        work, exam = variantes.split(tests)
        test = lambda desc, body, rows: self.evaluate("skill", name, desc, body, rows)
        before = test(it["description"], it["body"], work)
        if all(d["score"] >= 1 for d in before["details"]):
            self.log("amélioration", "skill", name, "atlas", "tous les tests passent déjà")
            return {"activated": False, "evaluation": before}
        model, ctx = self._model()
        mark = variantes.mark(tests, model)
        now = self.variants.add(name, it["description"], it["body"], before, mark)
        parent = self.variants.parent(name, mark)
        failed = [d for d in parent["details"] if d["score"] < 1]
        prompt = (f"Skill actuel :\nnom : {name}\ndescription : {parent['description']}\n{parent['body'][:8000]}\n\n"
                  f"Tests échoués :\n{json.dumps(failed, ensure_ascii=False)[:3000]}\nTests complets :\n{json.dumps(work, ensure_ascii=False)[:3000]}")
        try:
            cand = extract_json(self.engine.chat(model, [{"role": "system", "content": IMPROVER}, {"role": "user", "content": prompt}],
                                                 json_mode=True, num_ctx=min(max(ctx, 4096), 16384), num_predict=2500))
            _, desc, body = validate("skill", name, cand.get("description", parent["description"]), cand.get("body", ""))
        finally:
            self.variants.tried(name, parent["id"])         # un essai raté compte aussi : le suivant partira plutôt d'une autre variante
        after = test(desc, body, work)
        made = self.variants.add(name, desc, body, after, mark, parent["id"])
        better = after["score"] is not None and after["score"] >= before["score"] and (after["score"] > before["score"] or self.config["level"] == "auto")
        said = f"{before['message']} → {after['message']}"
        if better and made["id"] != now["id"] and exam:
            old, new = test(it["description"], it["body"], exam), test(desc, body, exam)
            self.variants.graded(name, {now["id"]: old["score"], made["id"]: new["score"]})
            said += f" ; questions mises de côté : {old['message']} → {new['message']}"
            better = new["score"] >= old["score"]
        if better and made["id"] != now["id"]:
            version = self._put(name, it, desc, body, "atlas", "amélioration")
            self.log("amélioration", "skill", name, "atlas", said, version)
            return {"activated": True, "evaluation": after}
        self.log("amélioration refusée", "skill", name, "atlas", said + " : ancienne version gardée, l'essai reste dans les variantes")
        return {"activated": False, "evaluation": after}

    def _put(self, name, it, description, body, by, reason):
        version = self._snapshot("skill", name, by, f"avant {reason}")
        self.library.save({"kind": "skill", "name": name, "description": description, "body": body, "category": it.get("category", "")}, overwrite=True)
        self._snapshot("skill", name, by, reason)
        return version

    def use_variant(self, name, ident):
        """La personne choisit une variante gardée. La version en place reste dans les versions."""
        name, row = slug(name), self.variants.get(slug(name), ident)
        it = self.library.get("user:skill:" + name)
        version = self._put(name, it, row["description"], row["body"], "user", "choix d'une variante")
        self.log("variante choisie", "skill", name, "user", "version précédente gardée", version)
        return {"ok": True}

    def variants_of(self, name):
        it = self.library.get("user:skill:" + slug(name))
        return self.variants.view(slug(name), it["description"], it["body"])

    def _scheduler(self):
        while not self.stop_event.wait(900):
            c = self.config
            if self.halted() or c["level"] != "auto" or self.running or time.time() - c["last_improve"] < c["improve_hours"] * 3600:
                continue
            c["last_improve"] = int(time.time())
            self._save_config()
            for it in self.library.active("skill"):
                if it["origin"] == "user" and self.read_tests("skill", Path(self.library._all()[it["id"]]["file"]).parent.name):
                    try:
                        self.improve(it["id"])
                    except ValueError:
                        pass
                    while self.running and not self.stop_event.is_set():
                        time.sleep(5)

    def close(self):
        self.stop_event.set()
