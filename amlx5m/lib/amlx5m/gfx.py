# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Drawing for the boot menu: filled rectangles and text into an XRGB8888 canvas.

Pure Python on bytearrays: whole rows are written with slice assignment, glyph rows are
built from a 16-step colour table, so a menu screen takes a few tens of milliseconds.
"""
import struct
import zlib


def rgb(value):
	"""0xRRGGBB -> 4 bytes of an XRGB8888 pixel (little endian: B G R X)."""
	return struct.pack("<I", value | 0xFF000000)


class Glyph:
	__slots__ = ("advance", "x", "y", "width", "height", "alpha")


class Face:
	def __init__(self, name, size, lineHeight, ascent):
		self.name, self.size, self.lineHeight, self.ascent = name, size, lineHeight, ascent
		self.glyphs = {}
		self._rows = {}  # (code, fg, bg) -> list of row bytes

	def glyph(self, ch):
		return self.glyphs.get(ord(ch)) or self.glyphs.get(ord("?"))

	def width(self, text):
		return sum(self.glyph(ch).advance for ch in text)

	def fit(self, text, width, rtl=False):
		"""text, shortened with "…" if it is wider than width (from the left in visual
		right-to-left text, whose end is on the left)."""
		if self.width(text) <= width:
			return text
		if rtl:
			return self.fit(text[::-1], width)[::-1]
		ell = self.glyph("…").advance
		out, used = "", 0
		for ch in text:
			used += self.glyph(ch).advance
			if used + ell > width:
				break
			out += ch
		return out.rstrip() + "…"

	def rows(self, g, code, fg, bg):
		key = (code, fg, bg)
		rows = self._rows.get(key)
		if rows is None:
			table = blendTable(fg, bg)
			rows = [b"".join(table[a] for a in g.alpha[r * g.width:(r + 1) * g.width]) for r in range(g.height)]
			self._rows[key] = rows
		return rows


_tables = {}


def blendTable(fg, bg):
	"""16 pixels from bg (alpha 0) to fg (alpha 15)."""
	key = (fg, bg)
	table = _tables.get(key)
	if table is None:
		fr, fgc, fb = fg >> 16 & 255, fg >> 8 & 255, fg & 255
		br, bgc, bb = bg >> 16 & 255, bg >> 8 & 255, bg & 255
		table = []
		for a in range(16):
			mix = lambda f, b: (f * a + b * (15 - a) + 7) // 15
			table.append(rgb(mix(fr, br) << 16 | mix(fgc, bgc) << 8 | mix(fb, bb)))
		_tables[key] = table
	return table


def loadFonts(path):
	"""{name: Face} from an amlx5m font file (tools/mkfont.py)."""
	with open(path, "rb") as stream:
		data = zlib.decompress(stream.read())
	if data[:4] != b"AX5F":
		raise ValueError(f"{path}: not an amlx5m font")
	_, count = struct.unpack_from("<HH", data, 4)
	pos, faces = 8, {}
	for _ in range(count):
		length = data[pos]
		name = data[pos + 1:pos + 1 + length].decode()
		pos += 1 + length
		size, lineHeight, ascent, glyphs = struct.unpack_from("<HHHH", data, pos)
		pos += 8
		face = Face(name, size, lineHeight, ascent)
		for _ in range(glyphs):
			code, advance, x, y, w, h = struct.unpack_from("<IHhhHH", data, pos)
			pos += 14
			g = Glyph()
			g.advance, g.x, g.y, g.width, g.height = advance, x, y, w, h
			g.alpha = data[pos:pos + w * h]
			pos += w * h
			face.glyphs[code] = g
		faces[name] = face
	return faces


def loadLogos(path):
	"""{key: Canvas} from an amlx5m logo file (tools/mklogos.py); {} if it is missing."""
	try:
		with open(path, "rb") as stream:
			data = zlib.decompress(stream.read())
	except OSError:
		return {}
	if data[:4] != b"AX5L":
		raise ValueError(f"{path}: not an amlx5m logo file")
	_, count, width, height = struct.unpack_from("<HHHH", data, 4)
	pos, logos, size = 12, {}, width * height * 4
	for _ in range(count):
		length = data[pos]
		key = data[pos + 1:pos + 1 + length].decode()
		pos += 1 + length
		logo = Canvas(width, height)
		logo.pixels[:] = data[pos:pos + size]
		pos += size
		logos[key] = logo
	return logos


def ring(radius, thickness, part, color, track, bg):
	"""A ring sprite (a square Canvas): the arc from 12 o'clock clockwise over part (0..1) in
	color, the rest in track, anti-aliased (2x2 samples) against the plain bg."""
	import math
	size = 2 * radius + 2
	c = Canvas(size, size)
	c.fill(0, 0, size, size, bg)
	centre = size / 2
	outer, inner = radius, max(0, radius - thickness)
	limit = part * 2 * math.pi
	for yy in range(size):
		for xx in range(size):
			inside = 0
			for sy in (0.25, 0.75):
				for sx in (0.25, 0.75):
					dx, dy = xx + sx - centre, yy + sy - centre
					inside += (inner * inner <= dx * dx + dy * dy if inner else True) and dx * dx + dy * dy <= outer * outer
			if not inside:
				continue
			angle = math.atan2(dx, -dy) % (2 * math.pi)
			fg = color if angle <= limit else track
			base = yy * c.stride + xx * 4
			c.pixels[base:base + 4] = blendTable(fg, bg)[inside * 15 // 4]
	return c


class Canvas:
	"""width x height XRGB8888 pixels in a bytearray (stride width * 4)."""

	def __init__(self, width, height):
		self.width, self.height = width, height
		self.stride = width * 4
		self.pixels = bytearray(self.stride * height)

	def fill(self, x, y, w, h, color):
		x0, y0 = max(0, x), max(0, y)
		x1, y1 = min(self.width, x + w), min(self.height, y + h)
		if x1 <= x0 or y1 <= y0:
			return
		row = rgb(color) * (x1 - x0)
		start, end = x0 * 4, x1 * 4
		for yy in range(y0, y1):
			base = yy * self.stride
			self.pixels[base + start:base + end] = row

	def gradient(self, x, y, w, h, top, bottom):
		"""Vertical gradient from top to bottom colour."""
		for i in range(h):
			t = i / max(1, h - 1)
			c = 0
			for shift in (16, 8, 0):
				a, b = top >> shift & 255, bottom >> shift & 255
				c |= int(a + (b - a) * t + 0.5) << shift
			self.fill(x, y + i, w, 1, c)

	def round(self, x, y, w, h, r, color, bg):
		"""Filled rectangle with radius r corners, anti-aliased against the plain bg."""
		r = max(0, min(r, w // 2, h // 2))
		self.fill(x, y + r, w, h - 2 * r, color)
		rowBg = bg if callable(bg) else (lambda yy: bg)  # bg may follow a gradient row by row
		for i in range(r):
			# coverage of each corner row, 4x horizontal supersampling
			dy = r - i - 0.5
			for j in range(r):
				cover = 0
				for sub in range(4):
					dx = r - j - 0.5 + (sub - 1.5) / 4
					cover += dx * dx + dy * dy <= r * r
				a = cover * 15 // 4
				if a == 0:
					continue  # outside the arc: what is underneath stays
				for yy in (y + i, y + h - 1 - i):
					px = blendTable(color, rowBg(yy))[a]
					for xx in (x + j, x + w - 1 - j):
						if 0 <= xx < self.width and 0 <= yy < self.height:
							base = yy * self.stride + xx * 4
							self.pixels[base:base + 4] = px
			self.fill(x + r, y + i, w - 2 * r, 1, color)
			self.fill(x + r, y + h - 1 - i, w - 2 * r, 1, color)

	def roundFrame(self, x, y, w, h, r, color, inner, bg, thickness=3):
		"""A rounded outline: color ring of the given thickness around an inner fill."""
		self.round(x, y, w, h, r, color, bg)
		self.round(x + thickness, y + thickness, w - 2 * thickness, h - 2 * thickness, max(0, r - thickness), inner, color)

	def frame(self, x, y, w, h, color, thickness=2):
		self.fill(x, y, w, thickness, color)
		self.fill(x, y + h - thickness, w, thickness, color)
		self.fill(x, y, thickness, h, color)
		self.fill(x + w - thickness, y, thickness, h, color)

	def text(self, face, x, baseline, text, fg, bg):
		"""Draws text on a plain bg (the blend assumes bg behind every glyph). Returns the end x."""
		for ch in text:
			g = face.glyph(ch)
			if g.width:
				gx, gy = x + g.x, baseline + g.y
				rows = face.rows(g, ord(ch), fg, bg)
				for r, row in enumerate(rows):
					yy = gy + r
					if 0 <= yy < self.height and gx >= 0 and gx + g.width <= self.width:
						base = yy * self.stride + gx * 4
						self.pixels[base:base + len(row)] = row
			x += g.advance
		return x

	def blit(self, src, x, y):
		"""Copies another canvas (a cached sprite) to x, y, clipped to this one."""
		x0, y0 = max(0, x), max(0, y)
		x1, y1 = min(self.width, x + src.width), min(self.height, y + src.height)
		if x1 <= x0 or y1 <= y0:
			return
		sx = (x0 - x) * 4
		n = (x1 - x0) * 4
		for yy in range(y0, y1):
			s0 = (yy - y) * src.stride + sx
			d0 = yy * self.stride + x0 * 4
			self.pixels[d0:d0 + n] = src.pixels[s0:s0 + n]

	def copyTo(self, memory, pitch):
		"""Copies the canvas into a mapped buffer with the given line pitch."""
		if pitch == self.stride:
			memory[:len(self.pixels)] = self.pixels
			return
		for yy in range(self.height):
			memory[yy * pitch:yy * pitch + self.stride] = self.pixels[yy * self.stride:(yy + 1) * self.stride]


class Mirror:
	"""A right-to-left view of a canvas: x runs from the right edge. Shapes are mirrored and
	text ends where left-to-right text would start, so one layout serves both directions."""

	def __init__(self, canvas):
		self.c = canvas
		self.width, self.height = canvas.width, canvas.height

	def _x(self, x, w):
		return self.width - x - w

	def fill(self, x, y, w, h, color):
		self.c.fill(self._x(x, w), y, w, h, color)

	def gradient(self, x, y, w, h, top, bottom):
		self.c.gradient(self._x(x, w), y, w, h, top, bottom)

	def round(self, x, y, w, h, r, color, bg):
		self.c.round(self._x(x, w), y, w, h, r, color, bg)

	def roundFrame(self, x, y, w, h, r, color, inner, bg, thickness=3):
		self.c.roundFrame(self._x(x, w), y, w, h, r, color, inner, bg, thickness)

	def frame(self, x, y, w, h, color, thickness=2):
		self.c.frame(self._x(x, w), y, w, h, color, thickness)

	def text(self, face, x, baseline, text, fg, bg):
		w = face.width(text)
		self.c.text(face, self._x(x, w), baseline, text, fg, bg)
		return x + w

	def blit(self, src, x, y):
		self.c.blit(src, self._x(x, src.width), y)
