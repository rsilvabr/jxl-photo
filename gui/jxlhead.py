"""Is the picture in a JXL stored without loss? Read from the beginning of the
file, in Python; no picture is decoded and no program is started.

    "lossy"      the colours are XYB: libjxl's own space for lossy pictures
    "lossless"   every pixel value is stored as it is (below)
    ""           not sure: the page says nothing

XYB stands in the header, and jxl-photo's own reader answers that (probe.py). The
other half needs more: "not XYB" is only what jxlinfo calls "(possibly) lossless".
A JPEG packed by another program that threw its reconstruction data away is not XYB
either, and neither is `cjxl -d 0 --modular_lossy_palette` or `--resampling=2`.
So the first frame is looked into (ISO/IEC 18181-1), and "lossless" is said only when
- it is the only frame, a regular one, Modular, neither YCbCr nor made smaller;
- it has no noise, splines, patches or low-frequency frame;
- its values are not divided: every quantiser of its tree is 1;
- its transforms can be undone exactly; a palette over several channels may not be.
A large picture is stored in tiles, and libjxl 0.13 gives each a tree of its own.
The first tile then speaks for all: an encoder divides a whole frame or nothing of it.

Before the frame there may be a colour profile, compressed; it has to be read
through to find where the frame begins, and so has a tree that all tiles share, for
the transforms stand behind it. Both end with a state that must be right (ANS): a
mistake of this reader, or a damaged file, is no word there. A tile's own tree is
not walked: its beginning says which quantisers there are at all, and 3,000 files
have to be asked in seconds. All of it: tests/test_gui_jxlhead.py, on files of cjxl.
"""

READ = 64 << 10                                      # as much of the picture's data as is ever asked for
LONG = 512 << 10                                     # but for the name of a scanner's own profile, which has 200 KB
_ORDER = (1, 2, 3, 4, 0, 5, 17, 6, 16, 7, 8, 9, 10, 11, 12, 13, 14, 15)


class Unsure(ValueError):
    pass


class Bits:
    def __init__(self, data, pos=0):
        self.data, self.pos, self.end = data, pos, len(data) * 8

    def peek(self, n):
        at = self.pos >> 3
        return int.from_bytes(self.data[at:at + 8], "little") >> (self.pos & 7) & ((1 << n) - 1)

    def take(self, n):                               # up to 56 at once
        v = self.peek(n)
        self.pos += n
        if self.pos > self.end:
            raise Unsure("cut short")
        return v

    def u32(self, *ways):
        """Each way: a number, or (bits, offset)."""
        w = ways[self.take(2)]
        return w if isinstance(w, int) else self.take(w[0]) + w[1]

    def u64(self):
        s = self.take(2)
        if s < 3:
            return 0 if not s else self.take(4) + 1 if s == 1 else self.take(8) + 17
        v, shift = self.take(12), 12
        while self.take(1):
            if shift == 60:
                return v | self.take(4) << 60
            v |= self.take(8) << shift
            shift += 8
        return v

    def align(self):
        n = -self.pos % 8
        if n and self.take(n):
            raise Unsure("padding that is not empty")

    def small(self):
        """0 to 255, short for small ones."""
        if not self.take(1):
            return 0
        n = self.take(3)
        return self.take(n) + (1 << n)


# --- numbers as they are packed (C.2) ------------------------------------------------------

def _uint_config(b, log_alpha):
    split = b.take(log_alpha.bit_length())
    msb = lsb = 0
    if split != log_alpha:
        msb = b.take(split.bit_length())
        if msb > split:
            raise Unsure("uint config")
        lsb = b.take((split - msb).bit_length())
        if msb + lsb > split:
            raise Unsure("uint config")
    return split, msb, lsb


# how many bits, which number: the fixed code of the logarithms, by its lowest seven bits
_LOGS = {}
for _code, _len, _n in ((0, 3, 10), (2, 3, 7), (4, 3, 6), (5, 3, 8), (6, 3, 9), (3, 4, 3), (7, 4, 5), (9, 4, 4), (11, 4, 1), (15, 4, 2),
                        (17, 5, 0), (33, 6, 11), (1, 7, 12), (65, 7, 13)):
    for _x in range(_code, 128, 1 << _len):
        _LOGS[_x] = _len, _n


def _histogram(b):
    """How often each symbol comes, of 4096. (Some thirty of them in a file: the
    longest part reads from a piece taken at once.)"""
    if b.take(1):                                    # one or two symbols
        two = b.take(1)
        s = [b.small() for _ in range(two + 1)]
        counts = [0] * (max(s) + 1)
        if not two:
            counts[s[0]] = 4096
        else:
            if s[0] == s[1]:
                raise Unsure("histogram")
            counts[s[0]] = b.take(12)
            counts[s[1]] = 4096 - counts[s[0]]
        return counts
    if b.take(1):                                    # all alike
        n = b.small() + 1
        return [4096 // n + (i < 4096 % n) for i in range(n)]
    log = 0
    while log < 3 and b.take(1):
        log += 1
    shift = (b.take(log) | 1 << log) - 1
    if shift > 13:
        raise Unsure("histogram")
    n = b.small() + 3
    logs, same, most, at, i, table = [0] * n, {}, -1, -1, 0, _LOGS
    start = b.pos >> 3
    bits, used = int.from_bytes(b.data[start:start + 256], "little"), b.pos & 7      # at most 7 bits for each of 258
    while i < n:
        k, v = table[bits >> used & 127]
        used += k
        logs[i] = v
        if v == 13:
            b.pos = (start << 3) + used
            run = b.small()
            used = b.pos - (start << 3)
            same[i] = run + 5
            i += run + 4
            continue
        if v > most:
            most, at = v, i
        i += 1
    b.pos = (start << 3) + used
    if b.pos > b.end:
        raise Unsure("cut short")
    if at < 0 or at + 1 < n and logs[at + 1] == 13:
        raise Unsure("histogram")
    counts, left, before = [0] * n, 0, 0
    for i in range(n):
        if i in same:
            left, before = same[i] - 1, counts[i - 1] if i else 0
        if left > 0:
            counts[i] = before
            left -= 1
        elif i != at and logs[i]:
            k = logs[i] - 1
            if not k:
                counts[i] = 1
            else:
                few = max(0, min(k, shift - ((12 - k) >> 1)))
                counts[i] = (1 << k) + (b.take(few) << (k - few))
    counts[at] = 4096 - sum(counts)
    if counts[at] <= 0:
        raise Unsure("histogram")
    return counts


def _alias(counts, log_alpha):
    """[(cutoff, symbol behind it, its offset)] for the quick way from a state to a symbol."""
    size, entry = 1 << log_alpha, 4096 >> log_alpha
    if len(counts) > size:
        if any(counts[size:]):
            raise Unsure("too many symbols")
        counts = counts[:size]
    d = counts + [0] * (size - len(counts))
    if 4096 in d:
        s = d.index(4096)
        return d, [(0, s, entry * i) for i in range(size)]
    cut, over, under = list(d), [], []
    for i, c in enumerate(d):
        if c > entry:
            over.append(i)
        elif c < entry:
            under.append(i)
    right, offset = [0] * size, [0] * size
    while over:
        o = over[-1]
        if not under:
            raise Unsure("histogram")
        u = under.pop()
        cut[o] -= entry - cut[u]
        right[u], offset[u] = o, cut[o]
        if cut[o] < entry:
            over.pop()
            under.append(o)
        elif cut[o] == entry:
            over.pop()
    return d, [(0, i, 0) if cut[i] == entry else (cut[i], right[i], offset[i] - cut[i]) for i in range(size)]


def _prefix(b, size):
    """A prefix code (as Brotli's): {(length, bits from the first): symbol}, or the one symbol."""
    if size == 1:
        return 0
    skip = b.take(2)
    lengths = [0] * size
    if skip == 1:
        n, w = b.take(2) + 1, (size - 1).bit_length()
        s = [b.take(w) for _ in range(n)]
        if max(s) >= size or len(set(s)) < n:
            raise Unsure("prefix code")
        if n == 1:
            return s[0]
        shape = (1, 1) if n == 2 else (1, 2, 2) if n == 3 else (1, 2, 3, 3) if b.take(1) else (2, 2, 2, 2)
        for x, k in zip(s, shape):
            lengths[x] = k
    else:
        first, space, codes = [0] * 18, 32, 0
        for i in _ORDER[skip:]:
            if space <= 0:
                break
            k, v = ((2, 0), (2, 4), (2, 3), (3, 2), (2, 0), (2, 4), (2, 3), (4, 1), (2, 0), (2, 4), (2, 3), (3, 2), (2, 0), (2, 4), (2, 3), (4, 5))[b.peek(4)]
            b.take(k)
            first[i] = v
            if v:
                space -= 32 >> v
                codes += 1
        if codes != 1 and space:
            raise Unsure("prefix code")
        table = _table(first) if codes > 1 else next(i for i, v in enumerate(first) if v)
        i, before, run, of, space = 0, 8, 0, 0, 32768
        while i < size and space > 0:
            k = _symbol(b, table)
            if k < 16:
                run = 0
                lengths[i] = k
                i += 1
                if k:
                    before = k
                    space -= 32768 >> k
                continue
            more, new = k - 14, before if k == 16 else 0
            if of != new:
                run, of = 0, new
            old = run
            if run:
                run = (run - 2) << more
            run += b.take(more) + 3
            if i + run - old > size:
                raise Unsure("prefix code")
            for _ in range(run - old):
                lengths[i] = of
                i += 1
            if of:
                space -= (run - old) << (15 - of)
        if space:
            raise Unsure("prefix code")
    return _table(lengths)


def _table(lengths):
    code, out = 0, {}
    for k in range(1, max(lengths) + 1):
        for s, n in enumerate(lengths):
            if n == k:
                out[k, int(f"{code:0{k}b}"[::-1], 2)] = s
                code += 1
        code <<= 1
    return out


def _symbol(b, table):
    if isinstance(table, int):
        return table
    for k in range(1, 16):
        s = table.get((k, b.peek(k)))
        if s is not None:
            b.take(k)
            return s
    raise Unsure("prefix code")


class Numbers:
    """A stream of packed numbers, each from the distribution of its context.
    read=False: only its beginning is gone through."""

    def __init__(self, b, contexts, read=True, nested=False):
        self.b = b
        self.lz = None
        if b.take(1):
            if nested and contexts == 1:
                pass                                 # (allowed; the check at its end judges)
            self.lz = b.u32(224, 512, 4096, (15, 8)), b.u32(3, 4, (2, 5), (8, 9)), _uint_config(b, 8)
            contexts += 1
        self.contexts = contexts
        self.map = _context_map(b, contexts) if contexts > 1 else [0]
        n = max(self.map) + 1
        self.by_prefix = b.take(1)
        log_alpha = 15 if self.by_prefix else b.take(2) + 5
        self.uint = [_uint_config(b, log_alpha) for _ in range(n)]
        if self.by_prefix:
            sizes = []
            for _ in range(n):
                k = b.take(4) if b.take(1) else -1
                sizes.append(1 if k < 0 else 1 + (1 << k) + b.take(k))
            if max(sizes) > 1 << 15:
                raise Unsure("prefix code")
            self.codes = [_prefix(b, s) for s in sizes]
        else:
            self.shift = 12 - log_alpha
            self.codes = [_histogram(b) for _ in range(n)]
            self.only = [c[0] == 4096 for c in self.codes]
            if read:
                self.codes = [_alias(c, log_alpha) for c in self.codes]
                self.state = b.take(32)
        self.before, self.copy, self.at = [], 0, 0

    def nothing_but_0(self, context):
        """Is that sure from the distribution alone? (No: it has to be read.)"""
        c = self.map[context]
        return self.codes[c] == 0 if self.by_prefix else self.only[c]

    def _token(self, c):
        if self.by_prefix:
            return _symbol(self.b, self.codes[c])
        d, table = self.codes[c]
        x = self.state & 4095
        i, pos = x >> self.shift, x & (1 << self.shift) - 1
        cut, right, offset = table[i]
        if pos >= cut:
            i, pos = right, offset + pos
        self.state = d[i] * (self.state >> 12) + pos
        if self.state < 1 << 16:
            self.state = self.state << 16 | self.b.take(16)
        return i

    def _number(self, token, config):
        split, msb, lsb = config
        if token < 1 << split:
            return token
        n = split - msb - lsb + (token - (1 << split) >> msb + lsb)
        if n > 31:
            raise Unsure("a number too large")
        low = token & (1 << lsb) - 1
        top = 1 << msb | token >> lsb & (1 << msb) - 1
        return (top << n | self.b.take(n)) << lsb | low

    def next(self, context):
        if self.copy:
            self.copy -= 1
            v = self.before[self.at]
            self.at += 1
            self.before.append(v)
            return v
        c = self.map[context]
        token = self._token(c)
        if self.lz and token >= self.lz[0]:
            self.copy = self._number(token - self.lz[0], self.lz[2]) + self.lz[1]
            far = self.map[-1]
            far = min(self._number(self._token(far), self.uint[far]) + 1, len(self.before), 1 << 20)
            if not far:
                raise Unsure("a copy of nothing")
            self.at = len(self.before) - far
            return self.next(context)
        v = self._number(token, self.uint[c])
        if self.lz:
            self.before.append(v)
        return v

    def over(self):
        """The check at its end."""
        if self.copy or not self.by_prefix and self.state != 0x130000:
            raise Unsure("the check at the end")


def _small_numbers(s, n):
    """n numbers of one context, as next() would give them: a context map has
    thousands, nearly all of them their own symbol."""
    if s.lz or s.by_prefix:
        return [s.next(0) for _ in range(n)]
    b, shift, low, config = s.b, s.shift, (1 << s.shift) - 1, s.uint[0]
    d, table = s.codes[0]
    data, pos, state, split, out = b.data, b.pos, s.state, 1 << config[0], []
    for _ in range(n):
        x = state & 4095
        i, at = x >> shift, x & low
        cut, right, offset = table[i]
        if at >= cut:
            i, at = right, offset + at
        state = d[i] * (state >> 12) + at
        if state < 65536:
            state = state << 16 | int.from_bytes(data[pos >> 3:(pos >> 3) + 3], "little") >> (pos & 7) & 65535
            pos += 16
        if i >= split:
            b.pos = pos
            i = s._number(i, config)
            pos = b.pos
        out.append(i)
    b.pos, s.state = pos, state
    if pos > b.end:
        raise Unsure("cut short")
    return out


def _context_map(b, n):
    if b.take(1):
        w = b.take(2)
        out = [b.take(w) if w else 0 for _ in range(n)]
    else:
        front = b.take(1)
        s = Numbers(b, 1, nested=True)
        out = _small_numbers(s, n)
        s.over()
        if max(out) > 255:
            raise Unsure("context map")
        if front:                                    # move to front
            line, back = list(range(256)), []
            for i in out:
                x = line.pop(i)
                line.insert(0, x)
                back.append(x)
            out = back
    if set(out) != set(range(max(out) + 1)):
        raise Unsure("context map")
    return out


# --- the colour profile (E.4) ------------------------------------------------------------------

def _kinds(b):
    if 65 <= b <= 90 or 97 <= b <= 122:
        return 0, 0
    if 48 <= b <= 57 or b in (44, 46):
        return 1, 1
    return 2 if b == 0 else 3 if b == 1 else 4 if b < 16 else 6 if b == 255 else 5 if b > 240 else 7, 2 if b < 16 else 3 if b > 240 else 4


_KIND = [_kinds(b) for b in range(256)]
_profiles = {}                                       # its first bytes -> [(how many bits, all of them)]: a library has few profiles, and each takes a while


def _past_profile(b, most=1 << 17):
    n = b.u64()
    if not 0 < n <= most:                         # (real ones for photos have some KB; this many are read in half a second)
        raise Unsure("a profile of no size")
    start, key = b.pos, b.peek(56)
    for size, whole in _profiles.get(key, ()):
        if _slice(b, start, size) == whole:
            b.pos = start + size
            return
    s, one, two = Numbers(b, 41), 0, 0
    for i in range(n):
        x = s.next(0 if i <= 128 else 1 + _KIND[one][0] + 8 * _KIND[two][1])
        if x > 255:
            raise Unsure("a profile that is none")
        one, two = x, one
    s.over()
    if len(_profiles) < 200:
        _profiles.setdefault(key, []).append((b.pos - start, _slice(b, start, b.pos - start)))


def _slice(b, start, size):
    if start + size > b.end:
        return None
    return int.from_bytes(b.data[start >> 3:start + size + 7 >> 3], "little") >> (start & 7) & (1 << size) - 1


# --- up to the frame ---------------------------------------------------------------------------------

def _size(b):
    small = b.take(1)
    side = lambda: (b.take(5) + 1) * 8 if small else b.u32((9, 1), (13, 1), (18, 1), (30, 1))
    h, ratio = side(), b.take(3)
    return (side() if not ratio else h * (1, 12, 4, 3, 16, 5, 2)[ratio - 1] // (1, 10, 3, 2, 9, 4, 1)[ratio - 1]), h


def _depth(b):
    if b.take(1):
        b.u32(32, 16, 24, (6, 1))
        b.take(4)
    else:
        b.u32(8, 10, 12, (6, 1))


def _enum(b):
    return b.u32(0, 1, (4, 2), (6, 18))


def _xy(b):
    for _ in range(2):
        b.u32((19, 0), (19, 524288), (20, 1048576), (21, 2097152))


def _metadata(b, only=False):
    """Goes to the first frame: (width, height, further channels). only: the
    colour profile is wanted and nothing else; its bits, None when there is none."""
    w, h = _size(b)
    if b.take(1):
        raise Unsure("XYB")                          # everything is the default, that too
    more, extra = b.take(1), 0
    if more:
        b.take(3)
        if b.take(1):
            _size(b)
        if b.take(1):
            raise Unsure("a preview comes first")
        if b.take(1):
            raise Unsure("an animation")
    _depth(b)
    b.take(1)
    extra = b.u32(0, 1, (4, 2), (12, 1))
    for _ in range(extra):
        if b.take(1):
            continue
        kind = b.u32(0, 1, (4, 2), (6, 18))
        _depth(b)
        if b.u32(0, 3, 4, (3, 1)):
            raise Unsure("a smaller channel")
        for _c in range(b.u32(0, (4, 0), (5, 16), (10, 48))):
            b.take(8)
        if kind == 0:
            b.take(1)
        elif kind == 2:
            b.take(32), b.take(32)
        elif kind == 5:
            b.u32(1, (2, 0), (4, 3), (8, 19))
    lossy = b.take(1)
    if lossy and not only:
        raise Unsure("XYB")
    profile = 0
    if not b.take(1):                                # the colours, when they are not sRGB
        profile, space = b.take(1), _enum(b)
        if not profile and space != 2:
            if _enum(b) == 2:
                _xy(b)
            if space != 1 and _enum(b) == 2:
                _xy(b), _xy(b), _xy(b)
            b.take(24) if b.take(1) else _enum(b)
        if not profile:
            _enum(b)
    if more and not b.take(1):                       # how bright it is meant
        b.take(16), b.take(16), b.take(1), b.take(16)
    _extensions(b)
    if only and not profile:
        return None
    if not b.take(1):                                # its own weights for enlarging
        if lossy:
            raise Unsure("a matrix of its own")
        mask = b.take(3)
        for bit, n in ((1, 15), (2, 55), (4, 210)):
            for _ in range(n if mask & bit else 0):
                b.take(16)
    if profile:
        at = b.pos
        _past_profile(b, only or 1 << 17)
        if only:
            return b.pos - at, _slice(b, at, b.pos - at)
    b.align()
    return w, h, extra


def _extensions(b):
    which = b.u64()
    n = [b.u64() for i in range(64) if which >> i & 1]
    for x in n:
        if x > READ * 8:
            raise Unsure("an extension")
        b.pos += x


# --- the frame ---------------------------------------------------------------------------------------------

def _frame(b, w, h, extra):
    """Its header: the only one, regular, Modular, as large as the picture.
    How its data is divided: (how many pieces, which of them is the first tile)."""
    if b.take(1):
        raise Unsure("VarDCT")
    if b.take(2):
        raise Unsure("not a regular frame")
    if not b.take(1):
        raise Unsure("VarDCT")
    if b.u64() & ~128:                               # 128: no smoothing of the low frequencies, which there are none of
        raise Unsure("noise, patches, splines or another frame below")
    if b.take(1):
        raise Unsure("YCbCr")
    if b.take(2) or any(b.take(2) for _ in range(extra)):
        raise Unsure("made smaller")
    dim = 128 << b.take(2)
    if b.u32(1, 2, 3, (3, 4)) != 1:
        raise Unsure("finer and finer: what comes later is not seen here")
    if b.take(1):
        raise Unsure("only a part of the picture")
    for _ in range(extra + 1):
        if b.u32(0, 1, 2, (2, 3)):
            raise Unsure("mixed with another frame")
    if not b.take(1):
        raise Unsure("more frames follow")
    for _ in range(8 * b.u32(0, (4, 0), (5, 16), (10, 48))):
        b.take(1)
    if b.take(1) or b.take(1):                       # the filters: all as usual means smoothing, and so does the first one
        raise Unsure("smoothed")
    if b.take(2):
        raise Unsure("smoothed")
    _extensions(b)                                   # the filters' own
    _extensions(b)
    up = lambda x, k: -(-x // k)
    groups = up(w, dim) * up(h, dim)
    low = up(w, dim * 8) * up(h, dim * 8)
    return (1, 0) if groups == 1 else (2 + low + groups, 2 + low)


def _to_the_picture(b, pieces, tile):
    """Past the table of contents, to the first piece, with what all share. Where
    the first tile begins, None when there is only one piece."""
    if b.take(1):
        raise Unsure("in another order")
    b.align()
    sizes = [b.u32((10, 0), (14, 1024), (22, 17408), (30, 4211712)) for _ in range(pieces)]
    b.align()
    if not tile:
        return None
    if any(sizes[1:tile]):
        raise Unsure("low frequencies apart")
    return b.pos + 8 * sizes[0]


def _values_as_they_are(b, tile):
    if not b.take(1):                                # steps for the low frequencies: of no use here, and nobody writes them without a reason
        raise Unsure("its own steps")
    shared = b.take(1)
    if shared:
        _tree(b, True)
    own = _transforms(b)
    if tile is None:
        if own:
            _tree(b, False)
        elif not shared:
            raise Unsure("no tree")
        return
    b.pos = tile
    if _transforms(b):
        _tree(b, False)
    elif not shared:
        raise Unsure("no tree")


def _walk(s):
    """Through a tree whose quantisers are all 1: how many leaves it has. The
    same as the slow way in _tree, for the usual packing; of the numbers only the
    first of each knot is wanted, of the others how many bits they take."""
    b, shift, low = s.b, s.shift, (1 << s.shift) - 1
    data, pos, state, limit = b.data, b.pos, s.state, b.end
    ways = []
    for context in range(4):
        c = s.map[context]
        split, msb, lsb = s.uint[c]
        size = 1 << 12 - shift
        ways.append((*s.codes[c], [0 if t < 1 << split else split - msb - lsb + (t - (1 << split) >> msb + lsb) for t in range(size)]))
    knot, leaf = (ways[0],), (ways[2], ways[3])
    d1, table1, more1 = ways[1]
    left, leaves, get = 1, 0, int.from_bytes
    while left:
        left -= 1
        x = state & 4095
        i, at = x >> shift, x & low
        cut, right, offset = table1[i]
        if at >= cut:
            i, at = right, offset + at
        state = d1[i] * (state >> 12) + at
        if state < 65536:
            state = state << 16 | get(data[pos >> 3:(pos >> 3) + 3], "little") >> (pos & 7) & 65535
            pos += 16
        pos += more1[i]
        if i:                                        # (a number is 0 only when its symbol is)
            left += 2
            after = knot
        else:
            leaves += 1
            after = leaf
        for d, table, more in after:
            x = state & 4095
            i, at = x >> shift, x & low
            cut, right, offset = table[i]
            if at >= cut:
                i, at = right, offset + at
            state = d[i] * (state >> 12) + at
            if state < 65536:
                state = state << 16 | get(data[pos >> 3:(pos >> 3) + 3], "little") >> (pos & 7) & 65535
                pos += 16
            pos += more[i]
        if left + leaves > 20000 or pos > limit:
            raise Unsure("a tree too large")
    b.pos, s.state = pos, state
    return leaves


def _tree(b, onward):
    """What the values are foretold by: none of them divided. onward: go on to
    what stands behind it."""
    s, left, leaves = Numbers(b, 6), 1, 0
    if not s.lz and s.nothing_but_0(4) and s.nothing_but_0(5):
        if not onward:
            return
        if not s.by_prefix:
            leaves, left = _walk(s), 0
    while left:
        left -= 1
        if s.next(1):
            s.next(0)
            left += 2
            if left + leaves > 20000:
                raise Unsure("a tree too large")
        else:
            leaves += 1
            s.next(2), s.next(3)
            if s.next(4) or s.next(5):
                raise Unsure("divided values")
    s.over()
    if onward:
        Numbers(b, leaves, read=False)


def _transforms(b):
    """Each one exact. Does a tree of its own follow?"""
    own = not b.take(1)
    if not b.take(1):
        for _ in range(7):
            b.take(5)
        for _ in range(4):
            b.take(4)
    for _ in range(b.u32(0, 1, (4, 2), (8, 18))):
        kind = b.take(2)
        if kind == 2:                                # Squeeze: exact
            for _s in range(b.u32(0, (4, 1), (6, 9), (8, 41))):
                b.take(2)
                b.u32((3, 0), (6, 8), (10, 72), (13, 1096))
                b.u32(1, 2, 3, (4, 4))
            continue
        b.u32((3, 0), (6, 8), (10, 72), (13, 1096))
        if kind == 0:                                # colours turned into others: exact
            if b.u32(6, (2, 0), (4, 2), (6, 10)) > 41:
                raise Unsure("a transform")
        elif kind == 1:
            many = b.u32(1, 3, 4, (13, 1))
            b.u32((8, 0), (10, 256), (12, 1280), (16, 5376))
            if b.u32(0, (8, 1), (10, 257), (16, 1281)) or many > 1:
                raise Unsure("a palette, which may only come near")
            b.take(4)
        else:
            raise Unsure("a transform")
    return own


def stored(data):
    """"lossless" or "", from the beginning of a codestream that is not XYB."""
    return "" if why_not(data) else "lossless"


def profile(data, most=1 << 17):
    """The packed colour profile as it lies there, to tell one from another: its
    bits, and None when there is none. Not to be read: Unsure. most: how long it may be."""
    if data[:2] != b"\xff\x0a":
        raise Unsure("no picture")
    try:
        return _metadata(Bits(data, 16), only=most)
    except (IndexError, OverflowError) as e:
        raise Unsure(str(e)) from None


def why_not(data):
    """Why it is not sure, or ""."""
    try:
        if data[:2] != b"\xff\x0a":
            return "no JPEG XL"
        b = Bits(data, 16)
        _values_as_they_are(b, _to_the_picture(b, *_frame(b, *_metadata(b))))
        return ""
    except Unsure as e:
        return str(e)
    except (IndexError, ValueError, OverflowError, RecursionError, MemoryError) as e:
        return f"{type(e).__name__}: {e}"
