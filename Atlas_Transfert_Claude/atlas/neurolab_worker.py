"""Fusion de deux IA compatibles (v0.33.0). Programme séparé : une erreur ou un manque de mémoire ne touche pas Atlas.

Usage : python neurolab_worker.py <bibliothèques> <ia A> <ia B> <sortie> <part de B> <moyenne|arc>
Lit les deux fichiers GGUF tableau par tableau, sans charger les IA entières, et écrit une IA en 16 bits. N'exécute aucun code venu d'un modèle.
Une ligne JSON par étape sur la sortie : {"progress": 0.4} ou {"error": "…"}.
"""
import hashlib
import json
import sys


def say(**data):
    print(json.dumps(data, ensure_ascii=False), flush=True)


def words(reader, name):
    """Empreinte d'une liste du vocabulaire."""
    field, h = reader.fields.get(name), hashlib.sha256()
    for i in field.data if field else ():
        h.update(field.parts[i].tobytes() + b"\0")
    return h.hexdigest()


def mix(np, a, b, part, method):
    if method == "arc":
        flat_a, flat_b = a.ravel(), b.ravel()
        size_a, size_b = float(np.linalg.norm(flat_a)), float(np.linalg.norm(flat_b))
        if size_a > 0 and size_b > 0:
            cos = float(np.clip(np.dot(flat_a, flat_b) / (size_a * size_b), -1, 1))
            angle = float(np.arccos(cos))
            if angle > 1e-3 and cos > -0.999:
                s = float(np.sin(angle))
                return a * np.float32(np.sin((1 - part) * angle) / s) + b * np.float32(np.sin(part * angle) / s)
    return a * np.float32(1 - part) + b * np.float32(part)


def main():
    libs, first, second, out, part, method = sys.argv[1:7]
    sys.path.insert(0, libs)
    import numpy as np
    from gguf import GGMLQuantizationType as Q, GGUFReader, GGUFValueType, GGUFWriter, LlamaFileType, quants
    part = float(part)
    a, b = GGUFReader(first), GGUFReader(second)
    arch = a.fields["general.architecture"].contents()
    if arch != b.fields["general.architecture"].contents():
        raise ValueError("Ces deux IA n'ont pas la même architecture.")
    if words(a, "tokenizer.ggml.tokens") != words(b, "tokenizer.ggml.tokens"):
        raise ValueError("Ces deux IA n'ont pas le même vocabulaire : leur mélange écrirait n'importe quoi.")
    other = {t.name: t for t in b.tensors}
    shape = lambda t: tuple(int(x) for x in t.shape)
    squeeze = lambda t: tuple(x for x in shape(t) if x != 1)
    if {t.name: squeeze(t) for t in a.tensors} != {n: squeeze(t) for n, t in other.items()}:
        raise ValueError("Ces deux IA n'ont pas les mêmes couches ou les mêmes dimensions.")
    writer = GGUFWriter(out, arch)
    for field in a.fields.values():
        if field.name == "general.architecture" or field.name.startswith("GGUF."):
            continue
        kind = field.types[0]
        value = int(LlamaFileType.MOSTLY_F16) if field.name == "general.file_type" else field.contents()
        writer.add_key_value(field.name, value, kind, field.types[-1] if kind == GGUFValueType.ARRAY else None)
    plan = []
    for t in a.tensors:
        dims = tuple(reversed(shape(t)))
        target = np.float32 if len([x for x in dims if x != 1]) < 2 else np.float16
        plan.append((t, dims, target))
        writer.add_tensor_info(t.name, dims, np.dtype(target), int(np.prod(dims)) * np.dtype(target).itemsize,
                               raw_dtype=Q.F32 if target is np.float32 else Q.F16)
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_ti_data_to_file()
    total, done, last = sum(int(t.n_elements) for t, _, _ in plan), 0, -1
    for t, dims, target in plan:
        x = quants.dequantize(t.data, t.tensor_type).astype(np.float32).reshape(dims)
        y = quants.dequantize(other[t.name].data, other[t.name].tensor_type).astype(np.float32).reshape(dims)
        z = mix(np, x, y, part, method)
        if not np.isfinite(z).all():
            raise ValueError("Un des fichiers contient des valeurs invalides.")
        writer.write_tensor_data(np.clip(z, -65504, 65504).astype(target) if target is np.float16 else z)
        done += int(t.n_elements)
        if int(100 * done / total) != last:
            last = int(100 * done / total)
            say(progress=done / total)
    writer.close()
    say(done=True)


if __name__ == "__main__":
    try:
        main()
    except (ImportError, ValueError, KeyError, OSError, MemoryError, IndexError) as exc:
        say(error=str(exc) or type(exc).__name__)
        sys.exit(1)
