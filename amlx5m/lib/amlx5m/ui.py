# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""The amlx5m look: boot menu with system cards, recovery with sections, emergency recovery.

Everything is drawn on a 1280x720 canvas (gfx.Canvas) that the OSD scales to the output.
Functions only draw; state (selection, countdown, animation time) comes from the caller.
"""
from . import arabic, gfx, i18n

W, H = 1280, 720
T = i18n.Language("en")  # translator of the screens; setLanguage() changes it


def setLanguage(code):
	global T
	T = i18n.Language(code)


def view(c):
	"""The canvas as the layout sees it: mirrored for a right-to-left language."""
	return gfx.Mirror(c) if T.rtl else c

# palette
BG_TOP = 0x0B1117
BG_BOTTOM = 0x131E28
PANEL = 0x18232E
PANEL_HI = 0x1E2C39
LINE = 0x283746
TEXT = 0xE8EDF1
DIM = 0x8796A3
FAINT = 0x56687A
ACCENT = 0x2BB3BF
ACCENT_DEEP = 0x17616A
CARD_SEL = 0x1B3B45
WARN = 0xE8B75A
DANGER = 0xE06C5A
DANGER_DEEP = 0x5A2620
OK = 0x5FC98B

# section list of the recovery: (code, label)
SECTIONS = (("systems", "Systems"), ("boot", "Boot"), ("remote", "Remote control"),
            ("network", "Network"), ("device", "Device"), ("advanced", "Advanced"), ("power", "Power"))


_cache = {}


def cached(key, width, height, draw):
	"""A sprite drawn once by draw(canvas) and kept: the box redraws a menu frame by copying
	these instead of drawing rounded shapes and text again (Python is slow on the box)."""
	key = (T.code,) + key
	sprite = _cache.get(key)
	if sprite is None:
		sprite = gfx.Canvas(width, height)
		draw(view(sprite) if T.rtl else sprite)
		_cache[key] = sprite
		if len(_cache) > 200:
			_cache.pop(next(iter(_cache)))
	return sprite


def ease(t):
	"""Ease-out cubic, t in 0..1."""
	t = min(1.0, max(0.0, t))
	return 1 - (1 - t) ** 3


def background(c):
	c.gradient(0, 0, W, H, BG_TOP, BG_BOTTOM)


def bgAt(y):
	"""The background colour at row y (for text drawn straight on the gradient)."""
	t = y / (H - 1)
	out = 0
	for shift in (16, 8, 0):
		a, b = BG_TOP >> shift & 255, BG_BOTTOM >> shift & 255
		out |= int(a + (b - a) * t + 0.5) << shift
	return out


def pill(c, f, x, y, text, fg, fill, bg, face="label", padX=12, h=28):
	"""A small rounded label; returns its width."""
	face = f[face]
	w = face.width(text) + 2 * padX
	c.round(x, y, w, h, h // 2, fill, bg)
	c.text(face, x + padX, y + h // 2 + capHeight(face) // 2, text, fg, fill)
	return w


def capHeight(face):
	g = face.glyphs.get(ord("H"))
	return -g.y if g else face.ascent * 7 // 10


def topBar(c, f, right, brandColor=ACCENT):
	c.text(f["card"], 64, 62, "amlx5m", brandColor, bgAt(62))
	x = 64 + f["card"].width("amlx5m") + 14
	c.text(f["tiny"], x, 60, T("boot system"), DIM, bgAt(60))
	rw = f["small"].width(right)
	c.text(f["small"], W - 64 - rw, 60, right, DIM, bgAt(60))
	c.fill(64, 84, W - 128, 1, LINE)


def keyHints(c, f, hints, y=H - 34):
	"""Footer: [KEY] action pairs."""
	x = 64
	for key, action in hints:
		key, action = T(key), T(action)
		x += pill(c, f, x, y - 20, key, TEXT, PANEL_HI, bgAt, face="label", padX=9, h=26) + 8
		c.text(f["tiny"], x, y - 1, action, DIM, bgAt(y))
		x += f["tiny"].width(action) + 28


# ---------------------------------------------------------------- boot menu

# The boot menu: black screen, the logo of the selected system at the top, a wheel of the
# entries in the middle, a countdown ring and a help line. Sizes are those of the 1920x1080
# design scaled to the 1280x720 canvas.
MENU_BG = 0x000000
LOGO_Y = 88
COUNTER_Y = 239                          # centre of "Slot n / m"
WHEEL_Y = {0: 397, 1: 337, 2: 289}       # centre of an entry above (and mirrored below) the selection
WHEEL_Y_BELOW = {0: 397, 1: 460, 2: 510}
WHEEL_COLORS = {0: 0xF5F8FA, 1: 0xA5A5A3, 2: 0x6E6E6D}
WHEEL_LINES = (361, 435)
WHEEL_LINE = 0x324250
WHEEL_MIN_LINE = 587
WHEEL_MARGIN = 40
DOT_GAP, LINE_PAD = 25, 55
COUNTER = 0xBEBCB8
RING_X, RING_Y, RING_R, RING_T = W // 2 - 120, 586, 20, 4
RING_TRACK = 0x28343E
HELP_Y, HELP = 634, 0x969795
ACCENT_MENU = 0x2AADD7

LOGOS = "/usr/share/amlx5m/amlx5m-logos.bin"
_logos = {}


def logos():
	if not _logos:
		_logos.update(gfx.loadLogos(LOGOS))
	return _logos


def logo(key):
	"""The logo canvas of an entry (logo key), the amlx5m default for an unknown system."""
	return logos().get(key) or logos().get("default")


def logoKey(distro):
	"""The logo of an image by its distro name: the longest logo key the name starts with."""
	logos()
	name = "".join(ch for ch in distro.lower() if ch.isalnum() or ch == "-")
	keys = [k for k in _logos if k not in ("default", "recovery", "android") and name.startswith(k)]
	return max(keys, key=len) if keys else "default"


def slotLabel(text, n):
	"""The label "<image> - Slot n", ready to draw. In Arabic the image name (Latin, with brackets) stays
	one left-to-right block left of the Arabic "slot n", which is read first."""
	if T.rtl:
		return f"{text} - {T('Slot {n}', n=n)}"
	return T("{name} - Slot {n}", name=text, n=n)


def centred(c, face, cy, text, fg, bg=MENU_BG):
	"""Text centred on the screen, its capitals centred on row cy; returns (x, width)."""
	w = face.width(text)
	x = (W - w) // 2
	c.text(face, x, cy + capHeight(face) // 2, text, fg, bg)
	return x, w


def wheelText(f, text, rank):
	"""The face and the (shortened) text of an entry at distance rank from the selection."""
	face = f[f"wheel{min(rank, 2)}"]
	room = W - 2 * WHEEL_MARGIN - (2 * LINE_PAD if rank == 0 else 0)
	if rank == 0 and face.width(text) > room:
		face = f["wheel1"]
	return face, face.fit(text, room, T.rtl)


def wheelY(p):
	"""Centre row of an entry at (fractional) position p from the selection."""
	table = WHEEL_Y if p < 0 else WHEEL_Y_BELOW
	a = min(2, int(abs(p)))
	b = min(3, a + 1)
	ya = table[a]
	yb = table[b] if b <= 2 else table[2] + (table[2] - table[1])
	return int(ya + (yb - ya) * (abs(p) - a) + 0.5)


def bootMenu(c, f, state):
	"""state: dict with
	  entries: [{"label": text, "logo": logo key, "counter": text}] in wheel order
	  index: selected entry, sel: its animated position (float)
	  left: seconds of the countdown or None (stopped), total: countdown length
	  hint: a warning instead of the countdown (e.g. no remote taught), keys: help line texts
	"""
	entries = state["entries"]
	index = state["index"]
	sel = state.get("sel", index)
	base = cached(("menu-black",), W, H, lambda v: v.fill(0, 0, W, H, MENU_BG))
	c.pixels[:] = base.pixels
	if not entries:
		return
	current = entries[index]
	# logo and counter
	pic = logo(current.get("logo", "default"))
	if pic:
		c.blit(pic, (W - pic.width) // 2, LOGO_Y)
	if current.get("counter"):
		centred(c, f["wheel1"], COUNTER_Y, current["counter"], COUNTER)
	# the wheel
	settled = abs(sel - index) < 0.01
	for i, entry in enumerate(entries):
		p = i - sel
		if abs(p) > 2.4:
			continue
		rank = int(abs(p) + 0.5)
		face, text = wheelText(f, entry["label"], rank)
		sprite = cached(("wheel", text, rank), face.width(text) + 2, face.lineHeight + 4,
		                lambda v, fc=face, tx=text, r=rank: (v.fill(0, 0, W, H, MENU_BG),
		                v.text(fc, 1, 2 + fc.ascent, tx, WHEEL_COLORS[min(r, 2)], MENU_BG)))
		cy = wheelY(p)
		top = cy + capHeight(face) // 2 - face.ascent - 2
		c.blit(sprite, (W - sprite.width) // 2, top)
		if rank == 0 and settled:
			w = face.width(text)
			lineW = max(WHEEL_MIN_LINE, w + 2 * LINE_PAD)
			for ly in WHEEL_LINES:
				c.fill((W - lineW) // 2, ly, lineW, 1, WHEEL_LINE)
			for dx in (-(w // 2 + DOT_GAP), w // 2 + DOT_GAP):
				dot = cached(("dot",), 12, 12, lambda v: v.blit(gfx.ring(5, 6, 1.0, ACCENT_MENU, ACCENT_MENU, MENU_BG), 0, 0))
				c.blit(dot, W // 2 + dx - 6, cy - 6)
	# countdown or hint
	left, total = state.get("left"), state.get("total", 10)
	if state.get("hint"):
		centred(c, f["help"], RING_Y, T(state["hint"]), WARN)
	elif left is not None:
		step = int(60 * max(0.0, min(1.0, left / max(total, 0.1))) + 0.99)
		sprite = cached(("ring", step), 2 * RING_R + 2, 2 * RING_R + 2,
		                lambda v, k=step: v.blit(gfx.ring(RING_R, RING_T, k / 60, ACCENT_MENU, RING_TRACK, MENU_BG), 0, 0))
		v = view(c)
		v.blit(sprite, RING_X - RING_R - 1, RING_Y - RING_R - 1)
		text = T("Starting in {s} s", s=int(left + 0.99))
		face = f["wheel1"]
		v.text(face, RING_X + RING_R + 25, RING_Y + capHeight(face) // 2, text, WHEEL_COLORS[0], MENU_BG)
	else:
		centred(c, f["wheel1"], RING_Y, "OK", ACCENT_MENU)
	# help line
	keys = [T(k) for k in state.get("keys", ("Arrows to select", "OK to start", "EXIT for recovery"))]
	face = f["help"]
	gap = 30
	total = sum(face.width(k) for k in keys) + gap * (len(keys) - 1)
	x = (W - total) // 2
	for k in (reversed(keys) if T.rtl else keys):
		x = c.text(face, x, HELP_Y + capHeight(face) // 2, k, HELP, MENU_BG) + gap


def starting(c, f, key, label, lines=(), quiet=False):
	"""The start screen in the boot menu look: the logo, the system and a few dim lines; it
	stays on screen until the slot's boot logo replaces it. quiet (hidden boot menu): the
	logo alone, in the middle."""
	c.fill(0, 0, W, H, MENU_BG)
	pic = logo(key)
	if quiet:
		if pic:
			c.blit(pic, (W - pic.width) // 2, (H - pic.height) // 2)
		return
	if pic:
		c.blit(pic, (W - pic.width) // 2, LOGO_Y)
	centred(c, f["wheel1"], COUNTER_Y, T("Starting"), COUNTER)
	face, text = wheelText(f, label, 0)
	centred(c, face, WHEEL_Y[0], text, WHEEL_COLORS[0])
	y = WHEEL_Y_BELOW[1]
	for line in lines:
		if line:
			centred(c, f["wheel2"], y, f["wheel2"].fit(tr(line), W - 2 * WHEEL_MARGIN, T.rtl), WHEEL_COLORS[1])
			y += 40


# ---------------------------------------------------------------- recovery

SIDEBAR_W = 300


def recovery(c, f, state):
	"""state: section (index into SECTIONS), focus "sections" or "items", item (index),
	items: [(label, value, kind)] kind in ("", "on", "off", "warn", "danger", "action"),
	help: description of the selected item, model, emergency: reason text or None."""
	background(c)
	c = view(c)
	emergency = state.get("emergency")
	topBar(c, f, state.get("model", "X5M"), DANGER if emergency else ACCENT)
	top = 104
	if emergency:
		c.round(64, top, W - 128, 58, 12, DANGER_DEEP, bgAt)
		head = T("Emergency recovery")
		c.text(f["card"], 88, top + 38, head, TEXT, DANGER_DEEP)
		c.text(f["small"], 88 + f["card"].width(head) + 18, top + 37, tr(emergency), 0xF2C8C0, DANGER_DEEP)
		top += 74
	# sidebar
	sy = top
	c.round(64, sy, SIDEBAR_W, H - sy - 70, 16, PANEL, bgAt)
	accent = DANGER if emergency else ACCENT
	for i, (_, label) in enumerate(SECTIONS):
		ry = sy + 18 + i * 56
		active = i == state["section"]
		if active:
			on = state.get("focus") == "sections"
			c.round(76, ry, SIDEBAR_W - 24, 46, 12, accent if on else PANEL_HI, PANEL)
			c.round(78, ry + 2, SIDEBAR_W - 28, 42, 10, (ACCENT_DEEP if not emergency else DANGER_DEEP) if on else PANEL_HI, accent if on else PANEL_HI)
			fg, bg = TEXT, (ACCENT_DEEP if not emergency else DANGER_DEEP) if on else PANEL_HI
		else:
			fg, bg = DIM, PANEL
		c.round(94, ry + 15, 16, 16, 4, accent if active else FAINT, bg)
		c.text(f["body"], 124, ry + 31, T(label), fg, bg)
	# content
	cx = 64 + SIDEBAR_W + 24
	cw = W - 64 - cx
	c.round(cx, sy, cw, H - sy - 70, 16, PANEL, bgAt)
	c.text(f["title"], cx + 32, sy + 52, T(SECTIONS[state["section"]][1]), TEXT, PANEL)
	items = state.get("items", ())
	iy = sy + 78
	for j, (label, value, kind) in enumerate(items):
		active = state.get("focus") == "items" and j == state.get("item")
		rowBg = PANEL_HI if active else PANEL
		if active:
			c.round(cx + 16, iy, cw - 32, 50, 12, rowBg, PANEL)
			c.fill(cx + 16, iy + 12, 4, 26, accent)
		c.text(f["body"], cx + 36, iy + 33, f["body"].fit(tr(label), cw - 300, T.rtl), TEXT if active else 0xC9D2DA, rowBg)
		if value:
			value = f["label"].fit(tr(value), 420, T.rtl)
			colors = {"on": (BG_TOP, OK), "off": (TEXT, LINE), "warn": (BG_TOP, WARN), "danger": (TEXT, DANGER),
			          "action": (DIM, rowBg)}
			fg, fill = colors.get(kind, (TEXT, LINE))
			vw = f["label"].width(value) + 24
			pill(c, f, cx + cw - 36 - vw, iy + 11, value, fg, fill, rowBg)
		iy += 54
	helpText = state.get("help", "")
	if helpText:
		hy = H - 70 - 64
		c.fill(cx + 32, hy - 18, cw - 64, 1, LINE)
		lines = wrap(f["tiny"], helpText, cw - 64)
		for n, line in enumerate(lines[:2]):
			c.text(f["tiny"], cx + 32, hy + 6 + n * 24, line, DIM, PANEL)
	keyHints(c, f, state.get("keys", (("▲ ▼", "choose"), ("◀ ▶", "section"), ("OK", "select"), ("EXIT", "back"))))


def wrap(face, text, width):
	"""Lines of a (translated) paragraph no wider than width, each ready to draw."""
	logical = i18n.AR.get(text, text) if T.rtl else text
	show = arabic.visual if T.rtl else (lambda x: x)
	lines, line = [], ""
	for word in logical.split():
		trial = (line + " " + word).strip()
		if face.width(show(trial)) <= width:
			line = trial
		else:
			lines.append(show(line))
			line = word
	if line:
		lines.append(show(line))
	return lines


# ---------------------------------------------------------------- messages and teaching

def tr(item):
	"""A text for the screen: "text" or ("template {name}", {values})."""
	if isinstance(item, tuple):
		return T(item[0], **item[1])
	return T(item)


def languageChoice(c, f, names, index, model="X5M"):
	"""First start: one language after the other lights up; any key of any remote takes it."""
	background(c)
	topBar(c, f, model)
	centred(c, f["title"], 170, "Choose your language", TEXT, bgAt(170))
	centred(c, f["title"], 224, arabic.visual("اختر لغتك"), TEXT, bgAt(224))
	width, height, gap, top = 440, 170, 48, 290
	x = (W - 2 * width - gap) // 2
	for n, name in enumerate(names):
		on = n == index
		c.round(x, top, width, height, 18, ACCENT if on else LINE, bgAt)
		c.round(x + 4, top + 4, width - 8, height - 8, 15, CARD_SEL if on else PANEL, ACCENT if on else LINE)
		text = arabic.visual(name)
		face = f["hero"]
		c.text(face, x + (width - face.width(text)) // 2, top + height // 2 + 16, text, TEXT if on else DIM, CARD_SEL if on else PANEL)
		x += width + gap
	centred(c, f["body"], 530, "Press any key on your remote while your language is lit.", TEXT, bgAt(530))
	centred(c, f["body"], 576, arabic.visual("اضغط أي زر في الريموت عندما تضيء لغتك."), TEXT, bgAt(576))


def panel(c, f, title, step, headline, lines=(), footer="", model="X5M", tone=ACCENT):
	"""A message screen: title, a step line, one big headline in a box, a few status lines.
	A line starting with "!" is a warning. Texts may be (template, values) tuples."""
	background(c)
	c = view(c)
	topBar(c, f, model, tone)
	c.text(f["title"], 64, 146, tr(title), TEXT, bgAt(146))
	if step:
		c.text(f["small"], 64, 190, tr(step), DIM, bgAt(190))
	by = 214
	c.round(64, by, W - 128, 150, 18, tone, bgAt)
	c.round(67, by + 3, W - 134, 144, 15, PANEL, tone)
	head = f["hero"].fit(tr(headline), W - 200, T.rtl)
	hw = f["hero"].width(head)
	c.text(f["hero"], (W - hw) // 2, by + 92, head, TEXT, PANEL)
	y = by + 196
	for line in lines[:6]:
		if not line:
			y += 18
			continue
		template = line[0] if isinstance(line, tuple) else line
		warn = template.startswith("!")
		if warn:
			line = (template[1:], line[1]) if isinstance(line, tuple) else template[1:]
		text = tr(line)
		c.text(f["body"], 64, y, f["body"].fit(text, W - 128, T.rtl), WARN if warn else TEXT, bgAt(y))
		y += 40
	if footer:
		c.text(f["tiny"], 64, H - 34, tr(footer), DIM, bgAt(H - 34))
