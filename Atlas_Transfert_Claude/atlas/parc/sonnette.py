"""La sonnette (v0.63.0) : inviter d'un clic un autre PC où Atlas est ouvert, sans lien à recopier.

- Elle dit seulement « Atlas est ouvert ici » et reçoit une demande. Rien n'est prêté avant un clic de la personne sur ce PC.
- Par Tailscale : elle n'écoute que sur 127.0.0.1, et ``tailscale serve --tcp`` y conduit les appareils du réseau privé. Le pare-feu de Windows
  n'a donc rien à laisser passer. Même chose pour la porte du mini-datacenter, que l'autre PC rappelle ensuite.
- Sans Tailscale : si la personne l'a choisi, elle écoute aussi sur le réseau de la maison.
- TLS, avec le même certificat que la porte. Les deux écrans affichent un code calculé à partir des deux certificats et de deux nombres tirés au
  sort, dont l'un est promis avant que l'autre soit connu : une machine placée au milieu ne peut pas obtenir deux codes égaux.
- Avant de déranger la personne, ce PC rappelle celui qui invite, à l'adresse annoncée : une demande qui n'aboutirait pas est refusée tout de suite.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import socketserver
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..pipeline import private_ip
from ..worker import server_context, setup
from . import appareil, porte

PORT, PROTO = 47815, 1
WAIT = 300              # secondes pour répondre à une invitation
PAUSE = 30              # après un refus, le même PC attend avant de redemander
SCAN = 20               # les autres PC ne sont interrogés qu'au plus toutes les 20 secondes
HOURS = (1, 4, 12, 24)
DESKTOP = {"windows": "Windows", "linux": "Linux", "macos": "Mac", "darwin": "Mac"}
CALL = b"ATLAS-IA ?"


def code_of(caller, called, first, second):
    """Six chiffres, les mêmes sur les deux écrans."""
    raw = "|".join(("atlas-invitation", caller, called, first, second)).encode()
    n = int.from_bytes(hashlib.sha256(raw).digest()[:8], "big") % 10 ** 6
    return f"{n // 1000:03d} {n % 1000:03d}"


def promise(nonce, fingerprint):
    return hashlib.sha256(("atlas-promesse|" + nonce + "|" + fingerprint).encode()).hexdigest()


def tailnet(run):
    """(adresse de ce PC, autres ordinateurs du même compte). Vide si Tailscale est absent ou éteint."""
    try:
        info = json.loads(run(["status", "--json"]))
    except (ValueError, OSError):
        return "", []
    if not isinstance(info, dict) or info.get("BackendState") != "Running":
        return "", []
    me = info.get("Self") or {}
    first = lambda p: next((str(a) for a in p.get("TailscaleIPs") or [] if private_ip(str(a))), "")
    rows = [{"name": str(p.get("DNSName") or "").split(".")[0] or str(p.get("HostName") or "PC"), "ip": first(p), "system": DESKTOP[str(p.get("OS", "")).lower()], "online": bool(p.get("Online")), "via": "Tailscale"}
            for p in (info.get("Peer") or {}).values() if str(p.get("OS", "")).lower() in DESKTOP and p.get("UserID") == me.get("UserID")]
    return first(me), [r for r in rows if r["ip"]]


class Server(ThreadingHTTPServer):
    daemon_threads, request_queue_size, allow_reuse_address = True, 8, os.name != "nt"

    def __init__(self, bell, host, port, tls):
        self.bell, self.tls, self.slots = bell, tls, threading.BoundedSemaphore(24)
        super().__init__((host, port), Handler)

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "atlas", self.server_address[1]

    def verify_request(self, request, address):
        return private_ip(address[0])

    def process_request(self, request, address):
        if not self.slots.acquire(False):
            return self.shutdown_request(request)
        super().process_request(request, address)

    def process_request_thread(self, request, address):
        try:
            request.settimeout(8)
            request = self.tls.wrap_socket(request, server_side=True)
            super().process_request_thread(request, address)
        except OSError:
            self.shutdown_request(request)
        finally:
            self.slots.release()

    def handle_error(self, request, address):
        pass


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "Atlas", ""

    def log_message(self, *a):
        pass

    def do_POST(self):
        action = {"/qui": self.server.bell.who, "/demande": self.server.bell.asked, "/preuve": self.server.bell.proved, "/reponse": self.server.bell.answer, "/invitation": self.server.bell.receive, "/annuler": self.server.bell.dropped}.get(self.path)
        code, out = 200, {}
        try:
            n = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(n) or b"{}") if 0 <= n <= 8000 else None
            if not action or not isinstance(data, dict):
                raise ValueError("Demande illisible.")
            out = action(data)
        except (ValueError, TypeError) as exc:
            code, out = 400, {"error": str(exc)[:300]}
        body = json.dumps(out, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def ring(host, port, path, data=None, pin="", wait=8):
    """Appelle la sonnette d'un autre PC. Rend (réponse, empreinte de son certificat). ``pin`` : celle déjà vue, qui ne doit pas changer."""
    pin = pin or appareil.certificate(host, port, wait)
    return appareil.Link([host], port, pin).call(path, data or {}, wait), pin


class Bell:
    def __init__(self, parc, run=None, port=PORT):
        if run is None:
            from ..telephone import command as run
        self.parc, self.run, self.port = parc, run, port
        self.lock = threading.RLock()
        self.servers, self.fingerprint, self.error, self.path_open = [], "", "", {}
        self.incoming, self.outgoing, self.refused = None, None, {}
        self.found, self.at, self.scanning, self.mine = [], None, False, ""

    # ------------------------------------------------------------------ marche
    @property
    def config(self):
        return self.parc.config["sonnette"]

    def start(self):
        if self.config["on"]:
            threading.Thread(target=self._start, daemon=True).start()

    def _start(self):
        try:
            self.open()
        except Exception as exc:                        # une sonnette en panne n'empêche jamais Atlas de démarrer
            self.error = str(exc)[:200]

    def open(self):
        with self.lock:
            self.close()
            identity, crt, key = setup(self.parc.file.parent / "parc-porte")
            self.fingerprint, self.error = identity["fingerprint"], ""
            tls = server_context(crt, key)
            try:
                server = Server(self, "0.0.0.0" if self.config["maison"] else "127.0.0.1", self.port, tls)
            except OSError:
                self.error = "Un autre programme occupe déjà le port des invitations sur ce PC."
                return
            self.port = server.server_port
            self.servers.append(server)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            if self.config["maison"]:
                self._echo()
        self.lead(self.port)

    def _echo(self):
        """Réseau de la maison : répond « Atlas est ici » à un autre Atlas qui cherche. Aucun nom, aucune version avant la liaison chiffrée."""
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.bind(("0.0.0.0", self.port))
        except OSError:
            s.close()
            return

        def listen():
            while True:
                try:
                    raw, who = s.recvfrom(64)
                    if raw == CALL and private_ip(who[0]):
                        s.sendto(b"ATLAS-IA %d" % self.port, who)
                except ConnectionResetError:            # Windows : l'autre a fermé sa prise
                    continue
                except OSError:
                    return
        self.servers.append(s)
        threading.Thread(target=listen, daemon=True).start()

    def close(self):
        with self.lock:
            for s in self.servers:
                if isinstance(s, Server):
                    s.shutdown()
                    s.server_close()
                else:
                    s.close()
            self.servers = []

    def lead(self, port, on=True):
        """Demande à Tailscale de conduire ce port de ce PC, et lui seul, depuis les appareils du réseau privé. Vrai si c'est fait."""
        try:
            if json.loads(self.run(["status", "--json"])).get("BackendState") != "Running":
                return False
            tcp = ((json.loads(self.run(["serve", "status", "--json"]) or "{}") or {}).get("TCP") or {}).get(str(port)) or {}
            target = "127.0.0.1:%d" % port
            if tcp and tcp.get("TCPForward") != target:
                self.error = f"Tailscale se sert déjà du port {port} pour autre chose."
                return False
            if on and not tcp:
                self.run(["serve", "--bg", "--tcp=%d" % port, "tcp://" + target])
            elif not on and tcp:
                self.run(["serve", "--tcp=%d" % port, "off"])
            self.path_open[port] = on
            return on
        except (ValueError, OSError, AttributeError) as exc:
            if "pas installé" not in str(exc):
                self.error = str(exc)[:200]
            return False

    def configure(self, data):
        c = {k: bool(data[k]) for k in ("on", "maison") if k in data}
        with self.lock:
            self.config.update(c)
            self.parc.save()
        if self.config["on"]:
            self.open()
        else:
            self.close()
            self.incoming = None
            self.lead(self.port, False)
        self.at = None
        if self.error:
            raise ValueError(self.error)

    # ------------------------------------------------------------------ les autres PC
    def machines(self):
        """Dernière liste connue ; elle se rafraîchit à côté, sans faire attendre l'écran."""
        if not self.scanning and (self.at is None or time.monotonic() - self.at > SCAN):
            self.scanning = True
            threading.Thread(target=self._scan, daemon=True).start()
        ours, helped = {d["pin"]: d["id"] for d in self.parc.config["devices"] if d.get("pin")}, self.parc.lender()
        return [{**m, "device": ours.get(m.get("fingerprint"), ""), "helps": bool(helped) and m.get("fingerprint") == helped} for m in self.found]

    def _scan(self):
        try:
            self.mine, rows = tailnet(self.run)
            known = {r["ip"] for r in rows}
            rows += [r for r in self.around() if r["ip"] not in known]
            team = [threading.Thread(target=self._probe, args=(r,), daemon=True) for r in rows if r["online"]]
            for t in team:
                t.start()
            for t in team:
                t.join(8)
            unique, seen = [], set()
            for r in sorted(rows, key=lambda r: (r.get("state") != "atlas", r["via"] != "Tailscale")):       # le même PC vu par deux chemins
                key = r.get("fingerprint") or r["ip"]
                if key not in seen and key != self.fingerprint:
                    seen.add(key)
                    unique.append(r)
            self.found = unique
        except Exception as exc:
            self.error = str(exc)[:200]
        finally:
            self.scanning, self.at = False, time.monotonic()

    def _probe(self, row):
        try:
            d, pin = ring(row["ip"], row.get("port", PORT), "/qui", wait=5)
            row.update(state="atlas" if d.get("proto") == PROTO else "ancien", name=" ".join(str(d.get("name") or row["name"]).split())[:40], version=str(d.get("version", ""))[:12], fingerprint=pin)
        except (OSError, ValueError, AttributeError):
            row["state"] = "sans"

    def around(self, wait=1.2):
        """Sans Tailscale : un seul appel sur le réseau de la maison, auquel seuls les Atlas qui l'ont accepté répondent."""
        if not self.config["maison"]:
            return []
        rows, mine = {}, set(porte.addresses())
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.settimeout(0.3)
            for target in {"255.255.255.255", *(a.rsplit(".", 1)[0] + ".255" for a in mine)}:
                try:
                    s.sendto(CALL, (target, PORT))
                except OSError:
                    pass
            end = time.monotonic() + wait
            while time.monotonic() < end:
                try:
                    raw, who = s.recvfrom(64)
                except OSError:
                    continue
                m = re.fullmatch(rb"ATLAS-IA (\d{2,5})", raw)
                if m and private_ip(who[0]) and who[0] not in mine:
                    rows[who[0]] = {"name": who[0], "ip": who[0], "port": int(m[1]), "system": "", "online": True, "via": "réseau de la maison"}
        return list(rows.values())[:16]

    # ------------------------------------------------------------------ ce PC invite
    def invite(self, ip):
        """La personne a cliqué sur « Inviter » : la suite se passe à côté, l'écran lit ``outgoing``."""
        row = next((m for m in self.found if m["ip"] == ip and m.get("state") == "atlas"), None)
        if not row:
            raise ValueError("Ce PC ne répond plus. Vérifie qu'Atlas y est ouvert.")
        with self.lock:
            if self.outgoing and self.outgoing["state"] in ("appel", "attente", "liaison"):
                raise ValueError("Une invitation est déjà en cours.")
            if not self.parc.gate:
                self.parc.switch(True)
            out = self.outgoing = {"id": secrets.token_hex(8), "ip": ip, "port": row.get("port", PORT), "name": row["name"], "via": row["via"], "pin": row["fingerprint"], "state": "appel", "code": "", "text": "", "until": time.time() + WAIT}
        threading.Thread(target=self._invite, args=(out,), daemon=True).start()

    def _invite(self, out):
        say = lambda path, data, wait=20: ring(out["ip"], out["port"], path, data, out["pin"], wait)[0]
        try:
            gate = self.parc.gate
            tail = out["via"] == "Tailscale"
            if tail and not self.lead(gate.server_port):
                raise ValueError(self.error or "Tailscale ne répond pas sur ce PC.")
            hosts = [self.mine] if tail and self.mine else []
            hosts += [h for h in porte.addresses() if h not in hosts]
            nonce = secrets.token_hex(16)
            d = say("/demande", {"proto": PROTO, "name": self.parc.my_name(), "hosts": hosts[:4], "port": gate.server_port, "fingerprint": gate.fingerprint, "promise": promise(nonce, gate.fingerprint)})
            out["code"] = code_of(gate.fingerprint, out["pin"], nonce, str(d["nonce"]))
            say("/preuve", {"ticket": d["ticket"], "nonce": nonce}, 40)
            out["state"] = "attente"
            while time.time() < out["until"]:
                if out["state"] == "annulee" or self.parc.closing.is_set():
                    say("/annuler", {"ticket": d["ticket"]}, 5)
                    out.update(state="annulee", text="Invitation annulée.")
                    return
                r = say("/reponse", {"ticket": d["ticket"]})
                if r.get("state") == "non":
                    out.update(state="refus", text=f"{out['name']} a refusé l'invitation.")
                    return
                if r.get("state") == "oui":
                    break
                self.parc.closing.wait(1)
            else:
                out.update(state="refus", text=f"Personne n'a répondu sur {out['name']}. Recommence quand tu es devant.")
                return
            out["state"] = "liaison"
            until = float(r.get("until") or 0)
            made = self.parc.invite(hosts=hosts[:4], pin=out["pin"], until=until, quiet=True)
            say("/invitation", {"ticket": d["ticket"], "invitation": made["invitation"]}, 90)
            out.update(state="relie", text=f"{out['name']} prête maintenant sa puissance" + (" jusqu'au " + time.strftime("%d/%m à %H:%M", time.localtime(until)) if until else ", à chaque fois qu'Atlas y est ouvert") + ".")
            self.parc.say(out["text"])
            self.at = None
        except (OSError, ValueError, KeyError, AttributeError) as exc:
            out.update(state="echec", text=str(exc)[:300] if isinstance(exc, ValueError) else f"{out['name']} ne répond plus. Vérifie qu'Atlas y est ouvert et que les deux PC sont sur le même réseau.")

    def cancel(self):
        out = self.outgoing
        if out and out["state"] in ("appel", "attente"):
            out["state"] = "annulee"
        elif out and out["state"] != "liaison":
            self.outgoing = None

    # ------------------------------------------------------------------ ce PC est invité (appelé par le réseau)
    def who(self, _):
        from .. import __version__
        return {"proto": PROTO, "version": __version__, "name": self.parc.my_name()}

    def asked(self, d):
        pin, hosts, port = str(d.get("fingerprint", "")), d.get("hosts"), d.get("port")
        if d.get("proto") != PROTO:
            raise ValueError("Les deux Atlas n'ont pas la même version. Mets-les à jour, puis recommence.")
        if not re.fullmatch(r"[0-9a-f]{64}", pin) or not re.fullmatch(r"[0-9a-f]{64}", str(d.get("promise", ""))) or not isinstance(hosts, list) or not 1 <= len(hosts) <= 4 or not all(isinstance(h, str) and private_ip(h) for h in hosts) or not isinstance(port, int) or not 0 < port < 65536:
            raise ValueError("Demande illisible.")
        with self.lock:
            now = time.time()
            if pin == self.fingerprint:
                raise ValueError("C'est ce PC lui-même.")
            if self.refused.get(pin, 0) > now:
                raise ValueError("Une invitation vient d'être refusée sur ce PC. Attends un peu avant de recommencer.")
            if self.incoming and self.incoming["until"] > now and self.incoming["state"] in ("preuve", "attente", "oui"):
                raise ValueError("Une autre invitation attend déjà une réponse sur ce PC.")
            name = " ".join("".join(c if c.isprintable() else " " for c in str(d.get("name", ""))).split())[:40] or "Un PC"
            self.incoming = {"ticket": secrets.token_urlsafe(24), "nonce": secrets.token_hex(16), "name": name, "hosts": hosts, "port": port, "pin": pin, "promise": d["promise"], "state": "preuve", "until": now + 45, "code": "", "mine": False, "end": 0, "limits": {}}
            return {"ticket": self.incoming["ticket"], "nonce": self.incoming["nonce"]}

    def _current(self, d, *states):
        i = self.incoming
        if not i or i["until"] < time.time() or i["state"] not in states or not hmac.compare_digest(i["ticket"].encode(), str(d.get("ticket", "")).encode()):
            raise ValueError("Cette invitation n'est plus valable.")
        return i

    def proved(self, d):
        i, nonce = self._current(d, "preuve"), str(d.get("nonce", ""))
        if not hmac.compare_digest(promise(nonce, i["pin"]), i["promise"]):
            self.incoming = None
            raise ValueError("Demande refusée : elle a été modifiée en route.")
        own = {p["ip"] for p in tailnet(self.run)[1]}
        reached = ""
        for h in sorted(i["hosts"], key=lambda h: h not in own):
            try:
                if hmac.compare_digest(appareil.certificate(h, i["port"], 6), i["pin"]):
                    reached = h
                    break
            except OSError:
                continue
        if not reached:
            self.incoming = None
            raise ValueError("L'autre PC n'arrive pas à rappeler celui-ci. Allume Tailscale sur les deux PC, avec le même compte : le pare-feu de Windows bloque souvent la liaison directe.")
        i.update(code=code_of(i["pin"], self.fingerprint, nonce, i["nonce"]), mine=reached in own, state="attente", until=time.time() + WAIT, hosts=[reached, *(h for h in i["hosts"] if h != reached)])
        self.parc.ring(i["name"])
        return {}

    def answer(self, d):
        i = self._current(d, "attente", "oui", "non")
        return {"state": i["state"], "until": i["end"]}

    def dropped(self, d):
        self._current(d, "attente", "oui")
        self.incoming = None
        return {}

    def receive(self, d):
        """L'invitation arrive après l'accord. Elle doit venir du PC dont le code a été montré, et de lui seul."""
        i = self._current(d, "oui")
        text = str(d.get("invitation", ""))
        hosts, port, code, pin = appareil.parse_invite(text)
        if pin != i["pin"] or port != i["port"] or not set(hosts) <= set(i["hosts"]):
            raise ValueError("Cette invitation vient d'un autre PC : refusée.")
        i["state"] = "liaison"
        try:
            self.parc.join("atlas:%s:%d:%s:%s" % (",".join(i["hosts"]), port, code, pin), i["limits"], i["end"], i["name"], i["sharing"])
        except ValueError:
            self.incoming = None
            raise
        self.incoming = None
        return {}

    # ------------------------------------------------------------------ la personne répond, sur ce PC
    def reply(self, ok, hours=0, limits=None, sharing=3):
        with self.lock:
            i = self.incoming
            if not i or i["state"] != "attente" or i["until"] < time.time():
                raise ValueError("Cette invitation n'est plus valable. Recommence depuis l'autre PC.")
            if not ok:
                i["state"], i["until"], self.refused = "non", time.time() + 10, {i["pin"]: time.time() + PAUSE}
                return
            if hours not in (0, *HOURS):
                raise ValueError("Durée inconnue.")
            if not 10 <= (limits or {}).get("puissance", 0) <= 100:
                raise ValueError("Choisis la puissance à prêter, entre 10 et 100 %.")
            if sharing not in range(4):
                raise ValueError("Choix de partage inconnu.")
            i.update(state="oui", limits=limits, sharing=sharing, end=time.time() + hours * 3600 if hours else 0, until=time.time() + 90)

    def view(self):
        i, out = self.incoming, self.outgoing
        shown = i and i["state"] in ("attente", "oui", "liaison") and i["until"] > time.time()
        return {"on": self.config["on"], "home": self.config["maison"], "error": self.error if self.config["on"] else "", "tailscale": bool(self.mine),
                "incoming": {k: i[k] for k in ("name", "code", "mine", "state", "until")} if shown else None, "outgoing": {k: out[k] for k in ("ip", "name", "code", "state", "text", "until")} if out else None}
