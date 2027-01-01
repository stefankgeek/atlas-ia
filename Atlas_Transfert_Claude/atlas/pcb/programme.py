"""Programme d'une carte Arduino, d'un Raspberry Pi Pico ou d'un ESP32, compilé puis exécuté avec le circuit (v0.52.0).

- Le programme est traduit pour la puce par les outils officiels d'Arduino ou d'Espressif, téléchargés une fois, taille et empreinte vérifiées. Il n'est jamais exécuté par le PC lui-même.
- La puce est imitée instruction par instruction dans la page, par avr8js, rp2040js ou esp32-emu (``static/puce.js``). ngspice calcule le reste du circuit.
- Les deux se répondent : la puce donne ses sorties, le circuit rend les tensions de ses entrées, et l'on recommence jusqu'à ce que plus rien ne change.
"""
import base64
import hashlib
import os
import platform
import re
import shutil
import struct
import subprocess
import tempfile
import threading
from pathlib import Path

from . import kicad
from .cartes import BOARDS
from .circuit import CircuitError
from .pieces import PIECES

SITE = "https://downloads.arduino.cc/"
CORE = {"label": "socle d'Arduino", "name": "avr-1.8.8.tar.bz2", "url": SITE + "cores/staging/avr-1.8.8.tar.bz2", "size": 7162150, "sha": "a234c2a43dcd01ce54be665806f183b8e6ec4e966d2e3e0c3358b63023d6390c"}
_GCC = "avr-gcc-7.3.0-atmel3.6.1-arduino7-"
GCC = {system: {"label": "compilateur d'Arduino", "name": _GCC + name, "url": SITE + "tools/" + _GCC + name, "size": size, "sha": sha} for system, name, size, sha in (
    ("windows", "i686-w64-mingw32.zip", 52519412, "a54f64755fff4cb792a1495e5defdd789902a2a3503982e81b898299cf39800e"),
    ("linux", "x86_64-pc-linux-gnu.tar.bz2", 37630618, "bd8c37f6952a2130ac9ee32c53f6a660feb79bee8353c8e289eb60fdcefed91e"))}
DOWNLOAD_MB, DISK_MB = 60, 250
MAX_CODE = 60_000
CHIPS = {"arduino_uno": ("standard", "ARDUINO_AVR_UNO"), "arduino_nano": ("eightanaloginputs", "ARDUINO_AVR_NANO"), "atmega328p": ("standard", "ARDUINO_AVR_UNO")}
FLASH, RAM = 32256, 2048
LIBRARIES = ("EEPROM", "HID", "SPI", "SoftwareSerial", "Wire")
PORTS = {**{f"PD{n}": n for n in range(8)}, **{f"PB{n}": 8 + n for n in range(6)}, **{f"PC{n}": 14 + n for n in range(6)}}
PWM = (3, 5, 6, 9, 10, 11)
# v0.52.0 : Raspberry Pi Pico. Même langage qu'Arduino, avec le socle officiel d'Arduino pour cette puce.
PICOS = {"raspberry_pico": "RASPBERRY_PI_PICO", "raspberry_pico_w": "RASPBERRY_PI_PICO"}
_ARM = "gcc-arm-none-eabi-7-2017-q4-major"
ARM = {system: {"label": "compilateur du Pico", "name": _ARM + name, "url": SITE + "tools/" + _ARM + name, "size": size, "sha": sha} for system, name, size, sha in (
    ("windows", "-win32-arduino1.zip", 131761924, "96dd0091856f4d2eb21046eba571321feecf7d50b9c156f708b2a8b683903382"),
    ("linux", "-linux64.tar.bz2", 99857645, "96a029e2ae130a1210eaa69e309ea40463028eab18ba19c1086e4c2dafe69a6a"))}
MBED = {"label": "socle d'Arduino pour le Pico", "name": "ArduinoCore-mbed-RP2040-4.6.0.tar.bz2", "url": SITE + "cores/staging/ArduinoCore-mbed-RP2040-4.6.0.tar.bz2", "size": 4786766,
        "sha": "90af35c47963706add351b32957214f521b846471c6fe04737c6a59cd37dbc6e"}
# Mémoire de démarrage de la puce (Raspberry Pi, avec une partie sous GPL 2). Elle est téléchargée, jamais livrée avec Atlas.
BOOT = {"label": "démarrage du Pico", "name": "bootrom.ts", "url": "https://raw.githubusercontent.com/wokwi/rp2040js/v1.4.4/demo/bootrom.ts", "size": 50364, "sha": "99f8a1f813ce3aa9415884de3fb6c5b962d3c6fa0394b05413ad3c7b3c39ec62"}
# ESP32 : socle et compilateur officiels d'Espressif. La puce est imitée par esp32-emu, livré avec Atlas.
ESPS = {"esp32": "ESP32_DEV"}
_XT = "xtensa-esp-elf-14.2.0_20260121-x86_64-"
_ESPRESSIF = "https://github.com/espressif/"
XTENSA = {system: {"label": "compilateur de l'ESP32", "name": _XT + name, "url": _ESPRESSIF + "crosstool-NG/releases/download/esp-14.2.0_20260121/" + _XT + name, "size": size, "sha": sha} for system, name, size, sha in (
    ("windows", "w64-mingw32.zip", 413859845, "82cbe0353c2e7c96acc8755c854aaa2d93d346c6a378fc692e60b3912c560108"),
    ("linux", "linux-gnu.tar.gz", 334265784, "4e090a6cbf1ff7769684d9a248c9b8bdbe4c0ada098adda54b4c67a91449afa7"))}
ESP_CORE = {"label": "socle d'Arduino pour l'ESP32", "name": "esp32-core-3.3.12.zip", "url": _ESPRESSIF + "arduino-esp32/releases/download/3.3.12/esp32-core-3.3.12.zip", "size": 51102895,
            "sha": "87401004f279a206781e368b66098a8383b7cf87cce7811a6afd0163503fa78f"}
ESP_LIBS = {"label": "système de l'ESP32", "name": "esp32-libs-3.3.12.zip", "url": _ESPRESSIF + "arduino-esp32/releases/download/3.3.12/esp32-libs-3.3.12.zip", "size": 48020175,
            "sha": "4efd0f654c860b018e0ca2f858042ea6a78d8c2d57eef790b0d480d63bb56edc", "without": "espressif__esp_matter"}      # domotique Matter : inutile ici, et ses noms de fichiers sont trop longs pour Windows


def pin_number(kind, name):
    """Numéro Arduino d'une broche (« D9 » -> 9, « SDA/A4 » -> 18, « PB1 » -> 9). None si le programme ne la commande pas."""
    if kind in PICOS:
        return int(m[1]) if (m := re.match(r"GPIO(\d+)", name)) else None
    if kind in ESPS:
        return {"SENSOR_VP": 36, "SENSOR_VN": 39}.get(name, int(m[1]) if (m := re.search(r"IO(\d+)$", name)) else None)
    for part in name.split("/"):
        if m := re.fullmatch(r"D(\d+)", part):
            return int(m[1])
        if m := re.fullmatch(r"A(\d)", part):
            return 14 + int(m[1])
        if kind == "atmega328p" and part in PORTS:
            return PORTS[part]
    return None


def measures(kind, number):
    """Cette broche sait mesurer une tension."""
    return number in (0, 2, 4, 12, 13, 14, 15, 25, 26, 27, *range(32, 40)) if kind in ESPS else number >= (26 if kind in PICOS else 14)


def written(number, kind=""):
    """Comme on l'écrit dans un programme : 9, A0. L'ESP32 garde le numéro de la broche."""
    return str(number) if kind in ESPS or not measures(kind, number) else f"A{number - (26 if kind in PICOS else 14)}"


def pins(circuit, ref):
    """{numéro Arduino: fil} pour cette carte."""
    kind, owner = next(p["type"] for p in circuit["composants"] if p["ref"] == ref), {(r, n): net for net, ends in circuit["liaisons"].items() for r, n in ends}
    out = {}
    for pin in PIECES[kind]["pins"]:
        number, net = pin_number(kind, pin["name"]), owner.get((ref, pin["num"]))
        if number is not None and net:
            out.setdefault(number, net)
    return dict(sorted(out.items()))


def family(kind):
    """« avr », « pico », « esp », ou "" si Atlas ne sait pas exécuter le programme de cette carte."""
    return "avr" if kind in CHIPS else "pico" if kind in PICOS else "esp" if kind in ESPS else ""


def boards(circuit):
    """Repères des cartes dont Atlas sait exécuter le programme."""
    return [p["ref"] for p in circuit["composants"] if family(p["type"])]


# ------------------------------------------------------------------ programme de départ
def uses(bench, ref):
    """[(numéro, fil, « sortie » ou « entree » ou « mesure » ou « messages », ce qui y est relié, rappel interne)]"""
    kind, rows = bench.kind[ref], []
    for number, net in pins(bench.circuit, ref).items():
        if net not in bench.pins.get(ref, {}):
            continue
        near = {r: bench.kind[r] for r, _ in bench.reach(net) if r != ref and bench.kind[r] not in ("resistance", "condensateur")}
        kinds = set(near.values())
        told = ", ".join(f"{r} ({PIECES[k]['label']})" for r, k in near.items()) or "rien de connu"
        mode = "sortie" if ref + "." + net in bench.controls and bench.defaults[ref + "." + net] != "lecture" else "mesure" if measures(kind, number) and kinds & {"photoresistance", "thermistance", "potentiometre"} \
            else "entree" if kinds & {"bouton", "interrupteur"} else "messages" if kinds & {"dht11", "ds18b20", "led_adressable", "expandeur_i2c", "rs485"} | (set(BOARDS) - {kind}) else "libre"
        rows.append((number, net, mode, told, (ref, net) in bench.pullups))
    return rows


def starter(bench, ref):
    """Un programme simple et juste pour ce circuit, écrit sans IA : il fait clignoter les sorties et affiche les entrées."""
    rows = uses(bench, ref)
    outs, ins, reads = ([r for r in rows if r[2] == m] for m in ("sortie", "entree", "mesure"))
    code = [f"// Programme de départ écrit par Atlas pour {bench.circuit['nom']}.", "// Les sorties clignotent et les entrées s'affichent. Change-le, ou demande à ton IA.", ""]
    code += [f"const int {name(net)} = {written(n, bench.kind[ref])};   // {told}" for n, net, _, told, _ in outs + ins + reads]
    code += ["", "void setup() {", "  Serial.begin(9600);"]
    code += [f"  pinMode({name(net)}, OUTPUT);" for _, net, *_ in outs] + [f"  pinMode({name(net)}, {'INPUT_PULLUP' if pull else 'INPUT'});" for _, net, _, _, pull in ins] + ["}", "", "void loop() {"]
    for _, net, *_ in ins + reads:
        code += [f'  Serial.print("{net} : ");', f"  Serial.println({'analogRead' if any(net == r[1] for r in reads) else 'digitalRead'}({name(net)}));"]
    for _, net, *_ in outs:
        code += [f"  digitalWrite({name(net)}, HIGH);", "  delay(500);", f"  digitalWrite({name(net)}, LOW);"]
    return "\n".join([*code, "  delay(500);", "}", ""])


def name(net):
    """Nom de variable tiré du nom du fil. Le préfixe évite les mots déjà pris par Arduino (« LED_BUILTIN », « PWM »…)."""
    return "BROCHE_" + (re.sub(r"\W", "_", net.upper(), flags=re.ASCII) or "X")


# ------------------------------------------------------------------ compilation
WORDS = [(r"'(.+?)' was not declared in this scope", "« {0} » n'existe pas : vérifie l'orthographe, ou déclare-le avant."), (r"expected ',' or ';' before", "il manque « ; » juste avant."), (r"expected '(.+?)' before", "il manque « {0} » juste avant."),
         (r"(?:([\w./-]+)): No such file or directory", "la bibliothèque « {0} » n'est pas livrée avec Atlas."), (r"expected '(.+?)' at end of input", "il manque « {0} » à la fin du programme."),
         (r"redefinition of '(.+?)'", "« {0} » est défini deux fois."), (r"too (few|many) arguments to function '(.+?)'", "mauvais nombre de valeurs données à « {1} »."),
         (r"multiple definition of [`'](.+?)'", "« {0} » existe déjà dans les outils d'Arduino : donne-lui un autre nom."), (r"undefined reference to `(.+?)'", "« {0} » est annoncé mais jamais écrit."), (r"no matching function for call to '(.+?)\(", "« {0} » ne s'utilise pas ainsi."),
         (r"'(?:class )?(\w+)' has no member named '(\w+)'", "« {0} » n'a pas de commande « {1} »."), (r"'(\w+)' does not name a type", "« {0} » n'est pas un type connu.")]


class CodeError(ValueError):
    def __init__(self, problems, raw=""):
        super().__init__(" ".join(problems))
        self.problems, self.raw = problems, raw


def prototypes(code):
    """(position, déclarations) des fonctions utilisées avant d'être écrites, comme le fait l'outil d'Arduino."""
    blank = lambda m: re.sub(r"[^\n]", " ", m[0])
    bare = re.sub(r"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'", blank, code, flags=re.S)
    found, depth, top = [], 0, []
    for c in bare:                                                       # ne garde que le premier niveau : ni corps de fonction, ni classe
        depth -= c == "}"
        top.append(c if depth <= 0 or c == "\n" else " ")
        depth += c == "{"
    top = "".join(top)
    for m in re.finditer(r"^[ \t]*((?:(?:static|inline|const|unsigned|signed|volatile)\s+)*[A-Za-z_]\w*(?:\s*<[^<>;{}]*>)?[\s*&]+)([A-Za-z_]\w*)\s*\(([^;{}()]*)\)\s*\{", top, re.M):
        if m[1].split()[0] not in ("else", "return", "new", "struct", "class", "enum") and m[2] not in ("if", "for", "while", "switch", "setup", "loop") and "=" not in m[3] \
                and not re.search(r"template\s*<[^;{}]*$", top[:m.start(1)]):
            found.append(" ".join(f"{m[1]}{m[2]}({m[3]});".split()))
    first = re.search(r"^[ \t]*(?:(?:static|inline|const|unsigned|signed|volatile)\s+)*[A-Za-z_]\w*(?:\s*<[^<>;{}]*>)?[\s*&]+[A-Za-z_]\w*\s*\([^;{}()]*\)\s*\{", top, re.M)
    return (first.start() if first else 0), found


def explain(text):
    """Erreurs du compilateur, en français, avec le numéro de ligne du programme."""
    out = []
    for line in text.splitlines():
        m = re.search(r"programme\.ino:(\d+)(?::\d+)?:\s*(?:fatal )?error:\s*(.+)", line)
        said = m[2] if m else line if "undefined reference" in line or "multiple definition" in line else ""
        if not said:
            if "will not fit" in line or "overflowed" in line:
                out.append("Le programme est trop gros pour cette puce.")
            continue
        said = said.replace("‘", "'").replace("’", "'")
        told = next((t.format(*f.groups()) for p, t in WORDS if (f := re.search(p, said))), said)
        out.append((f"Ligne {m[1]} : " if m else "") + told)
    return list(dict.fromkeys(out))[:6]


def damaged(text):
    """Un fichier des outils manque : le programme n'y est pour rien."""
    return bool(re.search(r"cannot find (?:-l|\S+\.[ao]\b|crt)|cannot open linker script|cannot execute|CreateProcess|file not recognized|error: [^\n]+: No such file or directory", re.sub(r"(?m)^.*programme\.(?:ino|cpp):\d.*$", "", text)))


class Tools:
    """Outils officiels d'Arduino, rangés dans le dossier des données d'Atlas."""
    family, title, folder, download_mb, disk_mb = "avr", "les outils d'Arduino", "arduino", DOWNLOAD_MB, DISK_MB
    libraries = LIBRARIES
    before = ""                                     # ajouté avant le programme, sans changer ses numéros de ligne

    def __init__(self, path):
        self.root = Path(path) / self.folder
        self.lock = threading.Lock()                                      # deux fenêtres ne préparent pas les mêmes morceaux ensemble
        self.core, self.exe = self.root / "ArduinoCore-avr-1.8.8", ".exe" if os.name == "nt" else ""

    @property
    def ready(self):
        return (self.root / "complet").is_file() and self.tool("gcc").is_file()

    def tool(self, which):
        return self.root / "avr" / "bin" / ("avr-" + which + self.exe)

    @staticmethod
    def archives(system):
        return (GCC[system], CORE) if system in GCC else ()

    def install(self, show, stop=None):
        wanted = self.archives(platform.system().lower()) if platform.machine().lower() in ("amd64", "x86_64") else ()
        if not wanted:
            raise ValueError("Les outils d'Arduino ne sont pas prévus pour ce type d'ordinateur.")
        self.root.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.root.parent).free < (self.disk_mb + 350) * 10 ** 6:
            raise ValueError(f"Il faut {self.disk_mb + 350} Mo libres pour {self.title}.")
        shutil.rmtree(self.root, ignore_errors=True)
        self.root.mkdir()
        for spec in wanted:
            archive = self.root / spec["name"]
            kicad.fetch(spec, archive, show, stop)
            show(f"Rangement : {self.title}…")
            if archive.suffix != ".ts":
                kicad.extract(archive, self.root, spec.get("without", ""))
                archive.unlink()
        (self.root / "complet").write_text("1", encoding="ascii")

    def _run(self, args, folder):
        try:
            done = subprocess.run([str(a) for a in args], cwd=folder, capture_output=True, timeout=120, creationflags=kicad.NO_WINDOW | kicad.LOW, env={**os.environ, "LC_ALL": "C", "LANG": "C"})
        except subprocess.TimeoutExpired:
            raise ValueError("La traduction du programme a pris trop de temps.") from None
        except OSError as exc:
            raise ValueError(f"Les outils d'Arduino ne se lancent pas : réinstalle-les. (Détail : {str(exc)[:160]})") from None
        return done.returncode, done.stderr.decode("utf-8", "replace") + done.stdout.decode("utf-8", "replace")

    def _broken(self, text):
        """Outils abîmés : ils ne sont plus « prêts », donc l'atelier propose à nouveau de les installer."""
        (self.root / "complet").unlink(missing_ok=True)
        return ValueError(f"Ton programme n'est pas en cause : il manque un fichier dans {self.title}. Réinstalle-les avec le bouton « Installer ». (Détail : " + " ".join(text.split())[-200:] + ")")

    def _flags(self, kind):
        variant, board = CHIPS[kind]
        core = os.path.relpath(self.core, self.root)
        up = lambda *parts: "-I" + str(self.root.joinpath(core, *parts))
        return ["-c", "-g0", "-Os", "-w", "-ffunction-sections", "-fdata-sections", "-flto", "-fno-fat-lto-objects", "-mmcu=atmega328p", "-DF_CPU=16000000L", "-DARDUINO=10819", "-D" + board, "-DARDUINO_ARCH_AVR",
                up("cores", "arduino"), up("variants", variant), *(up("libraries", x, "src") for x in LIBRARIES)]

    @staticmethod
    def _speech(path):
        return ["-x", "assembler-with-cpp"] if path.suffix == ".S" else ["-std=gnu11"] if path.suffix == ".c" else ["-std=gnu++11", "-fpermissive", "-fno-exceptions", "-fno-threadsafe-statics"]

    def _objects(self, kind, sources, label):
        """Morceaux d'Arduino déjà traduits, gardés d'une fois sur l'autre."""
        folder = self.root / "traduits" / (({**PICOS, **ESPS}.get(kind) or CHIPS[kind][0]) + "-" + label)
        with self.lock:
            if not (folder / "fait").is_file():
                shutil.rmtree(folder, ignore_errors=True)
                folder.mkdir(parents=True)
                for s in sources:
                    code, text = self._run([self.tool("gcc" if s.suffix != ".cpp" else "g++"), *self._flags(kind), *self._speech(s), s, "-o", folder / (s.name + ".o")], folder)
                    if code and damaged(text):
                        raise self._broken(text)
                    if code:
                        raise ValueError(f"Ton programme n'est pas en cause : {self.title} n'ont pas pu être préparés. (Détail : " + " ".join(text.split())[-200:] + ")")
                (folder / "fait").write_text("1", encoding="ascii")
        return sorted(folder.glob("*.o"))

    def compile(self, kind, sketch):
        """Programme traduit pour la puce, ou CodeError avec les lignes à corriger."""
        if not self.ready:
            raise ValueError(f"Installe d'abord {self.title}.")
        sketch = str(sketch).replace("\r\n", "\n")
        if not sketch.strip():
            raise ValueError("Écris d'abord un programme.")
        if len(sketch) > MAX_CODE:
            raise ValueError("Ce programme est trop long pour Atlas.")
        if "\0" in sketch or re.search(r"^\s*#\s*include\s*[<\"](?:[^>\"\n]*\.\.|[/\\]|\w:)|\.\s*inc(?:bin|lude)\b", sketch, re.M):
            raise CodeError(["Un programme ne peut pas lire un autre fichier du PC."])          # il peut venir d'une IA ou d'un site
        where, made = prototypes(sketch)
        line = sketch[:where].count("\n") + 1
        body = '#include <Arduino.h>\n' + self.before + '#line 1 "programme.ino"\n' + sketch[:where] + "\n" + "".join(x + "\n" for x in made) + f'#line {line} "programme.ino"\n' + sketch[where:] + "\n"
        core = self._base(kind)
        for lib in self.libraries:
            if re.search(rf"^\s*#\s*include\s*[<\"]{lib}\.h", sketch, re.M):
                core += self._objects(kind, self._library(lib), lib)
        with tempfile.TemporaryDirectory(prefix="atlas-arduino-", dir=self.root) as tmp:
            folder = Path(tmp)
            (folder / "programme.cpp").write_text(body, encoding="utf-8")
            code, text = self._run([self.tool("g++"), *self._flags(kind), *self._speech(Path("programme.cpp")), "programme.cpp", "-o", "programme.o"], folder)
            if not code:
                code, text = self._link(kind, core, folder)
            if code and damaged(text):
                raise self._broken(text)
            if code:
                raise CodeError(explain(text) or ["Le programme ne peut pas être traduit. (Détail : " + " ".join(text.split())[-200:] + ")"], text[-3000:])
            return self._made(folder)

    def _base(self, kind):
        return self._objects(kind, sorted(x for x in (self.core / "cores" / "arduino").iterdir() if x.suffix in (".c", ".cpp", ".S")), "base")

    def _library(self, name):
        return sorted(x for x in (self.core / "libraries" / name / "src").rglob("*") if x.suffix in (".c", ".cpp", ".S"))

    def _link(self, kind, core, folder):
        return self._run([self.tool("gcc"), "-w", "-Os", "-flto", "-fuse-linker-plugin", "-Wl,--gc-sections", "-mmcu=atmega328p", "-o", "programme.elf", "programme.o", *core, "-lm"], folder)

    def _made(self, folder):
        self._run([self.tool("objcopy"), "-O", "ihex", "-R", ".eeprom", "programme.elf", "programme.hex"], folder)
        _, sizes = self._run([self.tool("size"), "programme.elf"], folder)
        numbers = [int(x) for x in re.findall(r"^\s*(\d+)\s+(\d+)\s+(\d+)", sizes, re.M)[0]]
        flash, ram = numbers[0] + numbers[1], numbers[1] + numbers[2]
        if flash > FLASH or ram > RAM:
            raise CodeError(["Le programme est trop gros pour cette puce : " + (f"{flash} octets sur {FLASH}." if flash > FLASH else f"{ram} octets de mémoire vive sur {RAM}.")])
        return {"hex": (folder / "programme.hex").read_text(encoding="ascii"), "flash": flash, "ram": ram}


class PicoTools(Tools):
    """Outils officiels d'Arduino pour la puce RP2040 du Raspberry Pi Pico."""
    family, title, folder, download_mb, disk_mb = "pico", "les outils du Pico", "arduino-pico", 140, 600
    libraries = ("SPI", "Wire")

    def __init__(self, path):
        super().__init__(path)
        self.core = self.root / "ArduinoCore-mbed"

    @staticmethod
    def archives(system):
        return (ARM[system], MBED, BOOT) if system in ARM else ()

    def tool(self, which):
        return next((p for p in (self.root / _ARM / "bin" / ("arm-none-eabi-" + which + self.exe), self.root / "bin" / ("arm-none-eabi-" + which + self.exe)) if p.is_file()), self.root / "absent")

    def _variant(self, kind):
        return self.core / "variants" / PICOS[kind]

    def _flags(self, kind):
        base, variant = self.core / "cores" / "arduino", self._variant(kind)
        return ["-c", "-g0", "-w", "-nostdlib", "-mcpu=cortex-m0plus", "-DARDUINO=10819", "-DARDUINO_" + PICOS[kind], "-DARDUINO_ARCH_MBED_RP2040", "-DARDUINO_ARCH_MBED", "-DARDUINO_ARCH_RP2040",
                f"-I{base}", f"-I{variant}", *(f"-I{self.core / 'libraries' / x}" for x in self.libraries), f"-I{base / 'api' / 'deprecated'}", f"-I{base / 'api' / 'deprecated-avr-comp'}",
                f"-iprefix{base}", f"@{variant / 'includes.txt'}"]

    def _speech(self, path):
        variant = self._variant("raspberry_pico")
        return ["-x", "assembler-with-cpp"] if path.suffix == ".S" else [f"@{variant / 'defines.txt'}", f"@{variant / ('cflags.txt' if path.suffix == '.c' else 'cxxflags.txt')}"]

    def _base(self, kind):
        found = [x for part in (self.core / "cores" / "arduino", self._variant(kind)) for x in part.rglob("*") if x.suffix in (".c", ".cpp", ".S") and "libs" not in x.relative_to(part).parts]
        return self._objects(kind, sorted(found), "base")

    def _library(self, name):
        return sorted((self.core / "libraries" / name).glob("*.cpp"))

    def _link(self, kind, core, folder):
        variant = self._variant(kind)
        code, text = self._run([self.tool("g++"), "-E", "-P", "-x", "c", variant / "linker_script.ld", "-o", "carte.ld"], folder)
        return (code, text) if code else self._run([self.tool("g++"), "-Wl,--gc-sections", "-w", "-Wl,--as-needed", f"@{variant / 'ldflags.txt'}", "-Tcarte.ld", "--specs=nosys.specs", "-o", "programme.elf", "programme.o",
                                                    "-Wl,--whole-archive", *core, variant / "libs" / "libmbed.a", "-Wl,--no-whole-archive", "-Wl,--start-group", "-lstdc++", "-lsupc++", "-lm", "-lc", "-lgcc", "-lnosys", "-Wl,--end-group"], folder)

    def _made(self, folder):
        self._run([self.tool("objcopy"), "-O", "binary", "programme.elf", "programme.bin"], folder)
        words = re.findall(r"0x[0-9a-fA-F]{1,8}", (self.root / BOOT["name"]).read_text(encoding="utf-8").split("[", 1)[1])
        raw = (folder / "programme.bin").read_bytes()
        return {"bin": base64.b64encode(raw).decode(), "demarrage": base64.b64encode(b"".join(int(x, 16).to_bytes(4, "little") for x in words)).decode(), "flash": len(raw)}


class EspTools(Tools):
    """Outils officiels d'Espressif pour l'ESP32. Le programme démarre avec le vrai système de la puce : chargeur, table des zones, puis programme."""
    family, title, folder, download_mb, disk_mb = "esp", "les outils de l'ESP32", "arduino-esp32", 514, 1700
    libraries = ("SPI", "Wire", "EEPROM")
    # Début du programme, mode de chaque broche et sorties modulées sont notés en mémoire, où la puce imitée les lit (puce.js connaît cette disposition).
    before = """extern "C" {
struct { uint32_t debut; uint8_t modes[40]; uint32_t niveau[16]; uint8_t finesse[8]; uint16_t dac[2]; } volatile atlas_vu;
void __pinMode(uint8_t, uint8_t); bool __dacWrite(uint8_t, uint8_t); bool __dacDisable(uint8_t);
int __real_ledc_set_duty(int, int, uint32_t); int __real_ledc_timer_config(const int *); int __real_ledc_set_fade_time_and_start(int, int, uint32_t, uint32_t, int);
void pinMode(uint8_t p, uint8_t m) { __pinMode(p, m); if (p < 40) atlas_vu.modes[p] = m; }
bool dacWrite(uint8_t p, uint8_t v) { if (p == 25 || p == 26) atlas_vu.dac[p - 25] = 256 + v; return __dacWrite(p, v); }
bool dacDisable(uint8_t p) { if (p == 25 || p == 26) atlas_vu.dac[p - 25] = 0; return __dacDisable(p); }
int __wrap_ledc_set_duty(int g, int c, uint32_t v) { atlas_vu.niveau[(g * 8 + c) & 15] = v; return __real_ledc_set_duty(g, c, v); }
int __wrap_ledc_set_fade_time_and_start(int g, int c, uint32_t v, uint32_t ms, int w) { atlas_vu.niveau[(g * 8 + c) & 15] = v; return __real_ledc_set_fade_time_and_start(g, c, v, ms, w); }
int __wrap_ledc_timer_config(const int *t) { atlas_vu.finesse[(t[0] * 4 + t[2]) & 7] = t[1]; return __real_ledc_timer_config(t); }
}
void initVariant() { atlas_vu.debut = 1; }
"""
    zones = (("nvs", 1, 2, 0x9000, 0x5000), ("otadata", 1, 0, 0xE000, 0x2000), ("app0", 0, 0x10, 0x10000, 0x140000), ("app1", 0, 0x11, 0x150000, 0x140000), ("spiffs", 1, 0x82, 0x290000, 0x160000),
             ("coredump", 1, 3, 0x3F0000, 0x10000))

    def __init__(self, path):
        super().__init__(path)
        self.core, self.sdk = self.root / "esp32-core-3.3.12", self.root / "esp32-libs"

    @staticmethod
    def archives(system):
        return (XTENSA[system], ESP_CORE, ESP_LIBS) if system in XTENSA else ()

    def tool(self, which):
        return self.root / "xtensa-esp-elf" / "bin" / ("xtensa-esp32-elf-" + which + self.exe)

    def _flags(self, kind):
        base = self.core / "cores" / "esp32"
        return ["-c", "-DF_CPU=240000000L", "-DARDUINO=10819", "-DARDUINO_" + ESPS[kind], "-DARDUINO_ARCH_ESP32", f'-DARDUINO_BOARD="{ESPS[kind]}"', '-DARDUINO_VARIANT="esp32"', "-DARDUINO_PARTITION_default",
                '-DARDUINO_HOST_OS="atlas"', '-DARDUINO_FQBN="esp32"', "-DESP32=ESP32", "-DCORE_DEBUG_LEVEL=0", "-DARDUINO_USB_CDC_ON_BOOT=0", f"@{self.sdk / 'flags' / 'defines'}", "-iprefix", (self.sdk / "include").as_posix() + "/",
                f"@{self.sdk / 'flags' / 'includes'}", f"-I{self.sdk / 'dio_qspi' / 'include'}", f"-I{base}", f"-I{self.core / 'variants' / 'esp32'}", *(f"-I{self.core / 'libraries' / x / 'src'}" for x in self.libraries)]

    def _speech(self, path):
        flags = self.sdk / "flags"
        return [*(["-x", "assembler-with-cpp", f"@{flags / 'S_flags'}"] if path.suffix == ".S" else [f"@{flags / ('c_flags' if path.suffix == '.c' else 'cpp_flags')}"]), "-w", "-Os", "-g0"] \
            + (["-DARDUINO_CORE_BUILD"] if path.name != "programme.cpp" else [])

    def _base(self, kind):
        return self._objects(kind, sorted(x for part in ("cores/esp32", "variants/esp32") for x in (self.core / part).rglob("*") if x.suffix in (".c", ".cpp", ".S")), "base")

    def _libs(self):
        """Bibliothèques à relier. Celle laissée de côté à l'installation est encore citée par la liste d'Espressif : elle est retirée."""
        return " ".join(x for x in (self.sdk / "flags" / "ld_libs").read_text(encoding="utf-8").split() if x != "-l" + ESP_LIBS["without"])

    def _link(self, kind, core, folder):
        flags = self.sdk / "flags"
        (folder / "bibliotheques.txt").write_text(self._libs(), encoding="utf-8")
        code, text = self._run([self.tool("gcc-ar"), "cr", "socle.a", *core], folder)
        return (code, text) if code else self._run([self.tool("g++"), *(f"-L{self.sdk / x}" for x in ("lib", "ld", "dio_qspi")), *(f"-Wl,--wrap={x}" for x in ("esp_panic_handler", "esp_bt_mem_release", "esp_bt_controller_mem_release", "ledc_set_duty", "ledc_timer_config", "ledc_set_fade_time_and_start")),
                                                    f"@{flags / 'ld_flags'}", f"@{flags / 'ld_scripts'}", "-Wl,--start-group", "programme.o", "socle.a", "@bibliotheques.txt", "-Wl,--end-group", "-Wl,-EL", "-o", "programme.elf"], folder)

    def _made(self, folder):
        raw = image((folder / "programme.elf").read_bytes())
        if len(raw) > self.zones[2][4]:
            raise CodeError(["Le programme est trop gros pour cette puce."])
        _, names = self._run([self.tool("nm"), "programme.elf"], folder)
        seen = re.search(r"^([0-9a-f]{8}) \w atlas_vu$", names, re.M)
        if not seen:
            raise CodeError(["Atlas ne retrouve pas le début de ce programme."])
        table = b"".join(b"\xaaP" + struct.pack("<BBLL16sL", kind, sub, at, size, name.encode(), 0) for name, kind, sub, at, size in self.zones)
        table += b"\xeb\xeb" + b"\xff" * 14 + hashlib.md5(table).digest()                                  # format fixé par Espressif, pas une protection
        parts = ((0x1000, image((self.sdk / "bin" / "bootloader_dio_40m.elf").read_bytes())), (0x8000, table), (0xE000, (self.core / "tools" / "partitions" / "boot_app0.bin").read_bytes()), (0x10000, raw))
        return {"flash32": [[at, base64.b64encode(x).decode()] for at, x in parts], "vu": int(seen[1], 16), "flash": len(raw)}


def image(elf):
    """Fichier que lit le chargeur de l'ESP32, fait depuis le résultat du compilateur (format d'image d'Espressif)."""
    entry, _, table = struct.unpack_from("<LLL", elf, 24)
    size, count = struct.unpack_from("<HH", elf, 46)
    flash, ram = {}, []
    for k in range(count):
        _, kind, flags, address, offset, length = struct.unpack_from("<LLLLLL", elf, table + k * size)
        if kind not in (1, 14, 15, 16) or not flags & 2 or not address or not length:
            continue
        data = elf[offset:offset + length]
        zone = 0x3F400000 <= address < 0x3F800000 and "donnees" or 0x400D0000 <= address < 0x40400000 and "code"
        if zone:
            flash.setdefault(zone, []).append((address, data))
        else:
            ram.append((address, data))
    blocks = []
    for zone in ("donnees", "code"):
        if rows := sorted(flash.get(zone, [])):
            joined = bytearray()
            for address, data in rows:
                joined += b"\0" * (address - rows[0][0] - len(joined)) + data
            blocks.append((rows[0][0], bytes(joined), True))
    joined = []
    for address, data in sorted(ram):
        if joined and joined[-1][0] + len(joined[-1][1]) == address:
            joined[-1][1] += data
        else:
            joined.append([address, bytearray(data)])
    blocks += [(address, bytes(data), False) for address, data in joined]
    out, number, check_byte = bytearray(24), 0, 0xEF
    for address, data, mapped in blocks:
        data += b"\0" * (-len(data) % 4)
        if mapped and (gap := (address - len(out) - 8) % 0x10000):                                           # la puce lit la mémoire flash par pages de 64 Ko
            gap = (gap - 8) % 0x10000
            out += struct.pack("<LL", 0, gap) + b"\0" * gap
            number += 1
        out += struct.pack("<LL", address, len(data)) + data
        number += 1
        for x in struct.unpack(f"<{len(data) // 4}L", data):
            check_byte ^= x & 255 ^ x >> 8 & 255 ^ x >> 16 & 255 ^ x >> 24
    out[:24] = struct.pack("<BBBBL", 0xE9, number, 2, 0x20, entry) + b"\xee\0\0\0" + b"\0" * 5 + b"\xff\xff" + b"\0" * 4 + b"\x01"
    out += b"\0" * (15 - len(out) % 16) + bytes([check_byte])
    return bytes(out) + hashlib.sha256(out).digest()


FAMILIES = {t.family: t for t in (Tools, PicoTools, EspTools)}


# ------------------------------------------------------------------ échanges avec le circuit
def clean_trace(raw, duration):
    """Ce que la puce a fait d'une broche : [[instant, niveau de 0 à 1, fréquence si la sortie est hachée]]."""
    rows, last = [], -1.0
    for x in raw[:4000] if isinstance(raw, list) else ():
        try:
            t, level, beat = (float(v) for v in (*x, 0)[:3])
        except (TypeError, ValueError):
            continue
        if last < t <= duration and 0 <= level <= 1 and 0 <= beat < 1e7:
            rows.append((t, level, beat))
            last = t
    return rows


# ------------------------------------------------------------------ côté atelier
class CodeSide:
    """Programmes d'un circuit : gardés avec lui, écrits à la main ou par l'IA locale, traduits, puis exécutés avec la simulation."""

    def _code_view(self, p, circuit, bench):
        kept = p.get("programmes") or {}
        need = [self.tools[f] for f in FAMILIES if any(family(bench.kind[r]) == f for r in boards(circuit))]
        return {"pret": all(t.ready for t in need), "outils": [{"famille": t.family, "nom": t.title, "mo": t.download_mb, "disque": t.disk_mb} for t in need if not t.ready],
                "cartes": [{"ref": r, "nom": bench.board(r), "code": kept.get(r) or starter(bench, r), "depart": not kept.get(r),
                            "broches": [{"broche": written(n, bench.kind[r]), "fil": net, "sens": mode, "relie": told} for n, net, mode, told, _ in uses(bench, r)]} for r in boards(circuit)],
                "autres": [bench.board(c["ref"]) for c in circuit["composants"] if c["type"] in BOARDS and not family(c["type"])]}

    def _board(self, p, ref):
        circuit = self._checked(p)
        if ref not in boards(circuit):
            raise ValueError("Atlas ne sait pas encore exécuter le programme de cette carte.")
        return circuit, next(c["type"] for c in circuit["composants"] if c["ref"] == ref)

    def _tools_ready(self, p):
        return all(self.tools[family(c["type"])].ready for c in self._checked(p)["composants"] if family(c["type"]))

    def install_arduino(self, which="avr"):
        tools = self.tools.get(which)
        if not tools:
            raise ValueError("Ces outils n'existent pas.")
        if tools.ready:
            raise ValueError("Ces outils sont déjà installés.")

        def work():
            tools.install(lambda t, *_: self._say(t), self.cancel)
            return f"{tools.title[0].upper()}{tools.title[1:]} sont prêts : tu peux essayer ton programme.", ""
        return self._launch(work, first=f"Téléchargement : {tools.title}…")

    def _keep(self, ident, ref, code):
        with self.lock:
            p = self._load(ident)
            kept = {**(p.get("programmes") or {})}
            if code.strip():
                kept[ref] = code[:MAX_CODE]
            else:
                kept.pop(ref, None)
            p["programmes"] = kept
            self._save(p)

    def save_code(self, ident, ref, code):
        self._free(ident)
        self._board(self._load(ident), ref)
        self._keep(ident, ref, str(code or "").replace("\r\n", "\n"))
        return self.get(ident)

    def compile_code(self, ident, ref):
        """Programme traduit pour la puce, ou la liste de ce qu'il faut corriger."""
        p = self._load(ident)
        circuit, kind = self._board(p, ref)
        try:
            return self.tools[family(kind)].compile(kind, (p.get("programmes") or {}).get(ref) or starter(self._bench(p, circuit), ref))
        except CodeError as exc:
            return {"erreurs": exc.problems}

    def trial(self, ident, data):
        """Un aller-retour : ce que les puces ont fait de leurs broches, puis ce que le circuit en fait."""
        with self.lock:
            self._free()
            found, p, circuit = self._ready(ident)
            chips = data.get("puces") if isinstance(data.get("puces"), dict) else {}
            chips = {r: chips.get(r) for r in boards(circuit) if r in chips}
            if not chips:
                raise ValueError("Aucun programme à essayer.")
            self.cancel.clear()
            self.run, self.running = kicad.Runner(), True
        try:
            if isinstance(data.get("reglages"), dict):
                p["essai"] = {c["id"]: c["valeur"] for c in self._bench({"essai": data["reglages"]}, circuit).view()}
            driven = {}
            for ref, chip in chips.items():
                wired = pins(circuit, ref)
                done = chip if isinstance(chip, dict) else {}
                driven[ref] = {"sorties": {wired[int(n)]: rows for n, raw in (done.get("sorties") or {}).items() if str(n).isdecimal() and int(n) in wired and (rows := clean_trace(raw, 10))},
                               "rappels": [wired[n] for n in done.get("rappels") or [] if isinstance(n, int) and n in wired] if done else None}
            folder = self.folder(ident) / "simulation"
            folder.mkdir(exist_ok=True)
            from . import print_of, simulation
            out = simulation.simulate(circuit, found["ngspice"], self.run, p.get("essai"), folder=folder, driven=driven)
            fed = out.pop("entrees", {})
            if data.get("fini") is True:
                texts = data.get("serie") if isinstance(data.get("serie"), dict) else {}
                out["programme"] = {r: str(texts.get(r) or "")[:20000] for r in chips}
                if data.get("stable") is False:
                    out["notes"] = [*out["notes"], "Le programme et le circuit se répondent sans arrêt : ce résultat est une approche."]
                fresh = self._load(ident)
                fresh.update(simulation={**out, "empreinte": print_of(p["brut"])}, essai=p.get("essai"))
                self._save(fresh)
            level = {r: self._bench(p, circuit).level[r] for r in chips}
            return {"duree": out["duree"], "volts": level, "entrees": {r: {n: fed[r][net] for n, net in pins(circuit, r).items() if net in fed.get(r, {})} for r in chips}}
        finally:
            self.running = False

    def _programmable(self, p):
        try:
            return boards(self._checked(p))
        except CircuitError:
            return []

    def _program(self, ident, text, only=None):
        """L'IA écrit le programme de chaque carte (ou d'une seule). Rend ce qu'il reste à corriger."""
        left = []
        for ref in [only] if only else self._programmable(self._load(ident)):
            p = self._load(ident)
            circuit, kind = self._board(p, ref)
            tools = self.tools[family(kind)]
            build = (lambda code, kind=kind, tools=tools: tools.compile(kind, code)) if tools.ready else None
            code, bad = ask_code(self._ask, self._bench(p, circuit), ref, (p.get("programmes") or {}).get(ref), text, build, self._say)
            self._keep(ident, ref, code)
            left += bad
        return left

    def write_code(self, ident, ref, text):
        text = " ".join(str(text or "").split())[:2000]
        if len(text) < 4:
            raise ValueError("Dis ce que le programme doit faire.")
        self._board(self._load(ident), ref)
        if not self.state.engine.tags():
            raise ValueError("Installe d'abord une IA dans « Catalogue IA », ou écris le programme toi-même.")

        def work():
            left = self._program(ident, text, ref)
            return ("Programme écrit. Relis-le, puis essaie-le." if not left else "Programme écrit, mais il reste à corriger : " + " ".join(left[:3])), ident
        return self._launch(work, project=ident, first="Ton IA écrit le programme…")


def ask_code(ask, bench, ref, old, text, build, say):
    """(programme, problèmes restants). Le programme est traduit après chaque réponse, et les erreurs repartent à l'IA."""
    rows = "\n".join(f"- broche {written(n, bench.kind[ref])}{' (analogWrite possible)' if (n in PWM or bench.kind[ref] not in CHIPS) and mode == 'sortie' else ''} : {mode}, fil {net}, relié à {told}{', bouton vers GND : INPUT_PULLUP, appuyé = LOW' if pull else ''}"
                     for n, net, mode, told, pull in uses(bench, ref))
    system = ("Tu écris un programme Arduino en C++ pour la carte ci-dessous. Commentaires et textes affichés en français.\n"
              f"Carte : {PIECES[bench.kind[ref]]['label']}. Utilise seulement ces broches :\n{rows or '- aucune broche reliée'}\n"
              f"Règles : setup() et loop() obligatoires. Bibliothèques permises : {', '.join(FAMILIES[family(bench.kind[ref])].libraries)}. Préfère millis() à un long delay(). Affiche les mesures avec Serial à 9600.{' analogRead va de 0 à 4095. Ni Wi-Fi ni Bluetooth.' if bench.kind[ref] in ESPS else ''}\n"
              'Réponds SEULEMENT avec un objet JSON : {"programme":"le programme complet"}')
    first = "Demande : " + text + "\n\nProgramme actuel, à modifier :\n" + (old or starter(bench, ref))[:5000]
    question, best, left = first, "", []
    for turn in range(3):
        say("Ton IA écrit le programme…" if not turn else f"Ton IA corrige le programme ({turn + 1}/3)…")
        data = ask(system, question, 2400) or {}
        code = data.get("programme")
        code = "\n".join(map(str, code)) if isinstance(code, list) else str(code or "")
        code = re.sub(r"^\s*```\w*\n|\n?```\s*$", "", code).replace("\r\n", "\n").strip() + "\n"
        if "setup" not in code or "loop" not in code:
            continue
        best, left = code, []
        if not build:
            break
        try:
            build(code)
            break
        except CodeError as exc:
            left = exc.problems
            question = first[:3000] + "\n\nTa réponse précédente :\n" + code[:5000] + "\n\nErreurs du compilateur :\n- " + "\n- ".join(left) + "\nRenvoie le programme complet corrigé."
    if not best:
        raise ValueError("L'IA n'a pas réussi à écrire ce programme. Reformule plus simplement, ou modifie le programme de départ.")
    return best, left
