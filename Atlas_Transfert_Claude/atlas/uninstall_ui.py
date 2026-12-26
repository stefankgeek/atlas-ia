"""Fenêtre de désinstallation (v0.23.0), avec tkinter : elle marche même si le moteur, le navigateur ou Internet manquent."""
import queue
import threading
from pathlib import Path

from . import mesdonnees as md
from . import uninstall as un

BG, PANEL, TEXT, SOFT, RED, ORANGE = "#f6f1ea", "#fffdf9", "#2b2622", "#6d635a", "#b3261e", "#c8602a"
LABELS = {"garder": "Garder", "exporter": "Exporter puis retirer", "supprimer": "Supprimer"}
HELP = {"garder": "Rien ne bouge. Si tu réinstalles Atlas, il les retrouve tout seul.",
        "exporter": "Copie vérifiée dans le dossier de ton choix, puis retrait de ce PC. Atlas sait la reprendre.",
        "supprimer": "Effacement définitif, sans corbeille."}


def available():
    """Vrai si une fenêtre peut s'ouvrir (tkinter présent et écran accessible)."""
    try:
        import tkinter
        root = tkinter.Tk()
        root.destroy()
        return True
    except Exception:
        return False


class Tip:
    """Infobulle au survol ou au clavier."""

    def __init__(self, widget, text):
        self.widget, self.text, self.box = widget, text, None
        for event in ("<Enter>", "<FocusIn>"):
            widget.bind(event, self.show, add="+")
        for event in ("<Leave>", "<FocusOut>", "<ButtonPress>", "<Destroy>"):
            widget.bind(event, self.hide, add="+")

    def show(self, _=None):
        import tkinter as tk
        if self.box:
            return
        self.box = tk.Toplevel(self.widget)
        self.box.wm_overrideredirect(True)
        self.box.wm_geometry(f"+{self.widget.winfo_rootx()}+{self.widget.winfo_rooty() + self.widget.winfo_height() + 4}")
        tk.Label(self.box, text=self.text, justify="left", wraplength=340, bg=TEXT, fg="white", padx=8, pady=5, font=("Segoe UI", 9)).pack()

    def hide(self, _=None):
        if self.box:
            self.box.destroy()
            self.box = None


class Window:
    def __init__(self, title):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.root = root = tk.Tk()
        root.title(title)
        root.configure(bg=BG)
        width, height = min(860, root.winfo_screenwidth() - 40), min(720, root.winfo_screenheight() - 90)
        root.geometry(f"{width}x{height}+{(root.winfo_screenwidth() - width) // 2}+{max(0, (root.winfo_screenheight() - height) // 2 - 20)}")
        root.minsize(620, 460)
        icon = Path(__file__).resolve().parent.parent / "atlas" / "static" / "atlas.ico"
        try:
            root.iconbitmap(str(icon))
        except tk.TclError:
            pass
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        style.configure("TCheckbutton", background=PANEL)
        style.configure("TRadiobutton", background=PANEL)
        style.map("TCheckbutton", background=[("active", PANEL)])
        style.map("TRadiobutton", background=[("active", PANEL)])
        style.configure("Go.TButton", background=ORANGE, foreground="white", padding=(14, 7))
        style.map("Go.TButton", background=[("disabled", "#d8cfc5"), ("active", "#a94f20")])
        style.configure("TButton", padding=(12, 6))
        self.messages = queue.Queue()
        self.foot = tk.Frame(root, bg=BG)
        self.foot.pack(side="bottom", fill="x", padx=22, pady=14)
        self.head = tk.Label(root, text="", bg=BG, fg=TEXT, font=("Segoe UI Semibold", 17), anchor="w")
        self.head.pack(fill="x", padx=22, pady=(16, 0))
        self.sub = tk.Label(root, text="", bg=BG, fg=SOFT, anchor="w", justify="left", wraplength=width - 60)
        self.sub.pack(fill="x", padx=22, pady=(2, 8))
        self.canvas = tk.Canvas(root, bg=BG, highlightthickness=0)
        bar = ttk.Scrollbar(root, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(fill="both", expand=True, padx=(22, 6))
        self.body = tk.Frame(self.canvas, bg=BG)
        inner = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(inner, width=e.width))
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        root.bind_all("<MouseWheel>", lambda e: self._scroll(-1 if e.delta > 0 else 1))
        root.bind_all("<Button-4>", lambda e: self._scroll(-1))
        root.bind_all("<Button-5>", lambda e: self._scroll(1))

    def _scroll(self, way):
        if self.body.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(way * 2, "units")

    def page(self, title, text):
        for frame in (self.body, self.foot):
            for w in frame.winfo_children():
                w.destroy()
        self.head.configure(text=title)
        self.sub.configure(text=text)
        self.canvas.yview_moveto(0)

    def card(self):
        f = self.tk.Frame(self.body, bg=PANEL, highlightbackground="#e6dccf", highlightthickness=1)
        f.pack(fill="x", pady=4, padx=(0, 6))
        return f

    def text(self, parent, value, color=TEXT, bold=False, **pack):
        label = self.tk.Label(parent, text=value, bg=parent["bg"], fg=color, justify="left", anchor="w", wraplength=700,
                              font=("Segoe UI Semibold" if bold else "Segoe UI", 10 if bold else 9))
        label.pack(**{"fill": "x", "padx": 12, **pack})
        return label

    def button(self, label, command, side="right", main=False, tip=""):
        b = self.ttk.Button(self.foot, text=label, command=command, style="Go.TButton" if main else "TButton")
        b.pack(side=side, padx=(8, 0) if side == "right" else (0, 8))
        if tip:
            Tip(b, tip)
        return b

    def background(self, work, done):
        """Lance ``work(log)`` hors de la fenêtre, qui reste vivante, puis ``done(résultat, erreur)``."""
        def run():
            try:
                self.messages.put(("fin", work(lambda t: self.messages.put(("texte", str(t)))), None))
            except Exception as exc:
                self.messages.put(("fin", None, exc))
        threading.Thread(target=run, daemon=True).start()

        def poll():
            try:
                while True:
                    m = self.messages.get_nowait()
                    if m[0] == "texte":
                        self.line(m[1])
                    else:
                        done(m[1], m[2])
                        return
            except queue.Empty:
                self.root.after(120, poll)
        poll()

    def progress(self, title, text):
        self.page(title, text)
        bar = self.ttk.Progressbar(self.body, mode="indeterminate")
        bar.pack(fill="x", pady=(4, 10), padx=(0, 6))
        bar.start(14)
        self.log = self.tk.Text(self.body, height=16, bg=PANEL, fg=TEXT, relief="flat", wrap="word", font=("Segoe UI", 9), state="disabled")
        self.log.pack(fill="both", expand=True, padx=(0, 6))

    def line(self, text):
        if getattr(self, "log", None) and self.log.winfo_exists():
            self.log.configure(state="normal")
            self.log.insert("end", text + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")


class Chooser(Window):
    """Trois écrans : données, modèles et logiciels, résumé. Rien n'est supprimé ici."""

    def __init__(self, places):
        super().__init__("Désinstaller Atlas IA")
        self.places, self.plan, self.result = places, None, None
        self.root.protocol("WM_DELETE_WINDOW", self.cancel)
        self.busy = False
        self.reload(self.data_page)

    def cancel(self):
        if not self.busy:
            self.root.destroy()

    def reload(self, then, prepare=None):
        self.progress("Un instant…", "Atlas regarde ce qu'il a enregistré et installé sur ce PC. Rien n'est modifié.")

        def work(log):
            if prepare:
                prepare(log)
            return md.inventory(self.places), un.items(self.places)

        def done(result, error):
            if error:
                self.progress("Lecture impossible", str(error))
                self.button("Fermer", self.cancel)
                return
            self.data, self.rows = result
            present = {r["id"] for r in self.rows}
            if self.plan is None:
                self.plan = un.default_plan(self.places, self.rows)
            else:
                self.plan["items"] = [i for i in self.plan["items"] if i in present]
            then()
        self.background(work, done)

    # ------------------------------------------------------------------ 1. données
    def data_page(self):
        tk, ttk = self.tk, self.ttk
        self.page("1 sur 3 · Que faire de tes données ?", "Par défaut, tout est gardé. Choisis pour chaque type : garder, exporter ou supprimer.")
        self.choices = {}
        quick = tk.Frame(self.body, bg=BG)
        quick.pack(fill="x", pady=(0, 4))
        for action, label in (("garder", "Tout garder"), ("exporter", "Tout exporter"), ("supprimer", "Tout supprimer")):
            b = ttk.Button(quick, text=label, command=lambda a=action: self.set_all(a))
            b.pack(side="left", padx=(0, 8))
            Tip(b, HELP[action])
        for row in self.data:
            f = self.card()
            self.text(f, row["label"] + ("   ·   vide" if row["empty"] else f"   ·   {row['size']}" + (f"   ·   {row['detail']}" if row["detail"] else "")), bold=True, pady=(7, 0))
            self.text(f, row["hint"], SOFT)
            var = tk.StringVar(value=self.plan["data"].get(row["id"], "garder"))
            self.choices[row["id"]] = var
            line = tk.Frame(f, bg=PANEL)
            line.pack(fill="x", padx=8, pady=(1, 6))
            for action in un.ACTIONS:
                r = ttk.Radiobutton(line, text=LABELS[action], value=action, variable=var, command=self.data_changed, state="disabled" if row["empty"] else "normal")
                r.pack(side="left", padx=(4, 14))
                Tip(r, HELP[action])
        f = self.export_box = self.card()
        self.text(f, "Dossier d'export", bold=True, pady=(8, 0))
        self.text(f, "Atlas y crée un dossier « Atlas-export » avec la date. Les discussions et souvenirs y sont aussi lisibles sans Atlas. "
                     "S'il contient tes réglages, il contient tes clés : ne le partage pas.", SOFT)
        line = tk.Frame(f, bg=PANEL)
        line.pack(fill="x", padx=12, pady=8)
        self.destination = tk.StringVar(value=self.plan["destination"])
        ttk.Entry(line, textvariable=self.destination).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(line, text="Parcourir…", command=self.browse).pack(side="left")
        self.button("Continuer", self.leave_data, main=True)
        self.button("Annuler", self.cancel, side="left", tip="Ferme cette fenêtre. Atlas reste installé.")
        self.data_changed()

    def set_all(self, action):
        for row in self.data:
            if not row["empty"]:
                self.choices[row["id"]].set(action)
        self.data_changed()

    def data_changed(self):
        self.plan["data"] = {k: v.get() for k, v in self.choices.items()}
        if "exporter" in self.plan["data"].values():
            self.export_box.pack(fill="x", pady=4, padx=(0, 6))
        else:
            self.export_box.pack_forget()

    def browse(self):
        from tkinter import filedialog
        folder = filedialog.askdirectory(parent=self.root, initialdir=self.destination.get(), title="Où copier tes données ?")
        if folder:
            self.destination.set(folder)

    def leave_data(self):
        self.plan["destination"] = self.destination.get().strip()
        if "exporter" in self.plan["data"].values() and not Path(self.plan["destination"] or "?").is_dir():
            return self.warn("Choisis un dossier d'export qui existe.")
        self.items_page()

    def warn(self, text):
        from tkinter import messagebox
        messagebox.showwarning("Désinstaller Atlas IA", text, parent=self.root)

    # ------------------------------------------------------------------ 2. modèles et logiciels
    def items_page(self):
        tk, ttk = self.tk, self.ttk
        self.page("2 sur 3 · Modèles et logiciels", "Coché : désinstallé. Ce qu'Atlas a installé est coché. Ce qui était déjà là, ou dont l'origine est inconnue, reste sauf si tu le coches.")
        self.checks = {}
        for title, kinds in (("Logiciels", ("logiciel",)), ("Modèles d'IA, fichiers d'origine, voix et images Docker", ("modele", "origine", "voix", "base", "dictee", "image"))):
            rows = [r for r in self.rows if r["kind"] in kinds]
            if not rows:
                continue
            self.text(self.body, title, bold=True, padx=2, pady=(8, 0))
            for r in rows:
                f = self.card()
                var = tk.BooleanVar(value=r["id"] in self.plan["items"])
                self.checks[r["id"]] = var
                blocked = r.get("possible") is False
                ttk.Checkbutton(f, text=r["label"] + (f"   ·   {r['size']}" if r["size"] else ""), variable=var, command=self.items_changed,
                                state="disabled" if blocked else "normal").pack(anchor="w", padx=8, pady=(6, 0))
                text = r["text"] + (" Windows demandera l'autorisation." if r["admin"] else "")
                self.text(f, "Désinstallateur introuvable : retire-le depuis les Paramètres de Windows." if blocked else text, SOFT, padx=32, pady=(0, 0 if r["warning"] else 7))
                if r["warning"]:
                    self.text(f, "Attention : " + r["warning"], RED, padx=32, pady=(0, 7))
        if not self.rows:
            self.text(self.body, "Aucun modèle ni logiciel à retirer.", SOFT)
        self.button("Continuer", self.leave_items, main=True)
        self.button("Retour", self.data_page)
        self.button("Annuler", self.cancel, side="left", tip="Ferme cette fenêtre. Atlas reste installé.")
        b = self.button("Revérifier", self.recheck, side="left", tip="Relit ce PC. Si Docker est installé mais arrêté, Atlas le démarre pour voir ce qu'il contient.")
        if not self.rows:
            b.state(["disabled"])

    def items_changed(self):
        self.plan["items"] = [i for i, v in self.checks.items() if v.get()]

    def recheck(self):
        def prepare(log):
            if any(r["id"] == "logiciel:docker" for r in self.rows) and not un.docker_view()["answers"]:
                from .windows_setup import start_docker
                start_docker(lambda: un.docker_view()["answers"], log, wait=120)
        self.reload(self.items_page, prepare)

    def leave_items(self):
        self.items_changed()
        wrong = un.problems(self.plan, self.rows)
        if wrong:
            return self.warn("\n\n".join(wrong))
        self.summary_page()

    # ------------------------------------------------------------------ 3. résumé
    def summary_page(self):
        tk, ttk = self.tk, self.ttk
        self.page("3 sur 3 · Dernière vérification", "Rien n'a encore été supprimé. Relis ces deux listes.")
        goes, stays = un.summary(self.plan, self.rows, self.places)
        for title, lines, color in (("Ce qui part", goes, RED), ("Ce qui reste sur ce PC", stays or ["Rien"], TEXT)):
            f = self.card()
            self.text(f, title, color, bold=True, pady=(8, 2))
            for i, x in enumerate(lines):
                self.text(f, "•  " + x, pady=(0, 8 if i == len(lines) - 1 else 1))
        erased = [r["label"] for r in self.data if self.plan["data"].get(r["id"]) == "supprimer" and not r["empty"]]
        self.agree = tk.BooleanVar(value=not erased)
        if erased:
            f = self.card()
            ttk.Checkbutton(f, text="J'ai compris : ces données seront effacées pour toujours (" + ", ".join(erased).lower() + ").", variable=self.agree,
                            command=lambda: self.go.state(["!disabled"] if self.agree.get() else ["disabled"])).pack(anchor="w", padx=8, pady=8)
        exports = "exporter" in self.plan["data"].values()
        self.go = self.button("Exporter puis désinstaller" if exports else "Désinstaller", self.finish, main=True)
        if erased:
            self.go.state(["disabled"])
        self.button("Retour", self.items_page)
        self.button("Annuler", self.cancel, side="left", tip="Ferme cette fenêtre. Atlas reste installé.")

    def finish(self):
        kinds = [k for k, a in self.plan["data"].items() if a == "exporter"]
        if not kinds:
            self.result = self.plan
            self.root.destroy()
            return
        self.busy = True
        self.progress("Export de tes données", "Atlas est fermé, puis chaque fichier est copié et relu. Rien n'est supprimé pour l'instant.")

        def work(log):
            un.close_atlas(self.places, log)
            return md.export(self.places, kinds, self.plan["destination"], log)

        def done(folder, error):
            self.busy = False
            if error:
                self.page("L'export a échoué", f"{error}\n\nRien n'a été supprimé. Choisis un autre dossier ou change tes choix.")
                self.button("Revenir à mes données", self.data_page, main=True)
                self.button("Annuler", self.cancel, side="left")
                return
            self.plan["export"] = str(folder)
            self.result = self.plan
            self.root.destroy()
        self.background(work, done)


def choose(places):
    """Ouvre la fenêtre. Renvoie le plan accepté, ou None si la personne annule."""
    w = Chooser(places)
    w.root.mainloop()
    return w.result


def work(plan, places):
    """Exécute le plan en montrant l'avancement, puis le compte rendu. None si le plan a été refusé."""
    w = Window("Désinstaller Atlas IA")
    state = {"report": None, "done": False}
    w.root.protocol("WM_DELETE_WINDOW", lambda: w.root.destroy() if state["done"] else None)      # pas d'arrêt au milieu
    w.progress("Désinstallation en cours", "Ne ferme pas cette fenêtre. Réponds Oui si Windows demande une autorisation.")

    def done(report, error):
        state.update(report=report, done=True)
        if error:
            w.page("La désinstallation s'est arrêtée", f"{error}\n\nLe programme Atlas reste installé.")
            w.button("Fermer", w.root.destroy, main=True)
            return
        w.page("Presque fini", "Appuie sur « Terminer » : le programme Atlas et ses raccourcis sont retirés juste après.")
        if report["export"]:
            f = w.card()
            w.text(f, "Tes données exportées", bold=True, pady=(8, 0))
            w.text(f, report["export"], pady=(0, 8))
        if any(a == "garder" for a in plan["data"].values()):
            f = w.card()
            w.text(f, "Tes données gardées", bold=True, pady=(8, 0))
            w.text(f, f"{places.data}\nSi tu réinstalles Atlas, il les retrouve tout seul.", pady=(0, 8))
        if report["left"]:
            f = w.card()
            w.text(f, "À retirer toi-même", RED, bold=True, pady=(8, 0))
            w.text(f, "\n".join(report["left"]) + "\nUn redémarrage de Windows aide si un fichier était encore utilisé.", pady=(0, 8))
        w.button("Terminer", w.root.destroy, main=True)
    w.background(lambda log: un.execute(plan, places, log), done)
    w.root.mainloop()
    return state["report"]
