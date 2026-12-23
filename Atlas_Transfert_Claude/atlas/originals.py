"""Fichiers d'origine des IA (v0.28.0) : chaque IA rangée telle que son éditeur l'a publiée, sous son vrai nom, dans un dossier choisi.

Ollama garde les poids tels quels, mais sous un nom illisible (« sha256-… »). Sur le même disque, Atlas ajoute seulement un second nom
au même fichier (lien physique) : aucune place en plus. Sur un autre disque ou un NAS, il fait une copie et vérifie son empreinte.
Ces fichiers GGUF s'ouvrent aussi avec llama.cpp, LM Studio ou un autre programme.
"""
import hashlib
import os
import re
import threading
from pathlib import Path

from . import hub as hub_module
from .installation import read, write
from .model_catalog import disk_free, ollama_folder

CONFIG = "originaux_ia.json"
KINDS = {"model": "", "projector": "mmproj-"}


def same_file(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


class Originals:
    def __init__(self, path, engine, hub):
        self.path, self.engine, self.hub = Path(path), engine, hub
        self.lock = threading.Lock()
        self.job = {"active": False, "text": "", "progress": 0}
        engine.originals = self

    def config(self):
        c = read(self.path, CONFIG)
        return {"folder": c.get("folder") or str(Path.home() / "IA d'Atlas"), "auto": c.get("auto") is True, "files": c.get("files") or {}}

    def _save(self, **changes):
        write(self.path, CONFIG, {**self.config(), **changes})

    def configure(self, folder, auto):
        target = Path(str(folder or "").strip()).expanduser()
        if not target.is_absolute():
            raise ValueError("Écris le chemin complet du dossier, par exemple D:\\IA.")
        if ollama_folder() in [target, *target.parents]:
            raise ValueError("Choisis un dossier en dehors de celui d'Ollama.")
        try:
            target.mkdir(parents=True, exist_ok=True)
            probe = target / ".essai-atlas"
            probe.write_bytes(b"ok")
            probe.unlink()
        except OSError as exc:
            raise ValueError(f"Atlas ne peut pas écrire dans ce dossier ({exc.strerror or exc}).") from exc
        self._save(folder=str(target), auto=auto is True)

    def files(self, name):
        """Fichiers d'origine de cette IA encore présents : [{path, gb, linked}]."""
        out = []
        for f in self.config()["files"].get(name, []):
            p = Path(f["path"])
            if p.is_file():
                out.append({"path": str(p), "gb": round(p.stat().st_size / 1e9, 1), "linked": same_file(p, self._blob(f["digest"]))})
        return out

    def view(self):
        c = self.config()
        return {"folder": c["folder"], "auto": c["auto"], "job": dict(self.job), "files": {n: self.files(n) for n in c["files"]}}

    # ------------------------------------------------------------------ rangement
    @staticmethod
    def _blob(digest):
        return ollama_folder() / "blobs" / str(digest).replace(":", "-")

    def _names(self, name, wanted):
        """{empreinte: nom publié}. Hugging Face donne le vrai nom ; Ollama n'en publie pas, Atlas reprend alors celui de l'IA."""
        host, owner, model, tag = hub_module.split(name)
        names = {}
        if host:
            for s in self.hub.info(f"{owner}/{model}").get("siblings") or []:
                sha = (s.get("lfs") or {}).get("sha256")
                if sha and "sha256:" + sha in wanted:
                    names.setdefault("sha256:" + sha, s["rfilename"].rsplit("/", 1)[-1])
        for digest, kind in wanted.items():
            names.setdefault(digest, KINDS[kind] + re.sub(r"\.gguf$", "", f"{model}-{tag}", flags=re.I) + ".gguf")
        return {d: re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", n) for d, n in names.items()}

    def keep(self, name):
        """Lance le rangement en arrière-plan."""
        if name not in {m["name"] for m in self.engine.installed_ollama()}:
            raise ValueError("Cette IA n'est plus installée.")
        with self.lock:
            if self.job["active"]:
                raise ValueError("Un rangement est déjà en cours.")
            self.job = {"active": True, "name": name, "text": f"Rangement de {name}…", "progress": 0}
        threading.Thread(target=self._work, args=(name,), daemon=True).start()

    def _work(self, name):
        try:
            files = self.store(name)
            linked = all(same_file(f["path"], self._blob(f["digest"])) for f in files)
            text = f"{name} est rangée dans {Path(files[0]['path']).parent}." + (" Aucune place en plus : c'est le même fichier." if linked else " C'est une copie vérifiée.")
            self.job = {"active": False, "name": name, "text": text, "progress": 100}
        except (OSError, ValueError) as exc:
            self.job = {"active": False, "name": name, "text": f"Échec : {exc}", "progress": 0}

    def store(self, name):
        manifest = hub_module.local_manifest(name)
        if not manifest:
            raise ValueError("Atlas ne trouve pas la fiche de cette IA dans le dossier d'Ollama.")
        wanted = {}
        for x in manifest.get("layers") or []:
            kind = str(x.get("mediaType", "")).rsplit(".", 1)[-1]
            if kind in KINDS and re.fullmatch(r"sha256:[0-9a-f]{64}", str(x.get("digest"))):
                wanted[x["digest"]] = kind
        if "model" not in wanted.values():
            raise ValueError("Cette IA n'a pas de fichier de poids à ranger.")
        host, owner, model, _ = hub_module.split(name)
        folder = Path(self.config()["folder"]) / ("ollama" if not host else "") / ("" if owner == "library" else owner) / model
        folder.mkdir(parents=True, exist_ok=True)
        done = []
        for digest, file in self._names(name, wanted).items():
            source, target = self._blob(digest), folder / file
            if not source.is_file():
                raise ValueError("Le fichier de cette IA manque dans le dossier d'Ollama.")
            if not same_file(source, target):
                self._place(source, target, digest)
            done.append({"path": str(target), "digest": digest})
        self._save(files={**self.config()["files"], name: done})
        return done

    def _place(self, source, target, digest):
        """Second nom du même fichier si possible, sinon copie vérifiée. Une version précédente n'est remplacée qu'à la fin."""
        part = target.with_name(target.name + ".partiel")
        part.unlink(missing_ok=True)
        try:
            os.link(source, part)
        except OSError:
            size = source.stat().st_size
            if disk_free(target.parent) < size / 1e9 * 1.02 + 1:
                raise ValueError(f"Pas assez de place dans ce dossier : il faut {size / 1e9:.1f} Go.") from None
            check, done = hashlib.sha256(), 0
            try:
                with source.open("rb") as a, part.open("wb") as b:
                    while chunk := a.read(8 << 20):
                        b.write(chunk)
                        check.update(chunk)
                        done += len(chunk)
                        self.job = {**self.job, "progress": done * 100 // size, "text": f"Copie de {target.name}…"}
                if "sha256:" + check.hexdigest() != digest:
                    raise ValueError("Le fichier d'Ollama est abîmé : son empreinte ne correspond pas. Réinstalle cette IA.")
            except (OSError, ValueError):
                part.unlink(missing_ok=True)
                raise
        os.replace(part, target)

    def after_install(self, name):
        """Après une installation ou une mise à jour réussie, si la case est cochée ou si l'IA était déjà rangée."""
        c = self.config()
        if c["auto"] or name in c["files"]:
            try:
                self.keep(name)
            except ValueError:
                pass

    def forget(self, name, delete=False):
        """IA supprimée. Le fichier d'origine reste, sauf demande explicite."""
        files = self.config()["files"]
        rows = files.pop(name, [])
        if delete:
            used = {f["path"] for other in files.values() for f in other}
            for f in rows:
                p = Path(f["path"])
                if f["path"] in used:
                    continue
                p.unlink(missing_ok=True)
                try:
                    p.parent.rmdir()            # seulement s'il est vide
                except OSError:
                    pass
        self._save(files=files)

