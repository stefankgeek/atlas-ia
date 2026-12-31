"""ATLAS Guardian : processus indépendant qui protège le matériel, le système et les données.

- Tourne dans son propre processus, lancé par ATLAS, et supervise le processus de travail des
  moteurs (ACEE, DNGE, ANRE). Les moteurs ne reçoivent ni la clé de commande de Guardian, ni
  aucun canal pour modifier ses limites.
- Les limites sont appliquées réellement : priorité basse, threads limités, GPU masqué si non
  autorisé, suspension/reprise du processus pour respecter le budget CPU, arrêt si la mémoire
  dépasse le budget, pause si la RAM système, le disque, la température ou la batterie
  passent sous les seuils, pause pendant que tu utilises le chat, arrêt d'urgence.
- Limite connue : un programme malveillant exécuté sous ton compte Windows pourrait tuer
  Guardian. La protection vise les emballements et erreurs des moteurs, pas un attaquant local.
"""
import argparse
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from multiprocessing.connection import Listener
from pathlib import Path

from . import sensors
from .store import Store

psutil = sensors.psutil
PROJECT = Path(__file__).resolve().parents[2]

DEFAULT_LIMITS = {
    "cpu_percent_max": 40,        # part de la machine entière accordée aux moteurs
    "threads_max": 0,             # 0 = moitié des cœurs logiques
    "ram_gib_max": 0.0,           # 0 = 25 % de la RAM totale
    "os_reserve_ram_gib": 2.0,    # RAM laissée libre au système d'exploitation
    "disk_reserve_gib": 10.0,
    "gpu_allowed": False,
    "cpu_temp_pause_c": 85.0, "cpu_temp_stop_c": 95.0,
    "gpu_temp_pause_c": 80.0, "gpu_temp_stop_c": 90.0,
    "battery_min_percent": 40, "pause_on_battery": True,
    "pause_when_user_active": True,
}


def validate_limits(data):
    out = dict(DEFAULT_LIMITS)
    for k, v in (data or {}).items():
        if k not in DEFAULT_LIMITS:
            raise ValueError(f"Réglage Guardian inconnu : {k}")
        ref = DEFAULT_LIMITS[k]
        if isinstance(ref, bool):
            if not isinstance(v, bool):
                raise ValueError(f"{k} : vrai ou faux attendu.")
            out[k] = v
        else:
            try:
                x = float(v)
            except (TypeError, ValueError):
                raise ValueError(f"{k} : nombre attendu.")
            if x != x or x < 0:
                raise ValueError(f"{k} : valeur positive attendue.")
            out[k] = int(x) if isinstance(ref, int) else x
    if not 1 <= out["cpu_percent_max"] <= 95:
        raise ValueError("Budget CPU entre 1 et 95 % : une réserve reste toujours au système.")
    if out["battery_min_percent"] > 100:
        raise ValueError("Seuil de batterie entre 0 et 100 %.")
    if out["cpu_temp_stop_c"] < out["cpu_temp_pause_c"] or out["gpu_temp_stop_c"] < out["gpu_temp_pause_c"]:
        raise ValueError("Le seuil d'arrêt doit être supérieur au seuil de pause.")
    return out


def effective_limits(limits, snap):
    eff = dict(limits)
    logical = snap.get("cpu_logical") or 1
    if not eff["threads_max"]:
        eff["threads_max"] = max(1, logical // 2)
    eff["threads_max"] = max(1, min(eff["threads_max"], logical))
    if not eff["ram_gib_max"]:
        eff["ram_gib_max"] = round((snap.get("ram_total_gib") or 4) * 0.25, 2)
    return eff


def worker_python():
    neural = PROJECT / ".venv_neural" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return str(neural) if neural.is_file() else sys.executable


class Guardian:
    def __init__(self, data_dir, limits=None, worker_cmd=None, tick=0.2):
        self.data = Path(data_dir)
        self.store = Store(self.data / "evolutive.sqlite3")
        self.status_path = self.data / "guardian_status.json"
        self.limits = validate_limits(limits)
        self.worker_cmd = worker_cmd
        self.tick = tick
        self.proc = None
        self.ps = None
        self.frozen, self.refused = {}, 0.0      # processus figés, et depuis quand la base empêche de figer
        self.state = "en veille"     # en veille, actif, en pause, arrêté, arrêt d'urgence
        self.pause_reasons = set()
        self.owner_paused = False
        self.yield_until, self.yield_why = 0.0, ""      # v0.75.1 : Atlas demande la place pour un autre travail
        self.emergency = False
        self.wanted = False
        self.user_active_until = 0.0
        self.alerts = []
        self.measured_cpu = 0.0
        self.measured_ram = 0.0
        self.run_ratio = 1.0
        self.restarts = 0
        self.next_restart = 0.0
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.snap = sensors.snapshot(self.data)
        self.started = time.time()

    # --- journal
    def alert(self, level, message, **data):
        entry = {"ts": time.time(), "level": level, "message": message}
        self.alerts = (self.alerts + [entry])[-100:]
        try:
            self.store.log("guardian", message, level, **data)
        except Exception:
            pass
        with open(self.data / "guardian.log", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    # --- processus de travail
    def _spawn(self):
        eff = effective_limits(self.limits, self.snap)
        env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1", ATLAS_EVO_THREADS=str(eff["threads_max"]),
                   OMP_NUM_THREADS=str(eff["threads_max"]), MKL_NUM_THREADS=str(eff["threads_max"]))
        env.pop("ATLAS_GUARDIAN_KEY", None)
        if not eff["gpu_allowed"]:
            env["CUDA_VISIBLE_DEVICES"] = ""   # GPU réellement masqué pour PyTorch
        cmd = self.worker_cmd or [worker_python(), "-m", "atlas.evolutive.worker", "--data-dir", str(self.data)]
        flags = 0
        if os.name == "nt":
            flags = 0x00004000 | 0x08000000  # BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW : sinon une console vide s'ouvre avec Atlas-IA.exe
        with open(self.data / "worker.log", "ab") as log:
            self.proc = subprocess.Popen(cmd, cwd=str(PROJECT), env=env, stdin=subprocess.DEVNULL,
                                         stdout=log, stderr=subprocess.STDOUT, creationflags=flags)
        self.ps = psutil.Process(self.proc.pid)
        if os.name != "nt":
            try:
                self.ps.nice(10)
            except Exception:
                pass
        self.ps.cpu_percent(None)
        self.alert("info", f"Processus des moteurs démarré (pid {self.proc.pid}, {eff['threads_max']} threads, GPU {'autorisé' if eff['gpu_allowed'] else 'masqué'}).")

    def _tree(self):
        if not self.ps:
            return []
        try:
            return [self.ps] + self.ps.children(recursive=True)
        except psutil.Error:
            return []

    @contextmanager
    def _free_base(self):
        """Personne n'écrit ni ne ferme la base tant que ce bloc dure ; rend False si elle est encore prise.

        Un processus figé garde ses verrous. Figé pendant qu'il ferme la base, il la bloquait pour tout Atlas aussi
        longtemps que durait la pause : plus de réseaux dans la 3D, plus de Laboratoire (v0.80.2)."""
        c = None
        try:
            c = sqlite3.connect(self.store.path, timeout=.5, isolation_level=None)
            c.execute("BEGIN IMMEDIATE")
            free = True
        except sqlite3.Error as exc:
            free = "locked" not in str(exc) and "busy" not in str(exc)      # base illisible : rien à protéger, la pause passe d'abord
        try:
            yield free
        finally:
            if c:
                c.close()

    def _suspend(self, flag):
        """Fige ou relance les moteurs. Chacun n'est figé qu'une fois : Windows compte les demandes et en voudrait autant pour repartir."""
        with self.lock:
            if not flag:
                for p in self.frozen.values():
                    try:
                        p.resume()
                    except psutil.Error:
                        pass
                self.frozen = {}
                return True
            todo = [p for p in self._tree() if p.pid not in self.frozen]
            if not todo:
                return True
            with self._free_base() as free:
                if free:
                    self.refused = 0.0
                else:                                   # ils écrivent : on réessaie au prochain tour, sans attendre pour toujours
                    self.refused = self.refused or time.monotonic()
                    if time.monotonic() - self.refused < 20:
                        return False
                for p in todo:
                    try:
                        p.suspend()
                        self.frozen[p.pid] = p
                    except psutil.Error:
                        pass
            return True

    def _kill(self, reason, requeue=False):
        if not self.proc:
            return
        self._suspend(False)
        for p in reversed(self._tree()):
            try:
                p.kill()
            except psutil.Error:
                pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        current = self.store.get_meta("worker_current_task")
        if current:
            if requeue:   # arrêt normal : la tâche reprendra plus tard, ce n'est pas un échec
                self.store.execute("UPDATE tasks SET state='queued', lease_until=0 WHERE id=?", (int(current),))
            else:
                self.store.finish(int(current), error=f"Arrêté par Guardian : {reason}")
            self.store.set_meta("worker_current_task", None)
        self.proc = None
        self.ps = None

    # --- commandes du propriétaire (via ATLAS)
    def command(self, msg):
        cmd = msg.get("cmd")
        with self.lock:
            if cmd == "start":
                if self.emergency:
                    return {"ok": False, "error": "Arrêt d'urgence actif : réarme Guardian d'abord."}
                self.wanted = True
                self.owner_paused = False
            elif cmd == "pause":
                self.owner_paused = True
                self._pause_now("pause demandée par le propriétaire")
            elif cmd == "resume":
                self.owner_paused = False
            elif cmd == "stop":
                self.wanted = False
                self._kill("arrêt demandé par le propriétaire", requeue=True)
                self.state = "arrêté"
                self.alert("info", "Moteurs arrêtés par le propriétaire.")
            elif cmd == "emergency":
                self.emergency = True
                self.wanted = False
                self._kill("arrêt d'urgence")
                self.store.cancel_queued()
                self.state = "arrêt d'urgence"
                self.alert("critique", "ARRÊT D'URGENCE : processus tués, file annulée.")
            elif cmd == "rearm":
                self.emergency = False
                self.alert("info", "Guardian réarmé par le propriétaire.")
            elif cmd == "limits":
                self.limits = validate_limits(msg.get("limits"))
                if self.proc:   # threads et GPU s'appliquent au lancement : redémarrage propre
                    self._kill("nouvelles limites", requeue=True)
                self.alert("info", "Nouvelles limites appliquées.", limits=self.limits)
            elif cmd == "user_active":
                self.user_active_until = time.time() + float(msg.get("seconds", 3))
                if self.limits["pause_when_user_active"] and self.user_active_until > time.time():
                    self._pause_now("tu utilises ATLAS : priorité à ta demande")
            elif cmd == "yield":
                self.yield_until, self.yield_why = time.time() + min(60.0, float(msg.get("seconds", 20))), str(msg.get("why", ""))[:100]
                self._pause_now(self.yield_why)
            elif cmd == "status":
                pass
            elif cmd == "shutdown":
                self.stop_event.set()
            else:
                return {"ok": False, "error": "Commande inconnue."}
            return {"ok": True, "status": self.status()}

    # --- boucle de protection
    def _pause_now(self, reason):
        """Sous le verrou de commande : ne pas attendre la fin d'un cycle CPU."""
        if not self.wanted or self.emergency:
            return
        if reason not in self.pause_reasons:
            self.alert("info", "Pause : " + reason + ".")
            self.pause_reasons.add(reason)
        if self.state != "en pause":
            self._suspend(True)
        self.measured_cpu = 0.0
        self.state = "en pause"

    def _checks(self, eff):
        reasons = set()
        snap = self.snap
        if self.owner_paused:
            reasons.add("pause demandée par le propriétaire")
        if time.time() < self.yield_until:
            reasons.add(self.yield_why)
        if eff["pause_when_user_active"] and time.time() < self.user_active_until:
            reasons.add("tu utilises ATLAS : priorité à ta demande")
        if snap.get("ram_available_gib") is not None and snap["ram_available_gib"] < eff["os_reserve_ram_gib"]:
            reasons.add("RAM système sous la réserve")
        if snap.get("disk_free_gib") is not None and snap["disk_free_gib"] < eff["disk_reserve_gib"]:
            reasons.add("disque sous la réserve")
        bat = snap.get("battery")
        if bat and not bat["plugged"] and (eff["pause_on_battery"] or bat["percent"] < eff["battery_min_percent"]):
            reasons.add("sur batterie")
        t = snap.get("cpu_temperature_c")
        if t is not None and t >= eff["cpu_temp_stop_c"]:
            return reasons, f"température CPU critique ({t:.0f} °C)"
        if t is not None and t >= eff["cpu_temp_pause_c"]:
            reasons.add(f"température CPU élevée ({t:.0f} °C)")
        for g in snap.get("gpus") or []:
            gt = g.get("temperature_c")
            if gt is not None and gt >= eff["gpu_temp_stop_c"]:
                return reasons, f"température GPU critique ({gt:.0f} °C)"
            if gt is not None and gt >= eff["gpu_temp_pause_c"]:
                reasons.add(f"température GPU élevée ({gt:.0f} °C)")
        return reasons, None

    def loop(self):
        if psutil is None:
            self.state = "indisponible"
            self.alert("critique", "psutil absent : Guardian ne peut pas mesurer ni protéger. Les moteurs ne démarrent pas. Relance INSTALLER.bat.")
            self._write_status()
            self.stop_event.wait()
            return
        self.store.requeue_running()
        last_snap = 0.0
        period = 1.0
        while not self.stop_event.is_set():
            now = time.time()
            with self.lock:
                if now - last_snap >= 1.0:
                    self.snap = sensors.snapshot(self.data)
                    last_snap = now
                eff = effective_limits(self.limits, self.snap)
                reasons, critical = self._checks(eff)
                if critical:
                    self._kill(critical)
                    self.emergency = True
                    self.wanted = False
                    self.alert("critique", f"Arrêt automatique : {critical}.")
                if self.proc and self.proc.poll() is not None:
                    code = self.proc.returncode
                    self.proc = None
                    self.ps = None
                    if self.wanted:
                        self.restarts += 1
                        delay = min(300, 2 ** min(self.restarts, 8))
                        self.next_restart = now + delay
                        self.alert("alerte", f"Le processus des moteurs s'est arrêté (code {code}). Reprise dans {delay} s.")
                if self.wanted and not self.proc and not self.emergency and now >= self.next_restart:
                    try:
                        self._spawn()
                    except Exception as exc:
                        self.alert("alerte", f"Lancement impossible : {exc}")
                        self.next_restart = now + 30
                if self.proc and self.ps:
                    rss = 0
                    for p in self._tree():
                        try:
                            rss += p.memory_info().rss
                        except psutil.Error:
                            pass
                    self.measured_ram = rss / sensors.GIB
                    if self.measured_ram > eff["ram_gib_max"]:
                        self.alert("alerte", f"Mémoire des moteurs {self.measured_ram:.2f} Gio > budget {eff['ram_gib_max']:.2f} Gio : processus arrêté.")
                        self._kill("budget mémoire dépassé")
                if reasons != self.pause_reasons:
                    if reasons:
                        self.alert("info", "Pause : " + ", ".join(sorted(reasons)) + ".")
                    elif self.pause_reasons:
                        self.alert("info", "Reprise des moteurs.")
                    self.pause_reasons = reasons
                if self.emergency:
                    self.state = "arrêt d'urgence"
                elif not self.wanted:
                    self.state = "arrêté"
                elif reasons:
                    self.state = "en pause"
                else:
                    self.state = "actif" if self.proc else "démarrage"
                # La reprise et les commandes de pause partagent le même verrou.
                # Sinon une commande reçue entre le calcul des motifs et resume()
                # peut laisser le worker actif durant tout un cycle.
                running = bool(self.proc and self.ps and not reasons and self.wanted and not self.emergency)
                if running:
                    run = period * self.run_ratio
                    self._suspend(False)
                    self._cpu_sample(start=True)
            # Budget CPU : cycle marche / suspension mesuré.
            if running:
                self.stop_event.wait(run)
                used = self._cpu_sample()
                if self.run_ratio < 1:
                    self._suspend(True)
                    self.stop_event.wait(period - run)
                share = used / (self.snap.get("cpu_logical") or 1)  # part machine pendant la marche
                cap = eff["cpu_percent_max"]
                with self.lock:
                    if self.state == "actif":
                        self.measured_cpu = share * self.run_ratio
                        if share > 0.5:
                            self.run_ratio = max(0.05, min(1.0, cap / share))
                        else:
                            self.run_ratio = min(1.0, self.run_ratio + 0.1)
            else:
                if self.proc and reasons:
                    self._suspend(True)
                self.measured_cpu = 0.0
                self.stop_event.wait(self.tick)
            self._write_status()
        self._kill("arrêt de Guardian", requeue=True)
        self.state = "arrêt d'urgence" if self.emergency else "arrêté"
        self._write_status()

    def _cpu_sample(self, start=False):
        total = 0.0
        for p in self._tree():
            try:
                total += p.cpu_percent(None)
            except psutil.Error:
                pass
        return 0.0 if start else total

    def status(self):
        eff = effective_limits(self.limits, self.snap)
        return {"state": self.state, "pid": os.getpid(), "worker_pid": self.proc.pid if self.proc else None,
                "pause_reasons": sorted(self.pause_reasons), "emergency": self.emergency, "limits": self.limits,
                "effective": eff, "measured": {"engines_cpu_percent": round(self.measured_cpu, 1),
                                               "engines_ram_gib": round(self.measured_ram, 3), "run_ratio": round(self.run_ratio, 3)},
                "machine": self.snap, "capacity": sensors.neural_capacity(eff["ram_gib_max"]),
                "alerts": self.alerts[-30:], "restarts": self.restarts, "uptime_s": round(time.time() - self.started), "time": time.time()}

    def _write_status(self):
        tmp = self.status_path.with_name(self.status_path.name + ".tmp")
        try:
            tmp.write_text(json.dumps(self.status(), ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.status_path)
        except OSError:
            pass


def serve(data_dir, key, limits):
    g = Guardian(data_dir, limits)
    listener = Listener(("127.0.0.1", 0), authkey=key)
    print(json.dumps({"port": listener.address[1], "pid": os.getpid()}), flush=True)
    loop = threading.Thread(target=g.loop, daemon=True)
    loop.start()

    def client():
        while not g.stop_event.is_set():
            try:
                conn = listener.accept()
            except Exception:
                continue
            try:
                while True:
                    msg = conn.recv()
                    conn.send(g.command(msg))
            except (EOFError, OSError):
                # ATLAS fermé ou connexion perdue : les moteurs s'arrêtent (le propriétaire garde le contrôle).
                g.alert("info", "Connexion avec ATLAS perdue : arrêt des moteurs.")
                g.stop_event.set()
    threading.Thread(target=client, daemon=True).start()
    loop.join()
    listener.close()


def main():
    ap = argparse.ArgumentParser(description="ATLAS Guardian")
    ap.add_argument("--data-dir", required=True)
    args = ap.parse_args()
    first = sys.stdin.readline().strip()   # clé et limites reçues par l'entrée standard, jamais en argument
    init = json.loads(first)
    serve(args.data_dir, bytes.fromhex(init["key"]), init.get("limits"))


if __name__ == "__main__":
    main()
