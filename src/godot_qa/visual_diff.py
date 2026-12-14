"""Pure-stdlib 8-bit RGB/RGBA PNG decoder, encoder, and visual diff engine."""

from __future__ import annotations

import hashlib
import struct
import zlib
from pathlib import Path

from godot_qa.models import VisualDiffResult

_PNG_SIG = b"\x89PNG\r\n\x1a\n"


class VisualDiffError(ValueError):
    """Raised when a PNG cannot be decoded or compared."""


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _unfilter(raw: bytes, width: int, height: int, bpp: int) -> bytearray:
    stride = width * bpp
    expected = height * (1 + stride)
    if len(raw) != expected:
        raise VisualDiffError(f"Corrupted PNG data: expected {expected} bytes, got {len(raw)}.")
    out = bytearray(height * stride)
    pos = 0
    for row in range(height):
        ftype = raw[pos]
        pos += 1
        ro, po = row * stride, (row - 1) * stride
        if ftype == 0:
            out[ro : ro + stride] = raw[pos : pos + stride]
        elif ftype == 1:
            for i in range(stride):
                out[ro + i] = (raw[pos + i] + (out[ro + i - bpp] if i >= bpp else 0)) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                out[ro + i] = (raw[pos + i] + (out[po + i] if row > 0 else 0)) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = out[ro + i - bpp] if i >= bpp else 0
                up = out[po + i] if row > 0 else 0
                out[ro + i] = (raw[pos + i] + ((left + up) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = out[ro + i - bpp] if i >= bpp else 0
                up = out[po + i] if row > 0 else 0
                ul = out[po + i - bpp] if (row > 0 and i >= bpp) else 0
                out[ro + i] = (raw[pos + i] + _paeth(left, up, ul)) & 0xFF
        else:
            raise VisualDiffError(f"Unsupported PNG scanline filter type: {ftype}.")
        pos += stride
    return out


def decode_png_rgba(file_path: str | Path) -> tuple[int, int, bytearray]:
    """Decode an 8-bit non-interlaced RGB or RGBA PNG into (width, height, rgba_bytes)."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"PNG file not found: {path}")
    data = path.read_bytes()
    if len(data) < 8 or data[:8] != _PNG_SIG:
        raise VisualDiffError(f"Invalid PNG signature in {path.name}.")

    offset, width, height, color_type = 8, 0, 0, -1
    ihdr_seen = iend_seen = False
    idat_parts: list[bytes] = []
    while offset + 12 <= len(data):
        length, ctype = struct.unpack(">I4s", data[offset : offset + 8])
        offset += 8
        if offset + length + 4 > len(data):
            raise VisualDiffError(f"Truncated PNG chunk {ctype!r} in {path.name}.")
        cdata = data[offset : offset + length]
        offset += length
        (crc,) = struct.unpack(">I", data[offset : offset + 4])
        offset += 4
        if (zlib.crc32(ctype + cdata) & 0xFFFFFFFF) != crc:
            raise VisualDiffError(f"Corrupted PNG chunk {ctype!r} CRC in {path.name}.")
        if ctype == b"IHDR":
            if length != 13:
                raise VisualDiffError(f"Invalid IHDR length ({length}) in {path.name}.")
            width, height, depth, color_type, comp, filt, interlace = struct.unpack(
                ">IIBBBBB", cdata
            )
            if width == 0 or height == 0:
                raise VisualDiffError(f"Invalid PNG dimensions {width}x{height} in {path.name}.")
            if depth != 8:
                raise VisualDiffError(f"Unsupported PNG bit depth {depth} (only 8-bit supported).")
            if color_type not in (2, 6):
                raise VisualDiffError(
                    f"Unsupported PNG color type {color_type} (only RGB=2 and RGBA=6 supported)."
                )
            if comp != 0 or filt != 0 or interlace != 0:
                raise VisualDiffError(
                    f"Unsupported interlaced or non-standard PNG in {path.name}."
                )
            ihdr_seen = True
        elif ctype == b"IDAT":
            if not ihdr_seen:
                raise VisualDiffError(f"IDAT before IHDR in {path.name}.")
            idat_parts.append(cdata)
        elif ctype == b"IEND":
            iend_seen = True
            break

    if not ihdr_seen or not idat_parts or not iend_seen:
        raise VisualDiffError(f"Incomplete PNG structure in {path.name}.")
    try:
        raw = zlib.decompress(b"".join(idat_parts))
    except zlib.error as exc:
        raise VisualDiffError(f"Corrupted PNG zlib stream in {path.name}: {exc}") from exc

    bpp = 3 if color_type == 2 else 4
    pixels = _unfilter(raw, width, height, bpp)
    if bpp == 4:
        return width, height, pixels
    rgba = bytearray(width * height * 4)
    for p in range(width * height):
        s, d = p * 3, p * 4
        rgba[d : d + 3] = pixels[s : s + 3]
        rgba[d + 3] = 255
    return width, height, rgba


def _chunk(ctype: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def encode_rgba_png(width: int, height: int, rgba: bytes | bytearray) -> bytes:
    """Encode an 8-bit RGBA pixel buffer into a valid non-interlaced PNG."""
    if len(rgba) != width * height * 4:
        raise VisualDiffError("RGBA buffer length mismatch.")
    stride = width * 4
    raw = bytearray()
    for row in range(height):
        raw.append(0)
        raw.extend(rgba[row * stride : (row + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return _PNG_SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw))) + _chunk(
        b"IEND", b""
    )


def compare_pngs(
    baseline_path: str | Path,
    current_path: str | Path,
    *,
    threshold: float = 0.0,
    channel_tolerance: int = 0,
    diff_out: str | Path | None = None,
) -> VisualDiffResult:
    """Compare two 8-bit RGB/RGBA PNG images and optionally write a visual diff PNG."""
    if not 0.0 <= threshold <= 1.0:
        raise VisualDiffError(f"threshold must be between 0.0 and 1.0 (got {threshold}).")
    if not 0 <= channel_tolerance <= 255:
        raise VisualDiffError(f"channel_tolerance must be 0-255 (got {channel_tolerance}).")

    base_p, curr_p = Path(baseline_path), Path(current_path)
    bw, bh, brgba = decode_png_rgba(base_p)
    cw, ch, crgba = decode_png_rgba(curr_p)
    if (bw, bh) != (cw, ch):
        raise VisualDiffError(f"Image dimensions do not match: {bw}x{bh} vs {cw}x{ch}.")

    total_pixels = bw * bh
    changed_pixels = total_abs_delta = 0
    diff_buf = bytearray(total_pixels * 4) if diff_out is not None else None

    for idx in range(0, total_pixels * 4, 4):
        br, bg, bb, ba = brgba[idx : idx + 4]
        cr, cg, cb, ca = crgba[idx : idx + 4]
        dr, dg, db, da = abs(br - cr), abs(bg - cg), abs(bb - cb), abs(ba - ca)
        total_abs_delta += dr + dg + db + da
        changed = max(dr, dg, db, da) > channel_tolerance
        if changed:
            changed_pixels += 1
        if diff_buf is not None:
            if changed:
                diff_buf[idx : idx + 4] = b"\xff\x30\x60\xff"
            else:
                lum = (br * 77 + bg * 150 + bb * 29) >> 10
                diff_buf[idx : idx + 4] = bytes((lum, lum, lum, 255))

    resolved_diff = None
    if diff_out is not None and diff_buf is not None:
        out_path = Path(diff_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(encode_rgba_png(bw, bh, diff_buf))
        resolved_diff = str(out_path)

    changed_ratio = changed_pixels / total_pixels if total_pixels else 0.0
    mean_abs_delta = total_abs_delta / (total_pixels * 4) if total_pixels else 0.0
    return VisualDiffResult(
        passed=changed_ratio <= threshold,
        baseline_path=str(base_p),
        current_path=str(curr_p),
        diff_path=resolved_diff,
        width=bw,
        height=bh,
        total_pixels=total_pixels,
        changed_pixels=changed_pixels,
        changed_ratio=changed_ratio,
        mean_abs_delta=mean_abs_delta,
        threshold=threshold,
        channel_tolerance=channel_tolerance,
        baseline_sha256=hashlib.sha256(base_p.read_bytes()).hexdigest(),
        current_sha256=hashlib.sha256(curr_p.read_bytes()).hexdigest(),
    )
