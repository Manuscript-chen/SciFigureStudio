"""Secure Mobile LAN Pairing Manager & Zero-Dependency ISO/IEC 18004 QR Code Generator.

Responsibilities:
- Manage per-session pairing tokens, 6-digit numeric PINs, rate-limited PIN claims,
  paired mobile session cookies, and instant revocation.
- Render standard ISO/IEC 18004 QR codes (Versions 1-6, Byte Mode, EC Level L) as
  crisp inline SVG and compact terminal UTF-8 half-block art without external packages.
"""
from __future__ import annotations

import secrets
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Pure-Python ISO/IEC 18004 QR Encoder (Byte Mode, EC Level L, Versions 1-6)
# ---------------------------------------------------------------------------
# (version, size, total_data_cw, ec_cw_per_block, num_blocks, align_coords)
_QR_SPECS: List[Tuple[int, int, int, int, int, List[int]]] = [
    (1, 21, 19, 7, 1, []),
    (2, 25, 34, 10, 1, [6, 18]),
    (3, 29, 55, 15, 1, [6, 22]),
    (4, 33, 80, 20, 1, [6, 26]),
    (5, 37, 108, 26, 1, [6, 30]),
    (6, 41, 136, 18, 2, [6, 34]),
]

_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator_poly(degree: int) -> List[int]:
    poly = [1]
    for i in range(degree):
        root = _GF_EXP[i]
        nxt = [0] * (len(poly) + 1)
        for j, coeff in enumerate(poly):
            nxt[j] ^= coeff
            nxt[j + 1] ^= _gf_mul(coeff, root)
        poly = nxt
    return poly


def _rs_encode(data: List[int], ec_count: int) -> List[int]:
    gen = _rs_generator_poly(ec_count)
    rem = list(data) + [0] * ec_count
    for i in range(len(data)):
        factor = rem[i]
        if factor != 0:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], factor)
    return rem[len(data):]


def _format_bits_ec_l(mask_id: int) -> int:
    # EC Level L = 01
    data = (0b01 << 3) | (mask_id & 0x7)
    rem = data << 10
    for shift in range(4, -1, -1):
        if rem & (1 << (shift + 10)):
            rem ^= 0x537 << shift
    return ((data << 10) | rem) ^ 0x5412


def _mask_predicate(mask_id: int, r: int, c: int) -> bool:
    if mask_id == 0:
        return (r + c) % 2 == 0
    if mask_id == 1:
        return r % 2 == 0
    if mask_id == 2:
        return c % 3 == 0
    if mask_id == 3:
        return (r + c) % 3 == 0
    if mask_id == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask_id == 5:
        return ((r * c) % 2 + (r * c) % 3) == 0
    if mask_id == 6:
        return (((r * c) % 2 + (r * c) % 3) % 2) == 0
    return (((r + c) % 2 + (r * c) % 3) % 2) == 0


def _penalty_score(mat: List[List[bool]]) -> int:
    n = len(mat)
    score = 0
    # Rule 1: runs of 5+ same color
    for row in mat:
        run = 1
        for c in range(1, n):
            if row[c] == row[c - 1]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    for c in range(n):
        run = 1
        for r in range(1, n):
            if mat[r][c] == mat[r - 1][c]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    # Rule 2: 2x2 uniform blocks
    for r in range(n - 1):
        for c in range(n - 1):
            v = mat[r][c]
            if v == mat[r][c + 1] == mat[r + 1][c] == mat[r + 1][c + 1]:
                score += 3
    # Rule 4: dark ratio deviation from 50%
    dark = sum(1 for row in mat for cell in row if cell)
    pct = (dark * 100) / (n * n)
    score += int(abs(pct - 50) // 5) * 10
    return score


def encode_qr_matrix(text: str) -> List[List[bool]]:
    """Encode UTF-8 text into a boolean QR matrix (True = dark module)."""
    payload = text.encode("utf-8")
    spec = None
    for candidate in _QR_SPECS:
        # Byte mode header = 4 mode bits + 8 length bits + 4 terminator bits = 2 bytes overhead
        if len(payload) <= candidate[2] - 2:
            spec = candidate
            break
    if spec is None:
        raise ValueError("Payload too long for QR Versions 1-6")

    version, size, total_data_cw, ec_cw_per_block, num_blocks, align_coords = spec

    # Build bitstream: mode (0100) + 8-bit length + bytes + terminator + pad bytes
    bits: List[int] = [0, 1, 0, 0]
    for b in range(7, -1, -1):
        bits.append((len(payload) >> b) & 1)
    for byte in payload:
        for b in range(7, -1, -1):
            bits.append((byte >> b) & 1)

    max_bits = total_data_cw * 8
    term_len = min(4, max_bits - len(bits))
    bits.extend([0] * term_len)
    while len(bits) % 8 != 0:
        bits.append(0)

    codewords: List[int] = []
    for i in range(0, len(bits), 8):
        val = 0
        for b in range(8):
            val = (val << 1) | bits[i + b]
        codewords.append(val)

    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(codewords) < total_data_cw:
        codewords.append(pad_bytes[pad_idx % 2])
        pad_idx += 1

    # Split into blocks and interleave data + Reed-Solomon EC codewords
    block_data_len = total_data_cw // num_blocks
    data_blocks: List[List[int]] = []
    ec_blocks: List[List[int]] = []
    for bi in range(num_blocks):
        chunk = codewords[bi * block_data_len:(bi + 1) * block_data_len]
        data_blocks.append(chunk)
        ec_blocks.append(_rs_encode(chunk, ec_cw_per_block))

    final_cw: List[int] = []
    for i in range(block_data_len):
        for blk in data_blocks:
            final_cw.append(blk[i])
    for i in range(ec_cw_per_block):
        for ec in ec_blocks:
            final_cw.append(ec[i])

    # Reserve function patterns
    base = [[False] * size for _ in range(size)]
    func = [[False] * size for _ in range(size)]

    def set_fn(r: int, c: int, dark: bool) -> None:
        if 0 <= r < size and 0 <= c < size:
            base[r][c] = dark
            func[r][c] = True

    # Finder patterns + 1-module white separator
    for fr, fc in ((0, 0), (0, size - 7), (size - 7, 0)):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = fr + dr, fc + dc
                if 0 <= r < size and 0 <= c < size:
                    in_outer = 0 <= dr <= 6 and 0 <= dc <= 6
                    on_border = dr in (0, 6) or dc in (0, 6)
                    in_center = 2 <= dr <= 4 and 2 <= dc <= 4
                    set_fn(r, c, in_outer and (on_border or in_center))

    # Alignment patterns
    for ar in align_coords:
        for ac in align_coords:
            if func[ar][ac]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    set_fn(ar + dr, ac + dc, dark)

    # Timing patterns
    for i in range(8, size - 8):
        set_fn(6, i, i % 2 == 0)
        set_fn(i, 6, i % 2 == 0)

    # Dark module + reserve format info strips
    set_fn(4 * version + 9, 8, True)
    for i in range(9):
        if i != 6:
            func[8][i] = True
            func[i][8] = True
    for i in range(8):
        func[8][size - 1 - i] = True
    for i in range(7):
        func[size - 1 - i][8] = True

    # Place data bits in standard 2-column upward/downward zigzag
    all_bits: List[int] = []
    for cw in final_cw:
        for b in range(7, -1, -1):
            all_bits.append((cw >> b) & 1)

    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not func[r][c]:
                    base[r][c] = bool(all_bits[bit_idx]) if bit_idx < len(all_bits) else False
                    bit_idx += 1
        upward = not upward
        col -= 2

    # Choose lowest-penalty mask and write format bits
    best_mat: Optional[List[List[bool]]] = None
    best_score = 10**9
    for mask_id in range(8):
        cand = [row[:] for row in base]
        for r in range(size):
            for c in range(size):
                if not func[r][c] and _mask_predicate(mask_id, r, c):
                    cand[r][c] = not cand[r][c]

        fmt = _format_bits_ec_l(mask_id)
        # Copy 1 around top-left finder
        coords1 = [
            (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
            (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8),
        ]
        # Copy 2 along bottom-left and top-right
        coords2 = [
            (size - 1, 8), (size - 2, 8), (size - 3, 8), (size - 4, 8),
            (size - 5, 8), (size - 6, 8), (size - 7, 8),
            (8, size - 8), (8, size - 7), (8, size - 6), (8, size - 5),
            (8, size - 4), (8, size - 3), (8, size - 2), (8, size - 1),
        ]
        for idx in range(15):
            bit = bool((fmt >> (14 - idx)) & 1)
            r1, c1 = coords1[idx]
            r2, c2 = coords2[idx]
            cand[r1][c1] = bit
            cand[r2][c2] = bit

        sc = _penalty_score(cand)
        if sc < best_score:
            best_score = sc
            best_mat = cand

    assert best_mat is not None
    return best_mat


def render_qr_svg(text: str, quiet: int = 3) -> str:
    """Return a clean standalone SVG string representing the QR code."""
    mat = encode_qr_matrix(text)
    n = len(mat)
    total = n + quiet * 2
    rects: List[str] = []
    for r, row in enumerate(mat):
        c = 0
        while c < n:
            if row[c]:
                start = c
                while c < n and row[c]:
                    c += 1
                rects.append(f'<rect x="{start + quiet}" y="{r + quiet}" width="{c - start}" height="1"/>')
            else:
                c += 1
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
        f'shape-rendering="crispEdges" role="img" aria-label="手机扫码配对二维码">'
        f'<rect width="{total}" height="{total}" fill="#ffffff"/>'
        f'<g fill="#0f172a">{"".join(rects)}</g></svg>'
    )


def render_qr_terminal(text: str, quiet: int = 2) -> str:
    """Render compact UTF-8 half-block QR art for the Windows launcher console."""
    mat = encode_qr_matrix(text)
    n = len(mat)
    padded: List[List[bool]] = []
    blank = [False] * (n + quiet * 2)
    for _ in range(quiet):
        padded.append(blank[:])
    for row in mat:
        padded.append(([False] * quiet) + row + ([False] * quiet))
    for _ in range(quiet):
        padded.append(blank[:])
    if len(padded) % 2 == 1:
        padded.append(blank[:])

    lines: List[str] = []
    for r in range(0, len(padded), 2):
        top, bot = padded[r], padded[r + 1]
        chars = []
        for t, b in zip(top, bot):
            # Inverted for dark terminal background (white = quiet zone, dark = modules)
            if not t and not b:
                chars.append("█")
            elif not t and b:
                chars.append("▀")
            elif t and not b:
                chars.append("▄")
            else:
                chars.append(" ")
        lines.append("".join(chars))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Mobile Pairing & Session Manager
# ---------------------------------------------------------------------------
class MobilePairingManager:
    """Manages one-time QR tokens, 6-digit PINs, rate-limiting, and paired phone cookies."""

    COOKIE_NAME = "sfs_pair"
    MAX_FAILS = 8
    LOCK_WINDOW_SEC = 60.0

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pair_token = ""
        self._pair_pin = ""
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self._failed_claims: Dict[str, List[float]] = {}
        self.rotate(clear_sessions=True)

    def rotate(self, *, clear_sessions: bool = True) -> Dict[str, Any]:
        with self._lock:
            self._pair_token = secrets.token_urlsafe(12)
            self._pair_pin = f"{secrets.randbelow(1_000_000):06d}"
            if clear_sessions:
                self._sessions.clear()
            self._failed_claims.clear()
            return {
                "pairToken": self._pair_token,
                "pairPin": self._pair_pin,
                "pairedCount": len(self._sessions),
            }

    def info(self, lan_url: str) -> Dict[str, Any]:
        with self._lock:
            token = self._pair_token
            pin = self._pair_pin
            count = len(self._sessions)
        pair_url = f"{lan_url.rstrip('/')}/?pair={token}" if lan_url else ""
        return {
            "lanUrl": lan_url,
            "pairUrl": pair_url,
            "pairPin": pin,
            "pairedCount": count,
            "qrSvg": render_qr_svg(pair_url) if pair_url else "",
        }

    def _is_rate_limited(self, client_ip: str, now: float) -> bool:
        stamps = [t for t in self._failed_claims.get(client_ip, []) if now - t < self.LOCK_WINDOW_SEC]
        self._failed_claims[client_ip] = stamps
        return len(stamps) >= self.MAX_FAILS

    def _record_fail(self, client_ip: str, now: float) -> None:
        stamps = [t for t in self._failed_claims.get(client_ip, []) if now - t < self.LOCK_WINDOW_SEC]
        stamps.append(now)
        self._failed_claims[client_ip] = stamps

    def claim(self, *, pin: str = "", token: str = "", client_ip: str = "", user_agent: str = "") -> Tuple[bool, str, str]:
        """Validate either a QR token or a 6-digit PIN and issue a fresh session cookie token."""
        now = time.time()
        with self._lock:
            if self._is_rate_limited(client_ip, now):
                return False, "ERR_PAIR_LOCKED", ""

            clean_pin = "".join(ch for ch in str(pin or "") if ch.isdigit())
            clean_tok = str(token or "").strip()
            ok = False
            if clean_tok and secrets.compare_digest(clean_tok, self._pair_token):
                ok = True
            elif clean_pin and secrets.compare_digest(clean_pin, self._pair_pin):
                ok = True

            if not ok:
                self._record_fail(client_ip, now)
                return False, "ERR_PAIR_INVALID", ""

            session_id = secrets.token_urlsafe(24)
            self._sessions[session_id] = {
                "ip": client_ip,
                "ua": (user_agent or "")[:120],
                "createdAt": now,
            }
            return True, "", session_id

    def is_valid_session(self, session_id: str) -> bool:
        sid = str(session_id or "").strip()
        if not sid:
            return False
        with self._lock:
            return sid in self._sessions

    def paired_count(self) -> int:
        with self._lock:
            return len(self._sessions)


def detect_lan_ip() -> str:
    """Return the active local Wi-Fi / LAN IPv4 address, or empty string if unavailable."""
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        ip = str(sock.getsockname()[0] or "").strip()
        return "" if (not ip or ip.startswith("127.")) else ip
    except OSError:
        return ""
    finally:
        sock.close()


class LanBridgeServer:
    """On-demand secondary HTTP listener bound strictly to the LAN Wi-Fi IP while desktop stays on 127.0.0.1."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._httpd: Any = None
        self._url = ""

    @property
    def active(self) -> bool:
        with self._lock:
            return self._httpd is not None

    @property
    def lan_url(self) -> str:
        with self._lock:
            return self._url

    def enable(self, port: int, handler_cls: Any) -> Tuple[bool, str, str]:
        from http.server import ThreadingHTTPServer
        import os as _os

        with self._lock:
            if self._httpd is not None:
                return True, "", self._url
            ip = detect_lan_ip()
            if not ip:
                return False, "未检测到局域网 Wi-Fi 地址，请确认电脑已接入局域网。", ""
            ThreadingHTTPServer.allow_reuse_address = _os.name != "nt"
            try:
                srv = ThreadingHTTPServer((ip, port), handler_cls)
            except OSError as exc:
                return False, f"开启局域网监听失败：{exc}", ""
            self._httpd = srv
            self._url = f"http://{ip}:{port}"
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            return True, "", self._url

    def disable(self) -> None:
        with self._lock:
            srv = self._httpd
            self._httpd = None
            self._url = ""
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except OSError:
                return

