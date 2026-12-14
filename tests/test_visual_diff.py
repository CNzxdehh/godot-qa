import struct
import zlib
from pathlib import Path

import pytest

from godot_qa.visual_diff import (
    VisualDiffError,
    compare_pngs,
    decode_png_rgba,
    encode_rgba_png,
)


def _chunk(ctype: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _make_rgb_filtered_png(width: int, height: int, rgb: bytes, filter_type: int) -> bytes:
    stride = width * 3
    raw = bytearray()
    for row in range(height):
        raw.append(filter_type)
        start = row * stride
        current = rgb[start : start + stride]
        previous = rgb[start - stride : start] if row > 0 else bytes(stride)
        for i in range(stride):
            left = current[i - 3] if i >= 3 else 0
            up = previous[i] if row > 0 else 0
            up_left = previous[i - 3] if row > 0 and i >= 3 else 0
            if filter_type == 0:
                predictor = 0
            elif filter_type == 1:
                predictor = left
            elif filter_type == 2:
                predictor = up
            elif filter_type == 3:
                predictor = (left + up) // 2
            else:
                predictor = _paeth(left, up, up_left)
            raw.append((current[i] - predictor) & 0xFF)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw)))
        + _chunk(b"IEND", b"")
    )


def _make_rgb_sub_png(width: int, height: int, rgb: bytes) -> bytes:
    return _make_rgb_filtered_png(width, height, rgb, 1)


def test_identical_rgb_and_rgba(tmp_path: Path) -> None:
    base, curr = tmp_path / "base.png", tmp_path / "curr.png"
    base.write_bytes(_make_rgb_sub_png(2, 2, bytes([10, 20, 200] * 4)))
    curr.write_bytes(encode_rgba_png(2, 2, bytes([10, 20, 200, 255] * 4)))
    res = compare_pngs(base, curr)
    assert res.passed is True and res.changed_pixels == 0 and res.mean_abs_delta == 0.0


@pytest.mark.parametrize("filter_type", [0, 1, 2, 3, 4])
def test_decodes_all_supported_scanline_filters(tmp_path: Path, filter_type: int) -> None:
    rgb = bytes(range(10, 58))
    path = tmp_path / f"filter-{filter_type}.png"
    path.write_bytes(_make_rgb_filtered_png(4, 4, rgb, filter_type))

    width, height, rgba = decode_png_rgba(path)
    expected = bytearray()
    for i in range(0, len(rgb), 3):
        expected.extend(rgb[i : i + 3])
        expected.append(255)

    assert (width, height) == (4, 4)
    assert bytes(rgba) == bytes(expected)


def test_changed_pixels_threshold_and_diff_png(tmp_path: Path) -> None:
    base, curr, diff = tmp_path / "b.png", tmp_path / "c.png", tmp_path / "out" / "d.png"
    b_buf = bytearray([100, 100, 100, 255] * 4)
    c_buf = bytearray([100, 100, 100, 255] * 4)
    c_buf[0:4] = bytes([140, 100, 100, 255])
    base.write_bytes(encode_rgba_png(2, 2, b_buf))
    curr.write_bytes(encode_rgba_png(2, 2, c_buf))

    failed = compare_pngs(base, curr, threshold=0.1, diff_out=diff)
    assert failed.passed is False and failed.changed_pixels == 1 and failed.changed_ratio == 0.25
    assert failed.mean_abs_delta == 2.5 and diff.is_file()
    _, _, drgba = decode_png_rgba(diff)
    assert tuple(drgba[0:4]) == (255, 48, 96, 255) and drgba[4] == drgba[5] == drgba[6] < 100
    assert compare_pngs(base, curr, threshold=0.25).passed is True


def test_rgba_alpha_and_channel_tolerance(tmp_path: Path) -> None:
    base, curr = tmp_path / "b.png", tmp_path / "c.png"
    base.write_bytes(encode_rgba_png(2, 1, bytes([50, 50, 50, 255, 50, 50, 50, 255])))
    curr.write_bytes(encode_rgba_png(2, 1, bytes([50, 50, 50, 250, 50, 50, 50, 255])))
    assert compare_pngs(base, curr, channel_tolerance=0).passed is False
    assert compare_pngs(base, curr, channel_tolerance=5).passed is True


def test_rejects_corrupted_and_unsupported_pngs(tmp_path: Path) -> None:
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"not a png")
    with pytest.raises(VisualDiffError, match="Invalid PNG signature"):
        decode_png_rgba(bad)

    interlaced = tmp_path / "interlaced.png"
    interlaced.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 1))
        + _chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00\x00"))
        + _chunk(b"IEND", b"")
    )
    with pytest.raises(VisualDiffError, match="interlaced"):
        decode_png_rgba(interlaced)

    sixteen = tmp_path / "16bit.png"
    sixteen.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 16, 6, 0, 0, 0))
        + _chunk(b"IEND", b"")
    )
    with pytest.raises(VisualDiffError, match="bit depth 16"):
        decode_png_rgba(sixteen)

    a, b = tmp_path / "a.png", tmp_path / "b.png"
    a.write_bytes(encode_rgba_png(1, 1, bytes([0, 0, 0, 255])))
    b.write_bytes(encode_rgba_png(2, 1, bytes([0, 0, 0, 255, 0, 0, 0, 255])))
    with pytest.raises(VisualDiffError, match="dimensions do not match"):
        compare_pngs(a, b)
