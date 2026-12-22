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

CARD_W, CARD_H, CARD_GAP = 262, 292, 22


def bootMenu(c, f, state):
	"""state: dict with
	  slots: [(number, info dict or None)] for slots 1-4; info: distro, version, date
	  default: slot number started by the countdown
	  index: selected card (0-3) or action (4..) ; actions: list of labels
	  left: seconds of the countdown or None (stopped), total: countdown length
	  t: seconds since the menu appeared (entry animation), sel: animated card position (float)
	  model: text at the top right, hint: line above the footer (e.g. unknown remote)
	"""
	keys = state.get("keys", (("◀ ▶", "choose"), ("OK", "start"), ("▼", "more"), ("MENU", "recovery")))
	subtitle = state.get("subtitle", "")
	model = state.get("model", "X5M")

	def static(v):
		background(v)
		topBar(v, f, model)
		title = T("Choose a system")
		v.text(f["title"], 64, 146, title, TEXT, bgAt(146))
		if subtitle:
			v.text(f["small"], 64 + f["title"].width(title) + 20, 144, T(subtitle), DIM, bgAt(144))
		keyHints(v, f, keys)

	base = cached(("boot-static", model, subtitle, keys), W, H, static)
	c.pixels[:] = base.pixels
	c = view(c)
	t = state.get("t", 10)
	slots = state["slots"]
	x0 = (W - (4 * CARD_W + 3 * CARD_GAP)) // 2
	baseY = 186
	selCard = state["index"] if state["index"] < 4 else None
	sel = state.get("sel", selCard if selCard is not None else -1)
	for i, (number, info) in enumerate(slots):
		# entry animation: cards rise one after the other
		k = ease((t - 0.08 * i) / 0.45)
		if k < 0.35:
			continue
		rise = int((1 - k) * 60)
		focus = max(0.0, 1 - abs(sel - i)) if selCard is not None else 0.0
		on = focus > 0.5
		x = x0 + i * (CARD_W + CARD_GAP)
		y = baseY + rise - int(10 * focus)
		key = ("card", number, repr(info), on, number == state.get("default"))
		sprite = cached(key, CARD_W, CARD_H, lambda v, n=number, inf=info, o=on: card(v, f, 0, 0, n, inf, 1.0 if o else 0.0,
		                                                                             n == state.get("default"), bg=bgAt(baseY + CARD_H // 2)))
		c.blit(sprite, x, y)

	# actions under the cards
	ay = baseY + CARD_H + 34
	x = x0
	for j, label in enumerate(state.get("actions", ())):
		active = state["index"] == 4 + j
		text = T(label)
		w = f["body"].width(text) + 44
		sprite = cached(("action", label, active), w, 46, lambda v, tx=text, a=active, ww=w: action(v, f, ww, tx, a, bgAt(ay + 23)))
		c.blit(sprite, x, ay)
		x += w + 14

	# countdown
	left, total = state.get("left"), state.get("total", 10)
	py = H - 92
	if left is not None:
		name = next((info["distro"] for n, info in slots if n == state.get("default") and info), None) or T("the default system")
		text = T("Starting {name} in {s} s", name=name, s=int(left + 0.99))
		c.text(f["body"], x0, py, text, TEXT, bgAt(py))
		c.text(f["tiny"], x0 + f["body"].width(text) + 16, py - 1, T("any key stops the countdown"), DIM, bgAt(py))
		barW = 4 * CARD_W + 3 * CARD_GAP
		c.fill(x0, py + 14, barW, 6, PANEL_HI)
		done = max(0.0, min(1.0, left / max(total, 0.1)))
		if done > 0.01:
			c.fill(x0, py + 14, max(6, int(barW * done)), 6, ACCENT)
	elif state.get("hint"):
		c.text(f["body"], x0, py, T(state["hint"]), WARN, bgAt(py))


def action(c, f, w, text, active, bg):
	c.fill(0, 0, w, 46, bg)
	c.round(0, 0, w, 46, 23, ACCENT if active else LINE, bg)
	fill = ACCENT_DEEP if active else PANEL
	c.round(2, 2, w - 4, 42, 21, fill, ACCENT if active else LINE)
	c.text(f["body"], 22, 31, text, TEXT if active else DIM, fill)


def card(c, f, x, y, number, info, focus, isDefault, bg=None):
	bg = bg if bg is not None else bgAt(y + CARD_H // 2)
	empty = info is None
	border = ACCENT if focus > 0.5 else LINE
	fill = CARD_SEL if focus > 0.5 else PANEL
	c.fill(x, y, CARD_W, CARD_H, bg)
	c.round(x, y, CARD_W, CARD_H, 18, border, bg)
	c.round(x + 3, y + 3, CARD_W - 6, CARD_H - 6, 15, fill, border)
	# slot badge
	c.text(f["label"], x + 24, y + 40, T("SLOT") + " " + str(number) if not T.rtl else arabic.visual(f"{i18n.AR['SLOT']} {number}"), ACCENT if focus > 0.5 else FAINT, fill)
	if isDefault and not empty:
		d = T("DEFAULT")
		pill(c, f, x + CARD_W - 24 - (f["label"].width(d) + 20), y + 20, d, BG_TOP, ACCENT if focus > 0.5 else DIM, fill, padX=10, h=26)
	# big initial as a logo block
	logoY = y + 66
	tile = ACCENT_DEEP if not empty else PANEL_HI
	c.round(x + 24, logoY, 76, 76, 16, tile, fill)
	initial = (info["distro"][:1] if not empty else "+").upper()
	gw = f["hero"].width(initial)
	c.text(f["hero"], x + 24 + (76 - gw) // 2, logoY + 56, initial, TEXT if not empty else FAINT, tile)
	if empty:
		c.text(f["card"], x + 24, y + 196, T("Empty"), DIM, fill)
		c.text(f["tiny"], x + 24, y + 226, T("Install a system"), FAINT, fill)
		c.text(f["tiny"], x + 24, y + 248, T("from the recovery"), FAINT, fill)
		return
	c.text(f["card"], x + 24, y + 196, f["card"].fit(T(info["distro"]), CARD_W - 48, T.rtl), TEXT, fill)
	c.text(f["body"], x + 24, y + 228, f["body"].fit(T(info.get("version", "")), CARD_W - 48, T.rtl), DIM, fill)
	if info.get("date"):
		c.text(f["tiny"], x + 24, y + 260, info["date"], FAINT, fill)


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
