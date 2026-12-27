"""Commandes lancées par l'agent dans le dossier confié (v0.63.0) : tests, compilation, Git, scripts du projet.

- Une commande est un programme et ses arguments, jamais une ligne de terminal : pas de « && », de « | » ni de redirection.
- Elle tourne avec les droits de la personne, sur son PC. Rien ne part donc sans son accord, et la carte montre la commande exacte.
- Les clés et les mots de passe de l'environnement ne lui sont pas transmis, et tous ses programmes sont arrêtés à la fin.
- Les fichiers qu'elle change dans le dossier sont notés : « Annuler les changements » les remet aussi.
"""
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from .agent_outils import Tool, ToolError

MAX_LOG = 40_000
SHOWN = 5000
SECRET = re.compile(r"TOKEN|SECRET|PASSW|PASSPHRASE|CREDENTIAL|API_?KEY|_KEY$|^ATLAS_|^PYTHONPATH$|^PYTHONHOME$|^PYTHONSTARTUP$|^VIRTUAL_ENV$", re.I)
SHELLS = {"cmd", "powershell", "pwsh", "bash", "sh", "zsh", "fish", "dash", "wsl", "command", "conhost", "wscript", "cscript", "mshta", "rundll32", "regsvr32"}
SYSTEM = {"shutdown", "format", "diskpart", "reg", "regedit", "runas", "sudo", "su", "doas", "schtasks", "at", "sc", "net", "net1", "netsh", "bcdedit", "vssadmin", "wmic", "wbadmin", "cipher", "takeown",
          "icacls", "attrib", "setx", "taskkill", "kill", "killall", "mkfs", "dd", "fdisk", "mount", "chown", "systemctl", "crontab", "certutil", "bitsadmin", "msiexec", "winget"}
CHAIN = re.compile(r"^(?:&&?|\|\|?|;|\d?>>?(?:&\d)?|<<?|2>&1)$")
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07|\r(?!\n)")


def split(text):
    """Mots d'une commande. Les barres « \\ » de Windows restent telles quelles."""
    text = str(text or "").strip()
    if not text or len(text) > 2000 or re.search(r"[\x00\r\n]", text):
        raise ToolError("Donne une seule commande, sur une ligne.")
    lex = shlex.shlex(text, posix=True, punctuation_chars=False)
    lex.whitespace_split, lex.escape, lex.commenters = True, "", ""
    try:
        words = list(lex)
    except ValueError as exc:
        raise ToolError("Guillemet non fermé dans la commande.") from exc
    if any(CHAIN.match(w) for w in words) or any(w.endswith(";") for w in words):
        raise ToolError("Une seule commande à la fois, sans &&, |, ; ni >. Lance les autres ensuite : la sortie t'est donnée.")
    return words


def own_python():
    """Python d'Atlas, avec ses modules. Sous Windows, pythonw n'a pas de sortie : on prend python à côté."""
    p = Path(sys.executable)
    other = p.with_name("python.exe")
    return str(other if p.name.lower() == "pythonw.exe" and other.is_file() else p)


def venv_python(root):
    for name in (".venv", "venv"):
        for rel in ("Scripts/python.exe", "bin/python"):
            p = Path(root) / name / rel
            if p.is_file():
                return str(p)
    return ""


def resolve(folder, text):
    """Commande écrite par l'IA -> arguments réellement lancés. Refuse ce qui n'a rien à faire dans un projet."""
    words = split(text)
    raw = words[0]
    name = re.sub(r"\.(?:exe|com)$", "", re.split(r"[\\/]", raw)[-1].lower())
    if name in SHELLS:
        raise ToolError("Un terminal complet n'est pas permis : donne directement le programme et ses arguments, par exemple « python -m unittest ».")
    if name in SYSTEM:
        raise ToolError(f"« {name} » agit sur le système, pas sur le dossier : refusé.")
    args = words[1:]
    if re.fullmatch(r"py|python(?:3(?:\.\d+)?)?", name) and not re.search(r"[\\/]", raw):
        program = venv_python(folder.root) or own_python()
        if name == "py":
            args = [a for i, a in enumerate(args) if i or not re.fullmatch(r"-3(?:\.\d+)?", a)]
    elif re.fullmatch(r"pip(?:3(?:\.\d+)?)?", name):
        program, args = venv_python(folder.root) or own_python(), ["-m", "pip", *args]
    elif re.search(r"[\\/]", raw):
        found = folder.path(raw)
        if not found.is_file():
            raise ToolError(f"Programme introuvable dans le dossier : {raw}")
        program = str(found)
        if found.suffix.lower() == ".py":
            program, args = venv_python(folder.root) or own_python(), [str(found), *args]
    else:
        program = shutil.which(raw)
        if not program:
            raise ToolError(f"« {raw} » n'est pas installé sur ce PC. Fais sans, ou dis-le dans le compte rendu.")
        if folder.root in Path(program).resolve().parents:
            raise ToolError("Donne le chemin du programme dans le dossier, par exemple ./outil.")
    if program == own_python() and args[:1] and ("pip" in args[:3] or "ensurepip" in args[:3]):
        raise ToolError("Ce Python est celui d'Atlas : n'y installe rien. Crée d'abord un environnement avec « python -m venv .venv », il sera utilisé ensuite.")
    if program.lower().endswith((".bat", ".cmd")) and any(re.search(r'[&|<>^%!"\r\n]', a) for a in args):
        raise ToolError("Ces caractères ne sont pas permis dans une commande de ce type : & | < > ^ % ! \"")
    return [program, *args]


def environment(extra=None):
    env = {k: v for k, v in os.environ.items() if not SECRET.search(k)}
    return {**env, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1", "GIT_TERMINAL_PROMPT": "0", "GIT_PAGER": "cat", "PAGER": "cat", "NO_COLOR": "1", "CI": "1", **(extra or {})}


def descendants(pid):
    try:
        import psutil
        return psutil.Process(pid).children(recursive=True)
    except Exception:
        return []


def end_tree(p, seen=()):
    """Arrête le programme et tout ce qu'il a lancé."""
    if os.name == "nt":
        if p.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    else:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    for child in seen:
        try:
            child.kill()                 # psutil vérifie que le numéro n'a pas été repris par un autre programme
        except Exception:
            pass
    if p.poll() is None:
        p.kill()


def launch(argv, cwd, env=None):
    kw = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
    return subprocess.Popen(argv, cwd=str(cwd), env=environment(env), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)


def execute(argv, cwd, timeout=120, check=lambda: None, env=None, show=lambda text: None):
    """Lance et attend. ``check`` lève une exception pour arrêter. Renvoie {"code", "log", "seconds", "late"}."""
    start, tail, seen = time.monotonic(), bytearray(), {}
    cut = False

    def reader(stream):
        nonlocal cut
        try:
            while chunk := stream.read1(8192):
                tail.extend(chunk)
                if len(tail) > MAX_LOG:
                    del tail[:len(tail) - MAX_LOG]
                    cut = True
        except (OSError, ValueError):
            pass

    def text():
        return ("[… début coupé]\n" if cut else "") + ANSI.sub("", bytes(tail).decode("utf-8", "replace")).replace("\r\n", "\n")
    try:
        p = launch(argv, cwd, env)
    except OSError as exc:
        raise ToolError(f"Ce programme ne se lance pas : {exc.strerror or exc}") from exc
    t = threading.Thread(target=reader, args=(p.stdout,), daemon=True)
    t.start()
    late, looked = False, 0.0
    try:
        while p.poll() is None:
            check()
            if time.monotonic() - looked > 1:
                looked = time.monotonic()
                seen.update((c.pid, c) for c in descendants(p.pid))
                show(text())
            if time.monotonic() - start > timeout:
                late = True
                break
            time.sleep(0.05)
    finally:
        end_tree(p, seen.values())
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        t.join(timeout=3)
        if not t.is_alive():
            p.stdout.close()
    return {"code": p.returncode, "log": text(), "seconds": round(time.monotonic() - start, 1), "late": late}


def shorten(text, size=SHOWN):
    """Début et fin : l'erreur est presque toujours en bas, la commande en cause en haut."""
    return text if len(text) <= size else text[:size // 4] + "\n[…]\n" + text[-size * 3 // 4:]


def tracked(folder, work):
    """Fait ``work`` et note dans le dossier ce qui a changé, même si on arrête en route."""
    folder.before_command()
    try:
        r = work()
    except BaseException:
        folder.after_command()
        raise
    return r, folder.after_command()


def report(r, changed, delay):
    head = f"Arrêtée après {delay} s : trop longue. Donne « delai » si c'est normal." if r["late"] else "Réussie (code 0)" if r["code"] == 0 else f"ÉCHEC (code {r['code']})"
    return f"{head}, {r['seconds']} s\n{shorten(r['log'].strip()) or '(rien affiché)'}" + (f"\n{changed}" if changed else "")


def command_tools(folder, run):
    def argv(arguments):
        return resolve(folder, arguments.get("commande"))

    def key(arguments):
        return "commande : " + str(arguments.get("commande", "")).strip()

    def do(commande, delai=120, **_):
        try:
            delay = min(900, max(5, int(delai)))
        except (TypeError, ValueError):
            delay = 120
        r, changed = tracked(folder, lambda: execute(resolve(folder, commande), folder.root, delay, run.check))
        return report(r, changed, delay)

    def why(arguments):
        return "" if key(arguments) in run.data.get("allowed", []) else "Atlas veut lancer cette commande dans le dossier. Elle tourne avec tes droits sur ce PC : lis-la avant d'accepter."

    tool = Tool("lancer_commande", "commandes", "commande", "lance un programme du PC dans le dossier (tests, compilation, git…), un seul à la fois, et rend sa sortie. Pour tous les tests d'un projet Python : python -m unittest",
                do, {"commande": "programme et arguments, sans && ni |", "delai?": "secondes au plus, 120 par défaut"}, label="Lancer une commande", why=why, key=key)
    clean = tool.clean

    def checked(data):
        """Une commande impossible est refusée tout de suite, sans déranger la personne."""
        out = clean(data)
        argv(out)
        return out
    tool.clean = checked
    return [tool]
