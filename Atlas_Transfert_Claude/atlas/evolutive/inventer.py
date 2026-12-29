"""Atlas s'invente des exercices (v0.63.0), pour progresser sans attendre une mise à jour.

Quand un réseau maîtrise ses exercices, Atlas en fabrique de nouveaux : la même matière en plus difficile, ou une matière jamais
travaillée. La réponse vient toujours d'un calcul, jamais d'une IA : Atlas ne peut donc pas apprendre ses propres erreurs.
"""
import json
import random

from . import curriculum, eteint, recipes, tasks_data

MATTERS = {"calcul": "Calcul", "code": "Code", "electronique": "Électronique", "texte": "Texte", "bases": "Nombres de l'informatique", "led": "Résistances de LED", "puissance": "Puissance électrique",
           "regulateur": "Dissipation des régulateurs linéaires", "diviseur": "Diviseurs de tension", "unites": "Conversions d'unités", "logiquenum": "Logique numérique",
           "proportions": "Proportionnalité", "decalages": "Décalages binaires", "energie": "Énergie électrique", "series": "Résistances en série", "scalaire": "Produit scalaire de vecteurs", "activation": "Activation ReLU", "perte": "Somme des erreurs quadratiques", "evaluation": "Évaluation de classification"}
OPEN = 3                # exercices pas encore maîtrisés en même temps : au-delà, Atlas travaille ceux qu'il a
MASTERED, SIZE = 0.9, 6000


def _calcul(rng, n):
    a, b, c = rng.randint(1, 20 * n), rng.randint(1, 10 * n), rng.randint(1, 5 * n)
    return rng.choice(((f"{a + b}-{b}", a), (f"{a}+{b}-{min(a, c)}", a + b - min(a, c)), (f"{a}%{b}", a % b), (f"max({a},{b})", max(a, b))))


def _code(rng, n):
    a, b, c = rng.randint(1, 9 * n), rng.randint(1, 9), rng.randint(1, 9 * n)
    items = [rng.randint(0, 9) for _ in range(3 + n)]
    i = rng.randrange(len(items))
    text = "[" + "".join(map(str, items)) + "]"
    return rng.choice(((f"x={a};x+={c}", a + c), (f"{text}[{i}]", items[i]), (f"len{text[:1 + b % 3 + 1 + n]}]", len(text[1:1 + b % 3 + 1 + n])), (f"{a}if{a}>{c}else{c}", max(a, c))))


def _electronique(rng, n):
    u, led = rng.choice((5, 9, 12, 24)), rng.choice((2, 3))
    i, r1, r2 = rng.randint(1, 10 * n), rng.randint(1, 40 * n), rng.randint(1, 40 * n)
    return rng.choice(((f"{u}V{led}V{i}mA", round((u - led) * 1000 / i)), (f"{r1}+{r2}ohm", r1 + r2), (f"{u}V{i}A=W", u * i)))


def _texte(rng, n):
    size = 3 + n
    s = "".join(rng.choice("0123456789") for _ in range(size))
    return rng.choice((("tri" + s, "".join(sorted(s))), ("inv" + s, s[::-1]), ("dbl" + s, "".join(str(int(c) * 2 % 10) for c in s))))


def _bases(rng, n):
    v = rng.randrange(1 << (6 + n))
    return rng.choice(((f"0b{v:b}", v), (f"0o{v:o}", v), (f"0x{v:X}", v)))


# Nouvelles familles v0.65 : les anciennes fabriques et leurs examens restent intacts.
# Uniquement des opérations exactes, avec unités dans la question.
def _led(rng,n):
    vf, delta, i = rng.randint(1,5*n),rng.randint(1,40*n),rng.choice((1,2,4,5,8,10,20,25,40,50,100))
    return f"LED:{vf+delta}V{vf}V{i}mA",delta*1000//i


def _puissance(rng,n):
    u,i = rng.randint(1,40*n),rng.randint(1,300*n)
    return f"P:{u}V{i}mA",u*i  # milliwatts


def _regulateur(rng,n):
    v,delta,i = rng.randint(1,20*n),rng.randint(1,20*n),rng.randint(1,300*n)
    return f"LDO:{v+delta}V{v}V{i}mA",delta*i  # milliwatts, courant propre négligé


def _diviseur(rng,n):
    r1,r2,k = rng.randint(1,40*n),rng.randint(1,40*n),rng.randint(1,100*n)
    return f"DIV:{(r1+r2)*k}mV{r1}R{r2}R",r2*k  # millivolts, à vide


def _unites(rng,n):
    v,m = rng.randint(1,9000*n),rng.choice(("mA>uA","mV>uV","kR>R"))
    return f"{v}{m}",v*1000


def _logiquenum(rng,n):
    a,b = rng.randrange(1 << min(16, 5+n)),rng.randrange(1 << min(16, 5+n))
    op = rng.choice(("AND","OR","XOR"))
    return f"{a}{op}{b}", {"AND":a&b,"OR":a|b,"XOR":a^b}[op]

def _proportions(rng, n):
    a, b, k = rng.randint(1, 100*n), rng.randint(1, 100*n), rng.randint(1, 20*n)
    return f"PROP:{a}:{b}={a*k}:?", b*k


def _decalages(rng, n):
    a, k = rng.randrange(1 << min(16, 5+n)), rng.randint(1, 8)
    left = rng.choice((True, False))
    return f"{a}{'<<' if left else '>>'}{k}", a << k if left else a >> k


def _energie(rng, n):
    p, t = rng.randint(1, 300*n), rng.randint(1, 100*n)
    return f"E:{p}W{t}s", p*t  # joules


def _series(rng, n):
    a, b, c = (rng.randint(1, 200*n) for _ in range(3))
    return f"SER:{a}R+{b}R+{c}R", a+b+c


def _scalaire(rng,n):
    a,b,c,d = (rng.randint(0,50*n) for _ in range(4))
    return f"DOT:{a},{b};{c},{d}", a*c+b*d


def _activation(rng,n):
    # Préactivation d'une couche affine : variations de signes avec une cible non négative.
    a,b,c = (rng.randint(-30*n,30*n) for _ in range(3))
    return f"RELU:{a}*{b}+({c})", max(0,a*b+c)


def _perte(rng,n):
    a,b,c,d = (rng.randint(0,50*n) for _ in range(4))
    return f"SSE:{a},{b};{c},{d}", (a-c)**2+(b-d)**2


def _evaluation(rng,n):
    a,b,c,d = (rng.randint(0,50*n) for _ in range(4))
    return f"OK:VP{a}VN{b}FP{c}FN{d}", a+b

# 0.66 : savoir-faire de dimensionnement et calculs techniques, cibles entières.
def _transfert(rng,n):
    t,v = rng.randint(1,100*n),rng.randint(1,100*n)
    return f"TRANS:{t*v}Mo/{v}Mo/s", t

def _stockage(rng,n):
    a,b = rng.randint(1,100*n),rng.randint(1,100*n)
    return f"STOCK:{a}*{b}Mo", a*b

def _tension(rng,n):
    r,i = rng.randint(1,100*n),rng.randint(1,100*n)
    return f"U:{r}R{i}mA=mV", r*i

def _parallele(rng,n):
    # Construire deux résistances dont le parallèle est entier. Même
    # générateur et mêmes labels sur tous les appareils (aucune cible LLM).
    a,b=(rng.randint(1,min(100,40+5*(n-1))) for _ in range(2))
    k=rng.randint(1,min(100,100000//((a+b)*max(a,b))))
    r1,r2=(a+b)*a*k,(a+b)*b*k
    return f"PAR:{r1}R|{r2}R",a*b*k

MATTERS.update({"transfert":"Durée de transfert réseau", "stockage":"Dimensionnement du stockage", "tension":"Tension électrique (loi d'Ohm)", "parallele":"Résistances en parallèle"})


MAKERS = {"calcul": _calcul, "code": _code, "electronique": _electronique, "texte": _texte, "bases": _bases, "led": _led, "puissance": _puissance, "regulateur": _regulateur, "diviseur": _diviseur, "unites": _unites, "logiquenum": _logiquenum, "proportions": _proportions, "decalages": _decalages, "energie": _energie, "series": _series, "scalaire": _scalaire, "activation": _activation, "perte": _perte, "evaluation": _evaluation}

MAKERS.update({"transfert":_transfert,"stockage":_stockage,"tension":_tension,"parallele":_parallele})

def valid_matter(matter):
    return isinstance(matter,str) and (matter in MAKERS or matter in recipes.CHAINS)

def matter_title(matter):
    return recipes.title(matter) if matter in recipes.CHAINS else MATTERS.get(matter,matter)

def build(matter, level):
    """La tâche, toujours la même pour une matière et un niveau : même graine, mêmes exemples sur toutes les machines."""
    rng, seen = random.Random(f"{matter}:{level}"), {}
    for _ in range(SIZE * 6):
        q, a = recipes.make(matter,rng,level) if matter in recipes.CHAINS else MAKERS[matter](rng, level)
        seen[q] = str(a)
        if len(seen) >= SIZE:
            break
    length, places = max(map(len, seen)), max(map(len, seen.values()))
    name = f"inv-{matter}-{level}"
    return {"name": name, "titre": f"{matter_title(matter)}, exercices inventés par Atlas, niveau {level}", "length": length, "positions": places, "classes": 10,
            **tasks_data._rows(name, ((q, tasks_data._pad(q, length), [int(c) for c in a.zfill(places)]) for q, a in sorted(seen.items())))}


def known(store):
    return store.get_meta("exercices_inventés", []) or []


def load(store):
    """Rend ces exercices disponibles par ``tasks_data.get`` dans ce processus."""
    marks = eteint.marks(store)
    rows = [r for r in known(store) if "exercice:" + r["name"] not in marks]
    for r in rows:
        tasks_data.INVENTED[r["name"]] = lambda r=r: build(r["matière"], r["niveau"])
    return [r["name"] for r in rows]


def next_one(store, score):
    """Le prochain exercice à inventer, ou None s'il reste assez à apprendre. ``score(nom)`` : note scellée du réseau en service."""
    rows, marks = known(store), eteint.marks(store)      # un exercice éteint ou supprimé compte encore ici : il n'est donc jamais réinventé
    active = [r for r in rows if "exercice:" + r["name"] not in marks and "réseau:" + r["name"] not in marks]
    top = {}
    for r in rows:
        top[r["matière"]] = max(top.get(r["matière"], 0), r["niveau"])
    fresh = [m for m in MAKERS if m not in top and not any(p+f"inv-{m}-1" in marks for p in ("exercice:","réseau:"))]
    web = curriculum.web_demands(store)
    # Au plus trois nouveaux modules non maîtrisés liés aux fiches, même si les
    # trois exercices du programme historique restent ouverts. Rien n'est rouvert de force.
    candidates = [m for m in fresh if web.get(m,0)]
    web_open = sum((score(r["name"]) or 0) < MASTERED for r in active if r.get("pourquoi") == "fiches de savoir-faire : sujet vérifiable")
    if candidates and web_open < OPEN:
        matter = max(candidates, key=lambda m: web[m])
        return {"matière": matter, "niveau": 1, "pourquoi": "fiches de savoir-faire : sujet vérifiable"}
    if sum((score(r["name"]) or 0) < MASTERED for r in active) >= OPEN:
        return None
    need = curriculum.demands(store)
    def mastered(m):
        return any(r["matière"]==m and (score(r["name"]) or 0)>=MASTERED for r in active)
    composed = [m for m,parts in recipes.CHAINS.items() if m not in top and
                all(mastered(part) or sum(need.get(part,{}).values())>0 for part in parts) and
                not any(p+f"inv-{m}-1" in marks for p in ("exercice:","réseau:"))]
    if composed:
        matter = max(composed,key=lambda m:(sum(sum(need.get(part,{}).values()) for part in recipes.CHAINS[m]),m))
        return {"matière":matter,"niveau":1,"pourquoi":"composition de savoir-faire vérifiables"}
    if fresh:

        priority = lambda m: sum(need.get(m,{}).values())
        matter = max(fresh,key=priority)
        return {"matière": matter, "niveau": 1, "pourquoi": "besoin observé dans les sources autorisées" if priority(matter) else "une matière jamais travaillée"}
    ready = [(n, m) for m, n in top.items() if valid_matter(m) and n < 40 and (score(f"inv-{m}-{n}") or 0) >= MASTERED and not any(p+f"inv-{m}-{level}" in marks for p in ("exercice:","réseau:") for level in (n,n+1))]
    if not ready:
        return None
    n, m = min(ready)
    return {"matière": m, "niveau": n + 1, "pourquoi": f"niveau {n} maîtrisé à {score(f'inv-{m}-{n}'):.0%}"}


def register(store, matter, level, reason):
    """Enregistre un module sans écraser un ajout simultané ni ressusciter un exercice éteint."""
    if not valid_matter(matter) or type(level) is not int or not 1 <= level <= 40:
        raise ValueError("Exercice inconnu.")
    name = f"inv-{matter}-{level}"
    with store.connect() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT value FROM meta WHERE key=?", (eteint.KEY,)).fetchone()
        marks = json.loads(row["value"]) if row else {}
        row = c.execute("SELECT value FROM meta WHERE key='exercices_inventés'").fetchone()
        rows = json.loads(row["value"]) if row else []
        if "exercice:" + name in marks or "réseau:" + name in marks or any(r["name"] == name for r in rows):
            c.execute("COMMIT")
            return False
        rows.append({"matière": matter, "niveau": level, "pourquoi": str(reason)[:200], "name": name})
        c.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                  ("exercices_inventés", json.dumps(rows, ensure_ascii=False)))
        c.execute("COMMIT")
    load(store)
    return True


def invent(store, score):
    row = next_one(store, score)
    if not row:
        return None
    name = f"inv-{row['matière']}-{row['niveau']}"
    if not register(store, row["matière"], row["niveau"], row["pourquoi"]):
        return None
    task = tasks_data.get(name)
    store.experiment("atlas", f"Exercices inventés : {matter_title(row['matière'])}, niveau {row['niveau']}", "Un nouvel exercice fait apprendre quelque chose de plus.",
                     f"{len(task['train'])} exemples pour apprendre, {len(task['sealed'])} gardés pour l'examen. Les réponses viennent d'un calcul.", {"tâche": name}, "créé", {"durée_s": 0},
                     f"Atlas a choisi cette matière : {row['pourquoi']}.")
    return {"tâche": name, "pourquoi": row["pourquoi"]}
