#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Build time (on the PC): turns TrueType faces into the amlx5m bitmap font file.

Format (little endian), zlib-compressed as a whole:
  b"AX5F" u16 version=1 u16 faces
  per face:  u8 name length, name, u16 size, u16 line height, u16 ascent, u16 glyphs
  per glyph: u32 code point, u16 advance, i16 x offset, i16 y offset (from the baseline,
             down is positive), u16 width, u16 height, then width*height alpha bytes (0..15)
The box blends the 16 alpha steps itself: no FreeType or PIL in the initramfs.

Usage: mkfont.py out.bin name=latin.ttf:size[,arabic.ttf:size] ...
"""
import struct
import sys
import zlib

from PIL import Image, ImageDraw, ImageFont

CHARS = [chr(c) for c in range(0x20, 0x7F)] + list("°±×·•…–—‘’“”▲▼◀▶●○✓✗←→↑↓")
# Arabic: the letters (for width checks), comma/semicolon/question mark, and the
# presentation forms the box draws (amlx5m.arabic shapes text into them).
ARABIC = [chr(c) for c in range(0x0621, 0x064B)] + ["\u060C", "\u061B", "\u061F", "\u0640"] + \
         [chr(c) for c in range(0xFE70, 0xFEFD)]


def face(name, path, size, arabicPath=None, arabicSize=None):
	font = ImageFont.truetype(path, size)
	ascent, descent = font.getmetrics()
	fonts = [(ch, font) for ch in CHARS]
	if arabicPath:
		arabic = ImageFont.truetype(arabicPath, arabicSize or size)
		fonts += [(ch, arabic) for ch in ARABIC if arabic.getmask(ch).getbbox() or ch in ("\u0640",)]
		a2, d2 = arabic.getmetrics()
		ascent, descent = max(ascent, a2), max(descent, d2)
	glyphs = []
	for ch, font in fonts:
		box = font.getbbox(ch, anchor="ls")  # left, top, right, bottom around the baseline origin
		advance = round(font.getlength(ch))
		if box[2] <= box[0] or box[3] <= box[1]:
			glyphs.append((ord(ch), advance, 0, 0, 0, 0, b""))
			continue
		width, height = box[2] - box[0], box[3] - box[1]
		image = Image.new("L", (width, height), 0)
		ImageDraw.Draw(image).text((-box[0], -box[1]), ch, font=font, fill=255, anchor="ls")
		alpha = bytes((value + 8) * 15 // 255 for value in image.tobytes())
		glyphs.append((ord(ch), advance, box[0], box[1], width, height, alpha))
	out = bytearray()
	encoded = name.encode()
	out += struct.pack("<B", len(encoded)) + encoded
	out += struct.pack("<HHHH", size, ascent + descent, ascent, len(glyphs))
	for code, advance, x, y, w, h, alpha in glyphs:
		out += struct.pack("<IHhhHH", code, advance, x, y, w, h) + alpha
	return bytes(out)


def main(target, specs):
	faces = []
	for spec in specs:
		name, rest = spec.split("=", 1)
		parts = rest.split(",")
		path, size = parts[0].rsplit(":", 1)
		arabicPath = arabicSize = None
		if len(parts) > 1:
			arabicPath, arabicSize = parts[1].rsplit(":", 1)
			arabicSize = int(arabicSize)
		faces.append(face(name, path, int(size), arabicPath, arabicSize))
	data = b"AX5F" + struct.pack("<HH", 1, len(faces)) + b"".join(faces)
	with open(target, "wb") as stream:
		stream.write(zlib.compress(data, 9))
	print(f"{target}: {len(faces)} faces, {len(data)} bytes, {len(zlib.compress(data, 9))} compressed")


if __name__ == "__main__":
	main(sys.argv[1], sys.argv[2:])
