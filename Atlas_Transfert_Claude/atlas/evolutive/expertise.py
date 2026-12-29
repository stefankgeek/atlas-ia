"""Experts neuronaux : calculs effectués en arrière-plan par Guardian, puis vérifiés exactement.

Une réponse est publiée uniquement si le vrai réseau actif a produit la sortie attendue.
Aucun texte de conversation n'entre dans ce cache. Un cache n'est ni un entraînement ni
un nouvel examen ; les jeux scellés restent séparés de l'entraînement. Pas de calcul
PyTorch supplémentaire dans le serveur du chat. Si rien n'est vérifié, la voie habituelle
reste disponible.
"""
import json
import re
import time
from pathlib import Path

from . import eteint, tasks_data

MIN_SCORE = .90
MODES = {"hybride", "autonomie", "strict", "évolution"}
ROUTABLE = {"addition", "parité", "inversion", "parenthèses", "hexadécimal", "ohm"}


def enabled(store):
    state = store.get_meta("evo_state", {}) or {}
    return state.get("active") and state.get("expert_chat") and state.get("mode") in MODES


def fingerprint(net):
    try:
        # Un modèle restauré/remplacé sous le même chemin invalide le précalcul.
        if not net["path"]:
            return None
        stat = (Path(net["path"]) / "model.pt").stat()
        return f"{stat.st_size}:{stat.st_mtime_ns}"
    except OSError:
        return None


def eligible(store, net):
    return (net["domain"] in ROUTABLE and net["state"] == "actif"
            and not any(eteint.off(store, k + net["domain"]) for k in ("réseau:", "exercice:"))
            and (json.loads(net["metrics"] or "{}").get("test_scellé") or 0) >= MIN_SCORE
            and fingerprint(net) is not None)


def next_publication(store):
    if not enabled(store):
        return None
    for net in store.rows("SELECT * FROM networks WHERE state='actif' ORDER BY id"):
        if not eligible(store, net):
            continue
        row = store.one("SELECT * FROM expert_publications WHERE network=?", (net["id"],))
        if not row or row["fingerprint"] != fingerprint(net) or store.one("SELECT COUNT(*) n FROM expert_answers WHERE network=?",(net["id"],))["n"] != row["correct"]:
            failures = store.rows("SELECT payload FROM tasks WHERE kind='atlas.expert' AND state='failed' AND updated>? ORDER BY id DESC LIMIT 100", (time.time()-3600,))
            if any(json.loads(r["payload"]).get("network") == net["id"] for r in failures):
                continue
            return net["id"]
    return None


def encode(s, length):
    return s.encode("ascii").ljust(length, b" ")


def request(text):
    """Grammaire étroite ; pas de détection par mots-clés ni de réponse aux demandes ambiguës."""
    s = str(text).strip().lower().rstrip(" ?!").strip()
    if m := re.fullmatch(r"(?:calcule |combien font )?([0-9]{1,2})\s*\+\s*([0-9]{1,2})", s):
        a,b = map(int,m.groups())
        return "addition", encode(f"{a}+{b}=",8), f"{a+b:03d}", f"{a} + {b} = {a+b}."
    if m := re.fullmatch(r"parité de ([01]{12})",s):
        bits = m[1]
        p = bits.count("1") % 2
        return "parité", bits.encode(), str(p), f"La parité est {'impaire' if p else 'paire'}."
    if m := re.fullmatch(r"inverse (?:les chiffres de |la suite )([0-9]{5})",s):
        return "inversion", m[1].encode(), m[1][::-1], f"La suite inversée est {m[1][::-1]}."
    if m := re.fullmatch(r"convertis 0x([0-9a-f]{1,3}) en décimal",s):
        value = int(m[1],16)
        return "hexadécimal", f"0x{value:03X}".encode(), f"{value:04d}", f"0x{value:X} = {value} en décimal."
    if m := re.fullmatch(r"vérifie les parenthèses\s*:\s*([()\[\]{}]{4,8})",s):
        x = m[1]
        if len(x) not in (4,6,8):
            return None
        stack, pairs = [], {"(":")","[":"]","{":"}"}
        ok = True
        for c in x:
            if c in pairs:
                stack.append(pairs[c])
            elif not stack or stack.pop() != c:
                ok = False
                break
        good = ok and not stack
        return "parenthèses", encode(x,8), str(int(good)), "Les parenthèses sont correctement imbriquées." if good else "Les parenthèses ne sont pas correctement imbriquées."
    if m := re.fullmatch(r"calcule la tension pour ([0-9]{1,3}) ohms? et ([0-9]{1,2}) a",s):
        r,i = map(int,m.groups())
        if 1 <= r <= 199 and 1 <= i <= 30:
            return "ohm", encode(f"{r}R{i}A",8), f"{r*i:04d}", f"Calcul théorique : U = R × I = {r} × {i} = {r*i} V."
    return None


def publish(store, nid, predict, stop=lambda: False, samples=lambda: {}, expected_fingerprint=None):
    """predict(batch) renvoie les chiffres prédits par le réseau. Transaction atomique."""
    net = store.one("SELECT * FROM networks WHERE id=?", (nid,))
    if not net or not eligible(store, net) or not enabled(store):
        return {"non_applicable": "réseau non éligible ou experts désactivés"}
    fp = fingerprint(net)
    if not fp or (expected_fingerprint is not None and fp != expected_fingerprint):
        return {"non_applicable":"fichier du réseau modifié"}
    task = tasks_data.get(net["domain"])
    rows = [r for part in ("train", "valid", "sealed") for r in task[part]]
    good, n, start = [], 0, time.monotonic()
    for i in range(0,len(rows),128):
        if stop() or not enabled(store):
            raise InterruptedError("Précalcul interrompu.")
        batch = rows[i:i+128]
        predictions = predict([x for x,_ in batch])
        if len(predictions) != len(batch):
            raise ValueError("Nombre de prédictions incorrect.")
        for (x,y), pred in zip(batch,predictions):
            n += 1
            if list(pred) == list(y):
                good.append((nid,bytes(x),"".join(map(str,pred))))
    seconds = time.monotonic()-start
    # Revalider après le calcul : la version peut avoir changé pendant le travail.
    if stop() or not enabled(store) or fingerprint(net) != fp:
        return {"non_applicable": "précalcul invalide ou interrompu"}
    with store.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT state FROM networks WHERE id=?", (nid,)).fetchone()
        marked = c.execute("SELECT value FROM meta WHERE key='éteints'").fetchone()
        state = c.execute("SELECT value FROM meta WHERE key='evo_state'").fetchone()
        marks = json.loads(marked[0]) if marked else {}
        st = json.loads(state[0]) if state else {}
        if not row or row[0] != "actif" or any(k+net["domain"] in marks for k in ("réseau:","exercice:")) or not (st.get("active") and st.get("expert_chat") and st.get("mode") in MODES):
            c.execute("ROLLBACK")
            return {"non_applicable": "réseau désactivé ou remplacé"}
        c.execute("DELETE FROM expert_answers WHERE network IN (SELECT id FROM networks WHERE domain=?)", (net["domain"],))
        c.executemany("INSERT INTO expert_answers(network,input,digits) VALUES(?,?,?)",good)
        c.execute("INSERT OR REPLACE INTO expert_publications(network,fingerprint,tested,correct,seconds,created) VALUES(?,?,?,?,?,?)",(nid,fp,n,len(good),seconds,time.time()))
        c.execute("DELETE FROM expert_layer_samples WHERE network=?",(nid,))
        for layer, sample in samples().items():
            c.execute("INSERT INTO expert_layer_samples(network,layer,seen,total,examples) VALUES(?,?,?,?,?)",(nid,layer,sample["seen"],sample["total"],sample["examples"]))
        c.execute("COMMIT")
    return {"réseau":nid,"calculs":n,"corrects":len(good),"durée_s":seconds}


def prepare(store, dnge, nid):
    import torch
    net = store.one("SELECT * FROM networks WHERE id=?",(nid,))
    if not net or not eligible(store,net) or not enabled(store):
        return {"non_applicable":"réseau non éligible"}
    fp = fingerprint(net)
    model, spec, _ = dnge.load(nid)
    model.eval()
    traces, hooks = {}, []
    # Un seul lot, constitué de questions publiques générées, non pas du chat.
    # Une unité non nulle sur ce lot n'est PAS une preuve de son utilité.
    def track(layer, module, width, op):
        def hook(_, inputs, output):
            if output.ndim not in (2,3) or output.shape[1] != width:
                return
            nonzero = output.detach().abs() > 1e-6
            count = int(nonzero.any(dim=(0,2) if output.ndim==3 else 0).sum().item())
            r = traces.setdefault(layer,{"seen":0,"total":0,"examples":output.shape[0]})
            r["seen"] += count
            r["total"] += width
        hooks.append(module.register_forward_hook(hook))
    def walk(layers, body, top=None):
        for j,L in enumerate(layers):
            at = j if top is None else top
            if L["op"] == "résiduel":
                walk(L["corps"],body[j].body,at)
            elif L["op"] in ("dense","gru","conv1d"):
                track(at,body[j],L["dim"],L["op"])
    walk(spec["couches"],model.body)
    def predict(xs):
        try:
            with torch.no_grad():
                return model(torch.tensor(xs,dtype=torch.long)).argmax(-1).tolist()
        finally:
            while hooks:
                hooks.pop().remove()
    try:
        return publish(store,nid,predict,dnge.stop_check,lambda:traces,fp)
    finally:
        while hooks:
            hooks.pop().remove()


def answer(store, text, record=True):
    """N'utilise qu'un résultat réellement produit et contrôlé, avec nouvelle vérification exacte."""
    parsed = request(text)
    if not parsed or not enabled(store):
        return None
    domain, key, expected, response = parsed
    net = store.one("SELECT * FROM networks WHERE domain=? AND state='actif' ORDER BY id DESC LIMIT 1",(domain,))
    if not net or not eligible(store, net):
        return None
    with store.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        pub = c.execute("SELECT fingerprint FROM expert_publications WHERE network=?",(net["id"],)).fetchone()
        row = c.execute("SELECT digits FROM expert_answers WHERE network=? AND input=?",(net["id"],key)).fetchone()
        current = c.execute("SELECT state FROM networks WHERE id=?",(net["id"],)).fetchone()
        state = c.execute("SELECT value FROM meta WHERE key='evo_state'").fetchone()
        marked = c.execute("SELECT value FROM meta WHERE key='éteints'").fetchone()
        st = json.loads(state[0]) if state else {}
        marks = json.loads(marked[0]) if marked else {}
        if not current or current[0] != "actif" or any(k+domain in marks for k in ("réseau:","exercice:")) or not (st.get("active") and st.get("expert_chat") and st.get("mode") in MODES):
            c.execute("ROLLBACK")
            return None
        good = bool(pub and pub[0] == fingerprint(net) and row and row[0] == expected)
        if record:
            c.execute("""INSERT INTO expert_usage(network,consulted,used,last_used) VALUES(?,1,?,?)
                ON CONFLICT(network) DO UPDATE SET consulted=consulted+1,used=used+excluded.used,
                last_used=CASE WHEN excluded.used=1 THEN excluded.last_used ELSE last_used END""",
                (net["id"],int(good),time.time() if good else None))
        c.execute("COMMIT")
    if good:
        if record:
            from ..neural_live import paquets
            paquets.emit("ROUTE", "s:moteur", f"dnge:{net['id']}", "Résultat neuronal précalculé et vérifié")
        return response, {"expert_neuronal": {"network":net["id"],"domain":domain,"method":"précalcul vérifié"}, "model":"Expert neuronal Atlas", "llm":False}
    return None


def stats(store):
    rows = store.rows("""SELECT n.id,n.domain,n.state,n.path,n.metrics,p.fingerprint,p.tested,p.correct,p.seconds,p.created,
          COALESCE(u.consulted,0) consulted,COALESCE(u.used,0) used,u.last_used
          FROM networks n LEFT JOIN expert_publications p ON p.network=n.id LEFT JOIN expert_usage u ON u.network=n.id
          WHERE n.state='actif' OR u.network IS NOT NULL""")
    marks = eteint.marks(store)
    for r in rows:
        r["ready"] = bool(r["state"]=="actif" and r["domain"] in ROUTABLE and
                         r["correct"] and r["fingerprint"]==fingerprint(r) and
                         not any(k+r["domain"] in marks for k in ("réseau:","exercice:")) and
                         (json.loads(r["metrics"] or "{}").get("test_scellé") or 0)>=MIN_SCORE and
                         store.one("SELECT COUNT(*) n FROM expert_answers WHERE network=?",(r["id"],))["n"]==r["correct"])
        for k in ("path","metrics","fingerprint"):
            r.pop(k,None)
    return {r["id"]:r for r in rows}
