"""ACEE — Atlas Cognitive Evolution Engine : noyau cognitif original d'ATLAS.

Chaîne de traitement, sans LLM : français → ACL (Language Engine) → raisonnement
(calcul exact, inférence logique sur la mémoire, stratégies de suites) → vérification →
français. Autour : mémoire cognitive, métacognition calibrée, gestionnaire d'autonomie par
compétence, curiosité fondée sur le progrès d'apprentissage, apprentissage par exercices
vérifiables et, si autorisé, professeurs LLM dont les réponses ne sont jamais prises pour vraies.
"""
import json
import random
import re
import time
from fractions import Fraction

from . import acl, consolidation, exercises, language, recipes, technical, circuit_skill, cooperation
from .cogmem import BASE_RULES, CognitiveMemory
from .store import dumps

KIND_DOMAIN = {"calc": "arithmétique", "suite": "suites", "question": "logique", "extremum": "comparaison",
               "pourcentage": "pourcentages", "équation": "équations", "tri": "tri", "comptage": "comptage", "ml_math": "mathématiques IA", "technical": technical.DOMAIN,"recipe":recipes.DOMAIN, "circuit_skill":technical.DOMAIN,"composition":cooperation.DOMAIN}
STATES = ["non acquis", "en apprentissage", "en cours de validation", "compétence assistée",
          "compétence autonome validée", "compétence à réévaluer"]
TRAIN_OK = 0.8
SEALED_OK = 0.95


def normalize_answer(x):
    s = str(x).strip().lower().strip(" .!")
    s = s.replace(",", ".")
    try:
        f = Fraction(s)
        return acl.fmt_num(f)
    except (ValueError, ZeroDivisionError):
        return s


class ACEE:
    def __init__(self, store, teacher=None):
        self.store = store
        self.memory = CognitiveMemory(store)
        self.teacher = teacher        # fonction(question) -> texte ; None si interdit ou absent
        self.strategies = store.get_meta("strategies_suites", {"arithmétique": [0, 0], "géométrique": [0, 0], "fibonacci": [0, 0], "différences": [0, 0]})

    # ---------------------------------------------------------------- raisonnement
    def _strategy_order(self):
        return sorted(self.strategies, key=lambda k: -(self.strategies[k][0] + 1) / (self.strategies[k][1] + 2))

    def solve(self, text, context_only=False, open_world=False, use_memory_rules=True):
        """Résout seul. Retourne {kind, value, text, confidence, acl, route}."""
        t0 = time.time()
        value=cooperation.solve(text)
        if value is not None:
            return {"kind":"composition","acl":None,"route":"symbolique","value":value,"domain":cooperation.DOMAIN,
                    "text":f"Résultat de la chaîne calculée sans LLM : {value}.",
                    "confidence":self.confidence(cooperation.DOMAIN),"duration":time.time()-t0}
        from .ml_math import solve as ml_solve
        known = ml_solve(text)
        if known is not None:
            return {"kind": "ml_math", "acl": None, "route": "symbolique", "value": known,
                    "domain": "mathématiques IA", "text": f"Résultat calculé sans LLM : {known}.",
                    "confidence": self.confidence("mathématiques IA"), "duration": time.time()-t0}
        composed = recipes.solve(text)
        if composed is not None:
            value,unit = composed
            return {"kind":"recipe","acl":None,"route":"symbolique","value":value,"domain":recipes.DOMAIN,"text":f"Procédure calculée sans LLM : {value} {unit}.","confidence":self.confidence(recipes.DOMAIN),"duration":time.time()-t0}
        circuit = circuit_skill.solve(text)
        if circuit is not None:
            value,unit,kind=circuit
            # Fraction exacte, vérifiée par deux méthodes. Ne pas présenter
            # l'idéalisation comme la mesure d'une carte physique.
            return {"kind":"circuit_skill","acl":None,"route":"symbolique","value":value,
                    "domain":technical.DOMAIN,"text":f"Simulation CC idéale, vérifiée par deux calculs : {acl.fmt_num(value)} {unit}.",
                    "confidence":self.confidence(technical.DOMAIN),"duration":time.time()-t0}
        practical = technical.solve(text)
        if practical is not None:
            value, unit = practical
            return {"kind":"technical","acl":None,"route":"symbolique","value":value,"domain":technical.DOMAIN,
                    "text":f"Résultat calculé sans LLM : {value} {unit}.","confidence":self.confidence(technical.DOMAIN),"duration":time.time()-t0}
        parsed = language.parse(text)
        kind, form = parsed["kind"], parsed["acl"]
        out = {"kind": kind, "acl": acl.dumps(form) if form else None, "route": "symbolique", "value": None}
        try:
            if kind == "calc":
                out["value"] = acl.calc(form[1])
            elif kind == "pourcentage":
                out["value"] = acl.calc(form[1])
            elif kind == "équation":
                a, b = form[1], form[2]
                out["value"] = -b / a
            elif kind == "tri":
                out["value"] = ", ".join(acl.fmt_num(x) for x in sorted(form[2:], reverse=form[1] == "décroissant"))
            elif kind == "comptage":
                out["value"] = str(form[2].count(form[1]))
            elif kind == "extremum":
                out["value"] = max(form[1:]) if form[0] == "calc-max" else min(form[1:])
            elif kind == "suite":
                value, strat = acl.next_in_sequence(form[1:], self._strategy_order())
                out["value"], out["strategy"] = value, strat
            elif kind == "question":
                query = form[1]
                facts = [tuple(f) for f in parsed.get("context", [])]
                if not context_only:
                    facts += self.memory.active_facts()
                rules = self.memory.rules() if use_memory_rules else [
                    acl.parse_rule(acl.parse(x)) for x in BASE_RULES]
                closed = not any(acl.is_var(x) for x in query)
                if open_world:
                    # Dans le monde réel, l'absence de preuve n'est pas une preuve du contraire.
                    known, why = acl.infer(facts, rules, max_work=200_000)
                    answers = [(env, f, why.get(f)) for f in sorted(known, key=str)
                               if (env := acl.unify(tuple(query), f, {})) is not None]
                    if closed:
                        rel, subj, obj = query
                        opposite = (rel[4:] if rel.startswith("non-") else "non-"+rel, subj, obj)
                        if opposite in known:
                            out["conflict"] = bool(answers)
                            if answers:
                                answers = []
                            else:
                                out["value"] = "non"
                                out["negative_evidence"] = [language.say_fact(*opposite)]
                        elif answers:
                            out["value"] = "oui"
                    elif answers:
                        # Les assertions contradictoires ne doivent pas devenir une réponse ouverte.
                        answers = [a for a in answers if ((a[1][0][4:] if a[1][0].startswith("non-") else "non-"+a[1][0]), *a[1][1:]) not in known]
                        if answers:
                            out["value"] = language.say_concept(answers[0][1][2])
                else:
                    # Les exercices à contexte fermé conservent leur sémantique historique.
                    answers = acl.ask(query, facts, rules)
                    if closed:
                        out["value"] = "oui" if answers else "non"
                    elif answers:
                        out["value"] = language.say_concept(answers[0][1][2])
                out.update(answers=answers, closed=closed)
            elif kind in ("fait", "règle"):
                out["value"] = "noté"
        except acl.ACLError as exc:
            out["error"] = str(exc)
        out["text"] = language.generate(out) if out["value"] is not None or kind == "question" else language.generate({"kind": "inconnu"})
        if open_world and kind == "question" and out["value"] is not None:
            prefix = "D’après les faits et règles disponibles (non vérifiés indépendamment) : " if not context_only else "D’après le contexte fourni : "
            out["text"] = prefix + out["text"]
        domain = KIND_DOMAIN.get(kind)
        out["domain"] = domain
        out["confidence"] = self.confidence(domain) if out["value"] is not None and domain else 0.0
        out["duration"] = time.time() - t0
        return out

    # ---------------------------------------------------------------- métacognition
    def confidence(self, domain, level=None):
        sql = "SELECT SUM(correct) s, COUNT(*) n FROM (SELECT correct FROM attempts WHERE domain=? AND route='symbolique' ORDER BY id DESC LIMIT 200)"
        r = self.store.one(sql, (domain,)) or {}
        s, n = r.get("s") or 0, r.get("n") or 0
        return round((s + 1) / (n + 2), 3)   # moyenne a posteriori Beta(1,1)

    def calibration(self, domain):
        rows = self.store.rows("SELECT confidence, correct FROM attempts WHERE domain=? AND route='symbolique' ORDER BY id DESC LIMIT 500", (domain,))
        if not rows:
            return None
        brier = sum((r["confidence"] - r["correct"]) ** 2 for r in rows) / len(rows)
        return {"brier": round(brier, 4), "n": len(rows), "taux_réel": round(sum(r["correct"] for r in rows) / len(rows), 3),
                "confiance_moyenne": round(sum(r["confidence"] for r in rows) / len(rows), 3)}

    def metacognition(self):
        out = []
        for d in exercises.DOMAINS:
            comp = self.competence(d)
            errs = self.store.rows("SELECT difficulty, COUNT(*) n FROM attempts WHERE domain=? AND correct=0 GROUP BY difficulty ORDER BY n DESC LIMIT 3", (d,))
            out.append({"domaine": d, "état": comp["state"], "niveau": comp["level"], "confiance": self.confidence(d),
                        "calibration": self.calibration(d), "erreurs_récurrentes_par_niveau": errs,
                        "sait": comp["state"] == "compétence autonome validée",
                        "besoin_réseau_spécialisé": bool(errs) and comp["state"] in ("en apprentissage", "compétence à réévaluer")})
        unknown = self.store.one("SELECT COUNT(*) n FROM observations WHERE analysis LIKE '%\"kind\":\"inconnu\"%'") or {}
        return {"domaines": out, "demandes_non_comprises": unknown.get("n", 0)}

    # ---------------------------------------------------------------- compétences et autonomie
    def competence(self, domain):
        r = self.store.one("SELECT * FROM competences WHERE domain=?", (domain,))
        if not r:
            return {"domain": domain, "state": "non acquis", "level": 1, "history": []}
        r["history"] = json.loads(r["history"])
        return r

    def _set_competence(self, domain, state, level, note):
        cur = self.competence(domain)
        hist = (cur["history"] + [{"ts": time.time(), "state": state, "level": level, "note": note}])[-200:]
        self.store.execute("""INSERT INTO competences(domain,state,level,updated,history) VALUES(?,?,?,?,?)
            ON CONFLICT(domain) DO UPDATE SET state=excluded.state, level=excluded.level, updated=excluded.updated, history=excluded.history""",
                           (domain, state, level, time.time(), dumps(hist)))
        if state != cur["state"] or level != cur["level"]:
            self.store.log("acee", f"Compétence {domain} : {state} (niveau {level}). {note}")

    def _record(self, ex, split, correct, confidence, route, teacher, duration):
        self.store.execute("INSERT INTO attempts(ts,domain,difficulty,split,correct,confidence,route,teacher,duration) VALUES(?,?,?,?,?,?,?,?,?)",
                           (time.time(), ex["domain"], ex["level"], split, int(correct), confidence, route, int(teacher), duration))

    def train_accuracy(self, domain, level, n=50):
        r = self.store.one("SELECT SUM(correct) s, COUNT(*) n FROM (SELECT correct FROM attempts WHERE domain=? AND difficulty=? AND split='train' AND route='symbolique' ORDER BY id DESC LIMIT ?)",
                           (domain, level, n)) or {}
        return (r.get("s") or 0) / r["n"] if r.get("n") else None, r.get("n") or 0

    # ---------------------------------------------------------------- apprentissage
    def study(self, domain, level=None, n=20, teacher_allowed=False, rng=None, preserve_progress=False):
        """Séance d'étude : exercices d'entraînement vérifiables, mémoire des erreurs, stratégies."""
        comp = self.competence(domain)
        level = level or comp["level"]
        items = exercises.training(domain, level, n, rng)
        n = len(items)
        ok = 0
        teacher_ok = teacher_n = 0
        for ex in items:
            r = self.solve(ex["question"], context_only=(domain == "logique"), use_memory_rules=(domain != "logique"))
            good = r["value"] is not None and normalize_answer(acl.fmt_num(r["value"]) if isinstance(r["value"], Fraction) else r["value"]) == normalize_answer(ex["answer"])
            ok += good
            self._record(ex, "train", good, r["confidence"], "symbolique", False, r["duration"])
            if r.get("strategy"):
                st = self.strategies.setdefault(r["strategy"], [0, 0])
                st[0] += int(good)
                st[1] += 1
            # Professeur : seulement si ACEE a échoué, et sa réponse est VÉRIFIÉE, jamais crue.
            if not good and teacher_allowed and self.teacher:
                t0 = time.time()
                try:
                    said = self.teacher(ex["question"] + " Réponds uniquement par la réponse.")
                except Exception as exc:
                    self.store.log("acee", f"Professeur indisponible : {exc}", "alerte")
                    self.teacher = None
                    continue
                nums = re.findall(r"-?\d+(?:[.,]\d+)?|\boui\b|\bnon\b", said.lower())
                tgood = bool(nums) and normalize_answer(nums[-1]) == normalize_answer(ex["answer"])
                teacher_n += 1
                teacher_ok += tgood
                self._record(ex, "train", tgood, 0.5, "professeur", True, time.time() - t0)
        self.store.set_meta("strategies_suites", self.strategies)
        acc, _ = self.train_accuracy(domain, level)
        state = comp["state"]
        if preserve_progress:
            return {"domain": domain, "level": level, "n": n, "correct": ok, "teacher_asked": teacher_n, "teacher_correct": teacher_ok}
        if state in ("non acquis",) or (state == "en apprentissage" and acc is not None and acc < TRAIN_OK):
            self._set_competence(domain, "en apprentissage", level, f"Entraînement : {ok}/{n} justes.")
        if acc is not None and acc >= TRAIN_OK and state in ("non acquis", "en apprentissage"):
            self._set_competence(domain, "en cours de validation", level, f"Réussite d'entraînement {acc:.0%} : validation sur jeu scellé à faire.")
        return {"domain": domain, "level": level, "n": n, "correct": ok, "teacher_asked": teacher_n, "teacher_correct": teacher_ok}

    def evaluate(self, domain, with_teacher=False):
        """Évaluation sur le jeu de test scellé du niveau courant. Sans professeur sauf demande explicite."""
        comp = self.competence(domain)
        level = comp["level"]
        items, _, seal = exercises.sealed(domain, level)
        ok = 0
        for ex in items:
            r = self.solve(ex["question"], context_only=(domain == "logique"), use_memory_rules=(domain != "logique"))
            v = r["value"]
            good = v is not None and normalize_answer(acl.fmt_num(v) if isinstance(v, Fraction) else v) == normalize_answer(ex["answer"])
            ok += good
            self._record(ex, "sealed", good, r["confidence"], "symbolique", False, r["duration"])
        acc = ok / len(items)
        self.store.log("acee", "Examen autonome terminé", evaluation={"domain":domain,"level":level,"correct":ok,"total":len(items),"seal":seal})
        prev = comp["state"]
        if acc >= SEALED_OK:
            self._set_competence(domain, "compétence autonome validée", level, f"Jeu scellé {ok}/{len(items)} sans professeur (empreinte {seal[:12]}).")
            if level < exercises.max_level(domain):
                # Programme évolutif : la difficulté monte, la compétence du niveau suivant est à acquérir.
                self._set_competence(domain, "en apprentissage", level + 1, f"Niveau {level} validé : passage au niveau {level + 1}.")
        elif prev == "compétence autonome validée":
            self._set_competence(domain, "compétence à réévaluer", level, f"Régression : {ok}/{len(items)} sur le jeu scellé.")
        elif acc >= TRAIN_OK:
            self._set_competence(domain, "compétence assistée", level, f"Jeu scellé {ok}/{len(items)} : assistance encore utile.")
        else:
            self._set_competence(domain, "en apprentissage", level, f"Jeu scellé {ok}/{len(items)} : insuffisant.")
        return {"domain": domain, "level": level, "correct": ok, "total": len(items), "accuracy": acc, "seal": seal}

    # ---------------------------------------------------------------- observation du quotidien
    def observe(self, obs_id):
        obs = self.store.one("SELECT * FROM observations WHERE id=?", (obs_id,))
        if not obs:
            return None
        self.memory.working = [obs["question"]]
        parsed = {"kind":"circuit_skill","acl":None} if circuit_skill.solve(obs["question"]) is not None else {"kind":"recipe","acl":None} if recipes.solve(obs["question"]) is not None else {"kind":"technical","acl":None} if technical.solve(obs["question"]) is not None else language.parse(obs["question"])
        kind = parsed["kind"]
        from . import curriculum
        analysis = {"kind": kind, "acl": acl.dumps(parsed["acl"]) if parsed["acl"] else None,
                    "matières_neuronales": curriculum.topics(obs["question"])}
        if parsed["acl"]:
            self.memory.touch_concepts(list(acl.words(parsed["acl"])), f"conversation {obs['chat']}")
        if kind == "fait":
            _, rel, s, o = parsed["acl"]
            analysis["fait"] = self.memory.add_fact(rel, s, o, 0.6, f"affirmation utilisateur (conversation {obs['chat']})")
        elif kind == "règle":
            analysis["règle"] = self.memory.add_rule(parsed["acl"], f"affirmation utilisateur (conversation {obs['chat']})", 0.6)
        elif kind in KIND_DOMAIN:
            r = self.solve(obs["question"])
            analysis["acee"] = {"value": None if r["value"] is None else (acl.fmt_num(r["value"]) if isinstance(r["value"], Fraction) else str(r["value"])),
                                "confidence": r["confidence"]}
            if not obs["answer"]:
                pass                     # réponse sur une image : elle n'est pas observée
            elif analysis["acee"]["value"] is not None and kind == "tri":
                nums = re.findall(r"-?\d+(?:[.,]\d+)?", obs["answer"])
                analysis["comparaison"] = "accord" if analysis["acee"]["value"] in ", ".join(nums) else "désaccord"
            elif analysis["acee"]["value"] is not None:
                found = [normalize_answer(x) for x in re.findall(r"-?\d+(?:[.,]\d+)?|\boui\b|\bnon\b", obs["answer"].lower())]
                analysis["comparaison"] = "accord" if normalize_answer(analysis["acee"]["value"]) in found else "désaccord"
                if analysis["comparaison"] == "désaccord":
                    self.store.log("acee", f"Désaccord avec l'assistant sur « {obs['question'][:80]} » : ACEE trouve {analysis['acee']['value']}.", "alerte")
            domain = KIND_DOMAIN[kind]
            analysis["domain"] = domain
            self.store.enqueue("acee.study", {"domain": domain, "reason": "besoin observé dans tes conversations"}, priority=60)
        self.store.execute("UPDATE observations SET state='analysée', analysis=? WHERE id=?", (dumps(analysis), obs_id))
        self.memory.working = []
        return analysis

    # ---------------------------------------------------------------- curiosité
    def curiosity(self):
        """Priorise les sujets : lacunes, progrès d'apprentissage, besoins observés, contradictions."""
        week = time.time() - 7 * 86400
        needs = {r["d"]: r["n"] for r in self.store.rows(
            "SELECT json_extract(analysis,'$.domain') d, COUNT(*) n FROM observations WHERE ts>? AND analysis IS NOT NULL GROUP BY d", (week,)) if r["d"]}
        from . import curriculum
        web_needs = curriculum.web_acee(self.store)
        for domain,n in web_needs.items():
            needs[domain] = needs.get(domain,0) + n
        top_need = max(needs.values()) if needs else 1
        out = []
        for d in exercises.DOMAINS:
            comp = self.competence(d)
            rows = self.store.rows("SELECT correct FROM attempts WHERE domain=? AND difficulty=? AND split='train' AND route='symbolique' ORDER BY id DESC LIMIT 40",
                                   (d, comp["level"]))
            if not rows:
                gap, progress = 1.0, 0.5
            else:
                recent = rows[:20]
                older = rows[20:] or rows
                acc_r = sum(r["correct"] for r in recent) / len(recent)
                acc_o = sum(r["correct"] for r in older) / len(older)
                gap, progress = 1 - acc_r, abs(acc_r - acc_o)
            mastered = comp["state"] == "compétence autonome validée" and comp["level"] >= exercises.max_level(d)
            need = needs.get(d, 0) / top_need
            score = 0 if mastered else 0.4 * gap + 0.4 * progress + 0.2 * need + (0.3 if comp["state"] in ("en cours de validation", "compétence à réévaluer") else 0)
            out.append({"domaine": d, "priorité": round(score, 3), "lacune": round(gap, 3), "progrès": round(progress, 3),
                        "besoin": round(need, 3), "fiches_web": web_needs.get(d,0), "état": comp["state"], "niveau": comp["level"]})
        contested = (self.store.one("SELECT COUNT(*) n FROM facts WHERE status='contesté'") or {}).get("n", 0)
        return {"sujets": sorted(out, key=lambda x: -x["priorité"]), "contradictions_à_résoudre": contested}

    def next_study(self):
        older = consolidation.due(self.store)
        if older:
            return {"domain":older["domain"],"action":"evaluate","level":older["level"]}
        # Révision des compétences déjà validées ; une perte constatée repasse dans
        # le parcours de validation. Pas de nouveau score mélangeant les niveaux.
        review = self.store.one("SELECT domain FROM competences WHERE state='compétence autonome validée' AND updated<? ORDER BY updated LIMIT 1", (time.time()-7*86400,))
        if review and review["domain"] in exercises.DOMAINS:
            return {"domain":review["domain"],"action":"evaluate"}
        c = self.curiosity()["sujets"]
        best = c[0] if c and c[0]["priorité"] > 0 else None
        if not best:
            return None
        action = "evaluate" if best["état"] in ("en cours de validation", "compétence à réévaluer") else "study"
        return {"domain": best["domaine"], "action": action}

    # ---------------------------------------------------------------- réponse dans le chat
    def answer_for_chat(self, text, only_validated=True, allow_memory=True):
        r = self.solve(text, context_only=not allow_memory, open_world=True, use_memory_rules=allow_memory)
        if r["value"] is None or r["kind"] in ("fait", "règle", "inconnu"):
            return None if only_validated else r
        if only_validated and (self.competence(r["domain"])["state"] != "compétence autonome validée" or consolidation.regressions(self.store,r["domain"])):
            return None
        return r

    def independence(self):
        rows = self.store.rows("""SELECT domain, route, teacher, SUM(correct) s, COUNT(*) n FROM attempts GROUP BY domain, route, teacher""")
        calls = self.store.rows("SELECT mode, allowed, COUNT(*) n FROM llm_calls GROUP BY mode, allowed")
        return {"par_route": rows, "appels_llm": calls}
