# SPDX-License-Identifier: GPL-3.0-only
# X5M. Copyright 2026 FARES3NZI.
"""The look of the X5M plugins: a panel with the plugin's icon and state on one side and a list
of tiles (icon, name, explanation, value) on the other, mirrored for Arabic.

The arrow keys change a value, green saves, red and EXIT leave (with a question when something
is not saved yet), OK starts what a row does. The panels are drawn by tools/mkimages.py."""
from enigma import getDesktop
from Components.ActionMap import HelpableActionMap
from Components.config import config
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.Sources.List import List
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Tools.LoadPixmap import LoadPixmap
from twisted.internet.threads import deferToThread

PICTURES = "/usr/share/enigma2/x5m/"
W, H, SIDE, ROW, ROWS = 1560, 720, 420, 114, 5	# W, H, SIDE and KEYS as in mkimages.py
KEYS = (("red", 44), ("green", 44), ("arrows", 74), ("ok", 58))
SEGMENTS = " -_+=/'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

AR = {
	"Cancel": "إلغاء", "Save": "حفظ", "Change": "تغيير", "Start": "تنفيذ",
	"Save the changes?": "حفظ التغييرات؟",
	"Change with ◀ ▶, save with green.": "التغيير بالأسهم ◀ ▶، والحفظ بالأخضر.",
	"Previous value": "القيمة السابقة", "Next value": "القيمة التالية",
	"Start the selected entry": "تنفيذ السطر المحدد",
	"Close without saving": "خروج بدون حفظ",
}


def arabic():
	return config.osd.language.value.startswith("ar")


def _(text):
	return AR.get(text, text) if arabic() else text


def pluginIcon():
	"""The file for PluginDescriptor(icon=…): in the size the plugin list shows it at."""
	return "plugin-fhd.png" if getDesktop(0).size().width() >= 1900 else "plugin.png"


class X5MScreen(Screen):
	"""A subclass sets ICON and has rows(): (code, icon, name, explanation, value, "choice"),
	or "start" for a row that OK starts, or "" for one that only tells something."""
	ICON = "boot"
	POSITIONS = 0	# of the front display's preview

	def __init__(self, session, title, subtitle):
		self.rtl = arabic()
		self.big = getDesktop(0).size().width() >= 1900
		self.folder = PICTURES + ("1080/" if self.big else "720/")
		self.skin = self.makeSkin()
		Screen.__init__(self, session)
		self.setTitle(title)
		self["list"] = List([])
		self["name"] = Label(title)
		self["subtitle"] = Label(subtitle)
		self["status"] = Label("")
		for i, text in enumerate(("Cancel", "Save", "Change", "Start")):
			self[f"hint{i}"] = Label(_(text))
		for i in range(self.POSITIONS):
			self[f"seg{i}"] = Pixmap()
		self.pictures = {}
		self.segments = {}
		self.preview = None
		self.alive = [True]
		self.onClose.append(self.alive.clear)
		self["x5mActions"] = HelpableActionMap(self, ["OkCancelActions", "ColorActions", "DirectionActions"], {
			"left": (lambda: self.arrow(-1), _("Previous value")), "right": (lambda: self.arrow(1), _("Next value")),
			"ok": (self.start, _("Start the selected entry")),
			"green": (self.save, _("Save")), "red": (self.leave, _("Close without saving")), "cancel": (self.ask, _("Cancel")),
		}, -2)

	# -- the skin

	def makeSkin(self):
		f = 1 if self.big else 2 / 3
		n = lambda value: int(round(value * f))
		side = "right" if self.rtl else "left"
		value = "left" if self.rtl else "right"

		def box(x, y, w, h, total=W):
			if self.rtl:
				x = total - x - w
			return f'position="{n(x)},{n(y)}" size="{n(w)},{n(h)}"'

		def cell(x, y, w, h, total):
			if self.rtl:
				x = total - x - w
			return f"pos=({n(x)},{n(y)}), size=({n(w)},{n(h)})"
		text = 'transparent="1" noWrap="1"'
		out = [f'<screen name="{type(self).__name__}X5M" position="center,center" size="{n(W)},{n(H)}" flags="wfNoBorder" backgroundColor="#ff000000">',
		       f'<ePixmap position="0,0" size="{n(W)},{n(H)}" pixmap="{self.folder}panel-{self.ICON}{"-rtl" if self.rtl else ""}.png" alphaTest="blend" zPosition="-2" />',
		       f'<widget name="name" {box(20, 236, SIDE - 40, 56)} font="Regular;{n(40)}" horizontalAlignment="center" verticalAlignment="center" foregroundColor="#ffffff" {text} />',
		       f'<widget name="subtitle" {box(20, 292, SIDE - 40, 40)} font="Regular;{n(26)}" horizontalAlignment="center" verticalAlignment="center" foregroundColor="#9fd6ea" {text} />']
		top = 350
		if self.POSITIONS:
			step = 44
			start = (SIDE - step * self.POSITIONS) // 2 + 4
			out.append(f'<eLabel {box((SIDE - 384) / 2, top, 384, 104)} backgroundColor="#05100c" cornerRadius="{n(16)}" zPosition="-1" />')
			for i in range(self.POSITIONS):
				x = start + i * step
				if self.rtl:	# the side moves, the text keeps its direction
					x += W - SIDE
				out.append(f'<widget name="seg{i}" position="{n(x)},{n(top + 22)}" size="{n(36)},{n(60)}" alphaTest="blend" />')
			top += 124
		out.append(f'<widget name="status" {box(30, top, SIDE - 60, H - top - 26)} font="Regular;{n(25)}" horizontalAlignment="center" verticalAlignment="bottom" foregroundColor="#d5e0e7" transparent="1" />')
		width = W - SIDE - 48
		pill = width - 380	# 360x60 behind a value that changes, 81x54 at the end for OK
		grey, white = "color=0x93a6b3, color_sel=0xd9eff8", "color=0xf2f6f8, color_sel=0xffffff"
		start = f"RT_HALIGN_{side.upper()}|RT_VALIGN_CENTER|RT_ELLIPSIS"
		template = ('{"template": ['
		            f'MultiContentEntryPixmapAlphaBlend({cell(16, 15, 84, 84, width)}, png=1),'
		            f'MultiContentEntryText({cell(120, 16, pill - 132, 44, width)}, font=0, flags={start}, text=2, {white}),'
		            f'MultiContentEntryText({cell(120, 60, pill - 132, 36, width)}, font=1, flags={start}, text=3, {grey}),'
		            f'MultiContentEntryPixmapAlphaBlend({cell(pill, 27, 360, 60, width)}, png=4),'
		            f'MultiContentEntryText({cell(pill + 44, 29, 272, 56, width)}, font=2, flags=RT_HALIGN_CENTER|RT_VALIGN_CENTER|RT_ELLIPSIS, text=5, color=0x7fdcf8, color_sel=0xffffff),'
		            f'MultiContentEntryPixmapAlphaBlend({cell(width - 101, 30, 81, 54, width)}, png=6),'
		            f'MultiContentEntryText({cell(pill, 29, 242, 56, width)}, font=2, flags=RT_HALIGN_{value.upper()}|RT_VALIGN_CENTER|RT_ELLIPSIS, text=7, color=0x7fdcf8, color_sel=0xffffff),'
		            f'], "fonts": [gFont("Regular",{n(33)}), gFont("Regular",{n(24)}), gFont("Regular",{n(30)})], "itemHeight": {n(ROW)}}}')
		out.append(f'<widget source="list" render="Listbox" {box(SIDE + 24, 36, width, ROW * ROWS)} transparent="1" scrollbarMode="showNever" '
		           f'backgroundColorSelected="#1b5a75" itemCornerRadiusSelected="{n(24)}"><convert type="TemplatedMultiContent">{template}</convert></widget>')
		step = (W - SIDE - 64) / len(KEYS)
		for i, (_name, wide) in enumerate(KEYS):
			out.append(f'<widget name="hint{i}" {box(SIDE + 40 + i * step + wide + 14, H - 66, step - wide - 22, 48)} font="Regular;{n(26)}" horizontalAlignment="{side}" verticalAlignment="center" foregroundColor="#d5e0e7" {text} />')
		out.append("</screen>")
		return "\n".join(out)

	# -- the list

	def picture(self, name):
		if name not in self.pictures:
			self.pictures[name] = LoadPixmap(self.folder + name + ".png")
		return self.pictures[name]

	def refresh(self):
		data = []
		for code, icon, name, about, value, kind in self.rows():
			choice = kind == "choice"
			data.append((code, self.picture(icon), name, about, self.picture("choice") if choice else None, value if choice else "",
			             self.picture("ok") if kind == "start" else None, "" if choice else value))
		if len(data) == self["list"].count():
			self["list"].updateList(data)
		else:
			self["list"].setList(data)

	def selected(self):
		current = self["list"].getCurrent()
		return current and current[0]

	# -- the keys; a subclass has step(code, direction), begin(code), changed() and store()

	def arrow(self, direction):
		if self.step(self.selected(), direction):
			self.refresh()

	def start(self):
		if not self.begin(self.selected()):
			self["status"].setText(_("Change with ◀ ▶, save with green."))

	def save(self):
		self.store()

	def leave(self):
		self.discard()
		self.close()

	def ask(self):
		if self.changed():
			self.session.openWithCallback(self.answer, MessageBox, _("Save the changes?"), MessageBox.TYPE_YESNO)
		else:
			self.leave()

	def answer(self, yes):
		if yes:
			self.store()
		else:
			self.leave()

	def discard(self):
		pass

	def work(self, function, done, failed, *values):
		"""Runs function in a thread; its result is dropped when the screen is closed by then."""
		alive = self.alive
		deferToThread(function, *values).addCallbacks(lambda result: alive and done(result), lambda failure: alive and failed(failure.value))

	# -- the preview of the front display

	def showSegments(self, text):
		cells = []
		for ch in (text or "").upper():
			if ch in ":.":	# as on the display: the dot of the position before it
				if cells and cells[-1].isdigit():
					cells[-1] += "."
				continue
			cells.append(ch if ch in SEGMENTS else " ")
		cells = (cells + [" "] * self.POSITIONS)[:self.POSITIONS]
		if cells == self.preview:
			return
		self.preview = cells
		for i, cell in enumerate(cells):
			if cell not in self.segments:
				name = "segd" if len(cell) > 1 else "seg"
				self.segments[cell] = LoadPixmap(self.folder + "%s-%02x.png" % (name, ord(cell[0])))
			if self[f"seg{i}"].instance and self.segments[cell]:
				self[f"seg{i}"].instance.setPixmap(self.segments[cell])
