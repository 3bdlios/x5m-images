#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# X5M. Copyright 2026 FARES3NZI.
"""Build time (on the PC): the pictures of the X5M plugins, drawn here as SVG.

Usage: mkimages.py out-folder   (needs chromium and Pillow)
Writes 1080/ and 720/ (panels, icons, display segments) and the plugin browser icons. Each
picture has the size it is shown at: Enigma2 enlarges and shrinks without smoothing."""
import math
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image

W, H, SIDE = 1560, 720, 420	# as in X5MLook.py, like the keys of the footer
KEYS = (("red", 44), ("green", 44), ("arrows", 74), ("ok", 58))
ACCENT = "#2AADD7"
OVER = 4	# icons are drawn four times as large and shrunk with a good filter
# Icons on a 48x48 grid: P white, S white and lighter, C the dark colour of the tile.
GLYPH = {
	"boot": '<g class="L" stroke-width="5.600"><path d="M24 5.500v16"/><path d="M14 12.200a16.400 16.400 0 1 0 20 0"/></g>',
	"display": '<rect class="P" x="3" y="9.500" width="42" height="29" rx="6.500"/><g class="K" stroke-width="3.100">'
	           + "".join(f'<path d="M{x} 17.300v4.900M{x} 25.900v4.900M{x + 9} 17.300v4.900M{x + 9} 25.900v4.900M{x + 2.300} 15.300h4.400M{x + 2.300} 24h4.400M{x + 2.300} 32.700h4.400"/>' for x in (10.500, 28.500)) + '</g>',
	"autostart": '<rect class="P" x="3.500" y="7.500" width="41" height="28" rx="6"/><path class="C" d="M26.200 10.800 15.800 23.300h6.500l-1.700 9.200 10.600-12.700h-6.600z"/>'
	             '<path class="l" stroke-width="4" d="M16 41.300h16"/>',
	"timer": '<circle class="P" cx="24" cy="27.500" r="17"/><path class="K" stroke-width="4" d="M24 18v9.800l6.600 4"/><rect class="S" x="18.500" y="2.500" width="11" height="5" rx="2.500"/>'
	         '<path class="l" stroke-width="4" d="m38.600 10.800 2.600 2.600"/>',
	"language": '<mask id="m"><rect width="48" height="48" fill="#fff"/><path d="M8.500 3h16a6 6 0 0 1 6 6v13.500a6 6 0 0 1-6 6H15l-6.500 5.700v-5.800A6 6 0 0 1 2.500 22.500V9a6 6 0 0 1 6-6z" fill="#000" stroke="#000" stroke-width="4.500"/></mask>'
	            '<path class="S" mask="url(#m)" d="M23 18.500h16.500a6 6 0 0 1 6 6V36a6 6 0 0 1-6 6v5L33 42H23a6 6 0 0 1-6-6V24.500a6 6 0 0 1 6-6z"/>'
	            '<path class="P" d="M8.500 3h16a6 6 0 0 1 6 6v13.500a6 6 0 0 1-6 6H15l-6.500 5.700v-5.800A6 6 0 0 1 2.500 22.500V9a6 6 0 0 1 6-6z"/>'
	            '<path class="K" stroke-width="3.300" d="m10.500 22.300 6-13.200 6 13.200M12.700 18h7.600"/>'
	            '<text x="38" y="34" font-family="Noto Kufi Arabic" font-weight="700" font-size="15.500" text-anchor="middle" class="C">\u0639</text>',
	"update": '<path class="P" d="M36 34.500H13.500C7.700 34.500 3 30.200 3 24.700c0-4.900 3.500-8.900 8.300-9.700C12.900 8.900 18.200 4.500 24.500 4.500c6.900 0 12.600 5 13.500 11.600 4 .9 7 4.400 7 8.800 0 5.300-4 9.600-9 9.600z"/>'
	          '<path class="K" stroke-width="4" d="M24 12.800v14.400M17.800 21.400l6.200 6.200 6.200-6.200"/><path class="l" stroke-width="4" d="M15 42h18"/>',
	"recovery": '<circle cx="24" cy="24" r="14" fill="none" stroke="#fff" stroke-width="12"/><circle cx="24" cy="24" r="14" fill="none" class="k" stroke-width="12" stroke-dasharray="8.600 13.391" stroke-dashoffset="-6.700"/>',
	"show": '<rect class="P" x="3" y="12.500" width="42" height="27.500" rx="6.500"/><path class="l" stroke-width="4" d="m16 4 8 7 8-7"/><path class="K" stroke-width="3.800" d="M11 21.500h17M11 30.500h10"/>'
	        '<circle class="K" stroke-width="3.200" cx="34.500" cy="29" r="4.600"/>',
	"sun": '<circle class="P" cx="24" cy="24" r="9.500"/><g class="L" stroke-width="4.400"><path d="M24 4.500v4M24 39.500v4M4.500 24h4M39.500 24h4"/></g>'
	       '<g class="l" stroke-width="4.400"><path d="m10.200 10.200 2.800 2.800M35 35l2.800 2.800M37.800 10.200 35 13M13 35l-2.800 2.800"/></g>',
	"moon": '<path class="P" d="M41.500 29.300A19 19 0 1 1 19.200 5.700a15.500 15.500 0 0 0 22.300 23.600z"/><path class="S" d="m33.500 4.500 1.700 4.800 4.800 1.700-4.800 1.700-1.700 4.800-1.700-4.800L27 11l4.800-1.700zM42 17.200l1 2.800 2.800 1-2.800 1-1 2.800-1-2.800-2.800-1 2.800-1z"/>',
	"scroll": '<g stroke-width="5"><path class="l" d="M5 13.500h15M5 34.500h15"/><path class="L" d="M5 24h34M29.500 13.500 40.500 24l-11 10.500"/></g>',
	"test": '<circle class="P" cx="24" cy="24" r="19.500"/><path class="K" stroke-width="5" d="m15 24.800 6.400 6.400L33.500 18"/>',
}
TILE = {	# light, middle, dark
	"boot": ("#62DCFF", "#1E9FE6", "#0A5AAB"), "display": ("#6BF3C6", "#1FC08D", "#08745A"),
	"autostart": ("#FFD06B", "#FF9A2B", "#D9570C"), "timer": ("#6FD6FF", "#2F93EA", "#1A56BD"),
	"language": ("#CDA8FF", "#8E60F2", "#5430BE"), "update": ("#74EDB4", "#25BC7E", "#0A7650"),
	"recovery": ("#FFA596", "#F4565F", "#B8233F"), "show": ("#6BE0F8", "#22A8D8", "#0C659A"),
	"sun": ("#FFE27A", "#FFB225", "#DF7207"), "moon": ("#B4B8FF", "#7177F2", "#3A3EB0"),
	"scroll": ("#74EDB4", "#25BC7E", "#0A7650"), "test": ("#FFACCE", "#EF5E9A", "#B32A69"),
}
# kernel map_to_7segment.h (a = bit 0 ... g = bit 6): what the front display really shows
SEG7 = {" ": 0x00, "-": 0x40, "_": 0x08, "+": 0x70, "=": 0x48, "/": 0x52, "'": 0x20, ".": 0x80,
        "0": 0x3F, "1": 0x06, "2": 0x5B, "3": 0x4F, "4": 0x66, "5": 0x6D, "6": 0x7D, "7": 0x07, "8": 0x7F, "9": 0x6F,
        "A": 0x77, "B": 0x7C, "C": 0x39, "D": 0x5E, "E": 0x79, "F": 0x71, "G": 0x3D, "H": 0x76, "I": 0x30, "J": 0x1E,
        "K": 0x75, "L": 0x38, "M": 0x55, "N": 0x54, "O": 0x3F, "P": 0x73, "Q": 0x67, "R": 0x50, "S": 0x6D, "T": 0x78,
        "U": 0x3E, "V": 0x1C, "W": 0x6A, "X": 0x76, "Y": 0x6E, "Z": 0x5B}




def squircle(x, y, w, h, corner, n=4.300):
	"""A rounded rectangle whose corners flow into the sides."""
	points = []
	for cx, cy, a in ((x + w - corner, y + corner, -90), (x + w - corner, y + h - corner, 0), (x + corner, y + h - corner, 90), (x + corner, y + corner, 180)):
		for i in range(0, 91, 5):
			t = math.radians(a + i)
			c, s = math.cos(t), math.sin(t)
			points.append(f"{cx + corner * math.copysign(abs(c) ** (2 / n), c):.3f} {cy + corner * math.copysign(abs(s) ** (2 / n), s):.3f}")
	return "M" + "L".join(points) + "z"


def surface(name, x, y, w, h, corner, shadow=True):
	"""The coloured tile: colour from light to dark, light from above, an edge, a shadow."""
	light, middle, dark = TILE[name]
	d = squircle(x, y, w, h, corner)
	unit = min(w, h) / 72
	return (f'<defs><linearGradient id="c" x1=".1" y1="0" x2=".75" y2="1"><stop offset="0" stop-color="{light}"/><stop offset=".48" stop-color="{middle}"/><stop offset="1" stop-color="{dark}"/></linearGradient>'
	        '<radialGradient id="h" cx=".3" cy="-.1" r=".95"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset=".55" stop-color="#fff" stop-opacity=".09"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
	        '<linearGradient id="e" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".6"/><stop offset=".45" stop-color="#fff" stop-opacity=".12"/><stop offset="1" stop-color="#000" stop-opacity=".22"/></linearGradient>'
	        '<linearGradient id="w" gradientUnits="userSpaceOnUse" x1="0" y1="2" x2="0" y2="46"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#E2F0F9"/></linearGradient>'
	        f'<filter id="b" x="-.3" y="-.3" width="1.600" height="1.600"><feGaussianBlur stdDeviation="{1.900 * unit}"/></filter>'
	        '<filter id="g" x="-.3" y="-.3" width="1.600" height="1.600"><feDropShadow dx="0" dy="1.500" stdDeviation="1.300" flood-color="#04121C" flood-opacity=".42"/></filter></defs>'
	        + (f'<path d="{d}" transform="translate(0 {2.200 * unit})" fill="#000" fill-opacity=".5" filter="url(#b)"/>' if shadow else "")
	        + f'<path d="{d}" fill="url(#c)"/><path d="{d}" fill="url(#h)"/>'
	        f'<path d="{squircle(x + .7 * unit, y + .7 * unit, w - 1.400 * unit, h - 1.400 * unit, corner - .7 * unit)}" fill="none" stroke="url(#e)" stroke-width="{1.300 * unit}"/>')


def glyph(name, x, y, size, color=None):
	dark = color or TILE[name][2]
	art = GLYPH[name]
	for cls, style in (("P", 'fill="url(#w)"'), ("S", 'fill="#fff" fill-opacity=".62"'), ("C", f'fill="{dark}"'),
	                   ("L", 'fill="none" stroke="#fff" stroke-linecap="round" stroke-linejoin="round"'),
	                   ("l", 'fill="none" stroke="#fff" stroke-opacity=".62" stroke-linecap="round" stroke-linejoin="round"'),
	                   ("K", f'fill="none" stroke="{dark}" stroke-linecap="round" stroke-linejoin="round"'), ("k", f'stroke="{dark}" stroke-opacity=".8"')):
		art = art.replace(f'class="{cls}"', style)
	return f'<g transform="translate({x} {y}) scale({size / 48})"><g filter="url(#g)">{art}</g></g>'


def tile(name, size):
	"""The icon of a row: a tile of nine tenths of the picture, the rest is for its shadow."""
	edge = size * .9
	x = (size - edge) / 2
	art = edge * .62
	return surface(name, x, x - size * .012, edge, edge, edge * .36) + glyph(name, (size - art) / 2, (size - art) / 2 - size * .012, art)


def key(name, x, y, w):
	"""A key of the remote control, in the footer."""
	if name in ("red", "green"):
		light, dark = {"red": ("#FF7A70", "#D12F35"), "green": ("#58E39A", "#189257")}[name]
		return (f'<defs><linearGradient id="k{name}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{light}"/><stop offset="1" stop-color="{dark}"/></linearGradient></defs>'
		        f'<rect x="{x}" y="{y + 7}" width="{w}" height="22" rx="7" fill="url(#k{name})"/><rect x="{x + .7}" y="{y + 7.700}" width="{w - 1.400}" height="20.600" rx="6.300" fill="none" stroke="#fff" stroke-opacity=".32" stroke-width="1.400"/>')
	body = (f'<rect x="{x}" y="{y}" width="{w}" height="36" rx="10" fill="#fff" fill-opacity=".1"/><rect x="{x + .75}" y="{y + .75}" width="{w - 1.500}" height="34.500" rx="9.300" fill="none" stroke="#fff" stroke-opacity=".34" stroke-width="1.500"/>')
	if name == "ok":
		return body + f'<text x="{x + w / 2}" y="{y + 25}" font-family="Roboto" font-weight="700" font-size="20" text-anchor="middle" fill="#fff">OK</text>'
	m = y + 18
	return body + (f'<path d="M{x + 28} {m - 7.500}v15l-11.500-7.500zM{x + w - 28} {m - 7.500}v15l11.500-7.500z" fill="#fff" stroke="#fff" stroke-width="2" stroke-linejoin="round"/>')


def panel(rtl, icon):
	flip = f'transform="translate({W} 0) scale(-1 1)"' if rtl else ""
	light, middle, dark = TILE[icon]
	big, left = 188, (W - SIDE if rtl else 0) + (SIDE - 188) / 2
	step = (W - SIDE - 64) / len(KEYS)
	keys = ""
	for i, (name, w) in enumerate(KEYS):
		x = SIDE + 40 + i * step
		keys += key(name, W - x - w if rtl else x, H - 60, w)
	return f'''<defs><linearGradient id="pb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#17222D"/><stop offset="1" stop-color="#0B1117"/></linearGradient>
	<linearGradient id="ps" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1C303E"/><stop offset="1" stop-color="#101A22"/></linearGradient>
	<radialGradient id="pg" cx=".5" cy=".19" r=".62"><stop offset="0" stop-color="{middle}" stop-opacity=".42"/><stop offset=".6" stop-color="{dark}" stop-opacity=".12"/><stop offset="1" stop-color="{dark}" stop-opacity="0"/></radialGradient>
	<linearGradient id="pe" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8FB4C8" stop-opacity=".75"/><stop offset="1" stop-color="#3E5665" stop-opacity=".55"/></linearGradient>
	<clipPath id="pc"><path d="{squircle(0, 0, W, H, 44)}"/></clipPath></defs>
	<g {flip}><g clip-path="url(#pc)"><rect width="{W}" height="{H}" fill="url(#pb)"/><rect width="{SIDE}" height="{H}" fill="url(#ps)"/>
	<rect width="{SIDE}" height="{H}" fill="url(#pg)"/><rect x="{SIDE}" width="2" height="{H}" fill="#fff" fill-opacity=".07"/>
	<rect x="{SIDE + 32}" y="{H - 84}" width="{W - SIDE - 64}" height="2" fill="#fff" fill-opacity=".08"/></g>
	<path d="{squircle(1, 1, W - 2, H - 2, 43)}" fill="none" stroke="url(#pe)" stroke-width="2"/></g>
	<g transform="translate({left} 40)">{tile(icon, big)}</g>{keys}'''


def segments(code):
	"""One position of the display, 36x60, lit segments bright and the others faint."""
	bars = ["M9 6H27", "M29.500 8.500V27", "M29.500 33V51.500", "M9 54H27", "M6.500 33V51.500", "M6.500 8.500V27", "M9.500 30H26.500"]
	out = ""
	for bit, d in enumerate(bars):
		on = code >> bit & 1
		if on:
			out += f'<path d="{d}" stroke="#3CFFB0" stroke-opacity=".28" stroke-width="8"/>'
		out += f'<path d="{d}" stroke="{"#7DFFD0" if on else "#3CFFB0"}" stroke-opacity="{1 if on else .09}" stroke-width="4"/>'
	if code & 0x80:
		out += '<circle cx="33.500" cy="56" r="2.400" fill="#7DFFD0"/>'
	return f'<g transform="skewX(-5) translate(3 0)" stroke-linecap="round" fill="none">{out}</g>'



def choice(w=360, h=60):
	"""Behind a value that the arrow keys change."""
	m = h / 2
	return (f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="17" fill="#fff" fill-opacity=".075"/><rect x="1.500" y="1.500" width="{w - 3}" height="{h - 3}" rx="16.500" fill="none" stroke="#fff" stroke-opacity=".16" stroke-width="1.500"/>'
	        f'<g fill="none" stroke="#fff" stroke-opacity=".92" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><path d="M{30} {m - 9.500}L{20.500} {m}L{30} {m + 9.500}M{w - 30} {m - 9.500}L{w - 20.500} {m}L{w - 30} {m + 9.500}"/></g>')


def browser(name, word):
	"""The icon in the plugin list, 150x60."""
	return (surface(name, 1, 1, 148, 58, 19, shadow=False) + glyph(name, 13, 10, 40)
	        + '<g filter="url(#g)" fill="#fff" font-family="Roboto" font-weight="700">'
	        + (f'<text x="64" y="33" font-size="28">X5M</text><text x="65" y="48.500" font-size="12.500" letter-spacing="1.700">{word}</text></g>' if word
	           else '<text x="64" y="42" font-size="34">X5M</text></g>'))


def draw(jobs, target, over):
	"""Draws (file, width, height, view width, view height, svg) on one page and cuts it up."""
	fonts = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "amlx5m", "tools", "fonts"))
	css = "".join(f"@font-face{{font-family:Roboto;font-weight:{w};src:url('file://{fonts}/Roboto-{n}.ttf')}}" for w, n in ((400, "Regular"), (700, "Bold")))
	x = y = row = 0
	places, body = [], ""
	for name, w, h, vw, vh, svg in sorted(jobs, key=lambda j: -j[2]):
		if x and x + w > 1600:
			x, y, row = 0, y + row + 4, 0
		places.append((name, x, y, w, h))
		# ids are document wide: one namespace a picture
		n = f"n{len(places)}"
		svg = re.sub(r'id="([^"]+)"', rf'id="{n}\1"', svg)
		svg = re.sub(r"url\(#([^)]+)\)", rf"url(#{n}\1)", svg)
		body += f'<svg style="position:absolute;left:{x}px;top:{y}px" width="{w}" height="{h}" viewBox="0 0 {vw} {vh}">{svg}</svg>'
		x, row = x + w + 4, max(row, h)
	height = y + row + 4
	with tempfile.TemporaryDirectory() as tmp:
		page, shot = os.path.join(tmp, "p.html"), os.path.join(tmp, "p.png")
		with open(page, "w") as f:
			f.write(f"<!doctype html><meta charset=utf-8><style>{css}body{{margin:0;background:transparent}}</style>{body}")
		subprocess.run(["chromium", "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars", f"--user-data-dir={tmp}/u",
		                "--default-background-color=00000000", f"--force-device-scale-factor={over}", f"--window-size=1600,{height}",
		                f"--screenshot={shot}", "--virtual-time-budget=2000", "file://" + page], check=True, capture_output=True, timeout=50)
		sheet = Image.open(shot).convert("RGBA")
	assert sheet.size[0] >= 1600 * over and sheet.size[1] >= height * over, (sheet.size, height)
	for name, x, y, w, h in places:
		path = os.path.join(target, name)
		os.makedirs(os.path.dirname(path), exist_ok=True)
		picture = sheet.crop((x * over, y * over, (x + w) * over, (y + h) * over))
		if over > 1:
			picture = picture.resize((w, h), Image.LANCZOS)
		picture.save(path, optimize=True)
	return len(places)


def main(target):
	panels, icons = [], []	# (file, width, height, view width, view height, svg)
	for folder, scale in (("1080", 1), ("720", 2 / 3)):
		def add(jobs, name, w, h, svg):
			jobs.append((f"{folder}/{name}.png", round(w * scale), round(h * scale), w, h, svg))
		for icon in ("boot", "display"):	# the panel with the large icon: Enigma2 blends one picture over another badly
			add(panels, "panel-" + icon, W, H, panel(False, icon))
			add(panels, "panel-" + icon + "-rtl", W, H, panel(True, icon))
		for name in TILE:
			if name not in ("boot", "display"):
				add(icons, name, 84, 84, tile(name, 84))
		add(icons, "choice", 360, 60, choice())
		add(icons, "ok", 81, 54, f'<g transform="scale({81 / 58} {81 / 58}) translate(0 {(54 * 58 / 81 - 36) / 2})">{key("ok", 1, 0, 56)}</g>')
		for ch, code in SEG7.items():
			add(icons, "seg-%02x" % ord(ch), 36, 60, segments(code))
			if ch.isdigit():	# with the dot that stands for the colon of the time
				add(icons, "segd-%02x" % ord(ch), 36, 60, segments(code | 0x80))
	for name, word in (("boot", "BOOT"), ("display", "DISPLAY")):
		icons.append((f"browser-{name}-fhd.png", 150, 60, 150, 60, browser(name, word)))
		icons.append((f"browser-{name}.png", 100, 40, 150, 60, browser(name, "")))
	print(draw(panels, target, 1) + draw(icons, target, OVER), "pictures")


if __name__ == "__main__":
	main(sys.argv[1])
