#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Build time (on the PC): the logos at the top of the boot menu, for the box.

The sources are 870x105 pictures on black (share/logos/*.png, one per image team, the name
is the key). The amlx5m logos ("default" for an unknown system, "recovery") are drawn here.
Every logo is scaled to the 1280x720 canvas (580x70) and stored as XRGB8888.

Format (little endian), zlib-compressed as a whole:
  b"AX5L" u16 version=1 u16 logos u16 width u16 height
  per logo: u8 key length, key, then width*height*4 bytes (B G R X)

Usage: mklogos.py share/logos out.bin
"""
import os
import struct
import sys
import zlib

from PIL import Image, ImageDraw, ImageFont

SRC_W, SRC_H = 870, 105
W, H = 580, 70
ACCENT = (42, 173, 215)
WHITE = (245, 248, 250)
FONTS = os.path.join(os.path.dirname(__file__), "fonts")


def word(first, second):
	"""An amlx5m logo: the first word bold in the accent colour, the second regular in white."""
	bold = ImageFont.truetype(os.path.join(FONTS, "Roboto-Bold.ttf"), 76)
	regular = ImageFont.truetype(os.path.join(FONTS, "Roboto-Regular.ttf"), 76)
	gap = 22
	w1, w2 = bold.getlength(first), regular.getlength(second) if second else 0
	total = w1 + (gap + w2 if second else 0)
	image = Image.new("RGB", (SRC_W, SRC_H), (0, 0, 0))
	draw = ImageDraw.Draw(image)
	x = (SRC_W - total) / 2
	draw.text((x, 80), first, font=bold, fill=ACCENT, anchor="ls")
	if second:
		draw.text((x + w1 + gap, 80), second, font=regular, fill=WHITE, anchor="ls")
	return image


def main(folder, target):
	logos = {"default": word("amlx5m", "MultiBoot"), "recovery": word("amlx5m", "Recovery")}
	for name in sorted(os.listdir(folder)):
		if name.endswith(".png"):
			image = Image.open(os.path.join(folder, name)).convert("RGB")
			if image.size != (SRC_W, SRC_H):
				raise SystemExit(f"{name}: {image.size}, wanted {SRC_W}x{SRC_H}")
			logos[name[:-4].lower()] = image
	out = bytearray(b"AX5L" + struct.pack("<HHHH", 1, len(logos), W, H))
	for key, image in logos.items():
		pixels = image.resize((W, H), Image.LANCZOS).convert("RGBX").tobytes("raw", "BGRX")
		encoded = key.encode()
		out += struct.pack("<B", len(encoded)) + encoded + pixels
	data = zlib.compress(bytes(out), 9)
	with open(target, "wb") as stream:
		stream.write(data)
	print(f"{target}: {len(logos)} logos ({', '.join(logos)}), {len(data)} bytes")


if __name__ == "__main__":
	main(sys.argv[1], sys.argv[2])
