"""Code QR minimal (v0.36.0) : texte court (134 octets au plus), correction basse. Sert à relier un téléphone ou un appareil."""

DATA = {1: (19, 7), 2: (34, 10), 3: (55, 15), 4: (80, 20), 5: (108, 26), 6: (136, 18)}      # version : (octets utiles, octets de correction par bloc)
BLOCKS = {6: 2}


def _tables():
    exp, log, x = [0] * 512, [0] * 256, 1
    for i in range(255):
        exp[i], log[x] = x, i
        x = x << 1 ^ (0x11D if x & 128 else 0)
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


EXP, LOG = _tables()


def correction(data, n):
    gen = [1]
    for i in range(n):
        new = [0] * (len(gen) + 1)
        for j, g in enumerate(gen):
            new[j] ^= g
            if g:
                new[j + 1] ^= EXP[LOG[g] + i]
        gen = new
    rest = list(data) + [0] * n
    for i in range(len(data)):
        f = rest[i]
        if f:
            for j, g in enumerate(gen):
                if g:
                    rest[i + j] ^= EXP[LOG[f] + LOG[g]]
    return rest[-n:]


def matrix(text):
    """Grille de 0 et de 1 (1 : case sombre), sans la marge."""
    raw = text.encode()
    version = next((v for v, (size, _) in DATA.items() if len(raw) + 2 <= size), None)
    if not version:
        raise ValueError("Texte trop long pour ce code QR.")
    size, ec = DATA[version]
    bits = "0100" + f"{len(raw):08b}" + "".join(f"{b:08b}" for b in raw) + "0000"
    bits = bits[:size * 8].ljust(-(-len(bits[:size * 8]) // 8) * 8, "0")
    data = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    data += [0xEC, 0x11] * size
    data = data[:size]
    count = BLOCKS.get(version, 1)
    parts = [data[i * size // count:(i + 1) * size // count] for i in range(count)]
    words = [w for group in (parts, [correction(p, ec) for p in parts]) for row in zip(*group) for w in row]        # blocs entrelacés
    stream = "".join(f"{b:08b}" for b in words) + "0" * 7
    n = 17 + 4 * version
    m = [[None] * n for _ in range(n)]

    def put(r, c, v):
        if 0 <= r < n and 0 <= c < n:
            m[r][c] = v
    for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                put(r0 + r, c0 + c, int(0 <= r <= 6 and 0 <= c <= 6 and (r in (0, 6) or c in (0, 6) or 2 <= r <= 4 and 2 <= c <= 4)))
    for i in range(8, n - 8):
        m[6][i] = m[i][6] = 1 - i % 2
    if version > 1:
        for r in range(-2, 3):
            for c in range(-2, 3):
                m[n - 7 + r][n - 7 + c] = int(max(abs(r), abs(c)) != 1)
    # Format : correction basse (01), masque 0.
    fmt = 0b01000
    rest = fmt << 10
    for i in range(14, 9, -1):
        if rest >> i & 1:
            rest ^= 0b10100110111 << (i - 10)
    fmt = (fmt << 10 | rest) ^ 0b101010000010010
    for i in range(15):
        b = fmt >> i & 1
        m[i if i < 6 else i + 1 if i < 8 else n - 15 + i][8] = b
        m[8][n - 1 - i if i < 8 else 7 if i == 8 else 14 - i] = b
    m[n - 8][8] = 1
    i, up, c = 0, True, n - 1
    while c > 0:
        if c == 6:
            c -= 1
        for r in range(n - 1, -1, -1) if up else range(n):
            for x in (c, c - 1):
                if m[r][x] is None:
                    m[r][x] = int(stream[i]) ^ int((r + x) % 2 == 0)
                    i += 1
        up, c = not up, c - 2
    return m
