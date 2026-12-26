# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""The amlx5m screen: a 1280x720 canvas shown through KMS, scaled to any output mode."""
import os
import signal
import time

from . import drm, gfx

WIDTH, HEIGHT = 1280, 720

# Colours (0xRRGGBB)
BG = 0x10161C
PANEL = 0x18212A
LINE = 0x2A3742
TEXT = 0xE6EBEF
DIM = 0x8C9AA6
ACCENT = 0x2BB3BF
SELECT_BG = 0x1F6F78
SELECT_TEXT = 0xFFFFFF
WARN = 0xE8B75A


class Screen:
	def __init__(self, fontPath, wantedMode=None, log=print):
		self.log = log
		self.fonts = gfx.loadFonts(fontPath)
		self.out = drm.Output(log=log)
		self.mode = self.out.pickMode(wantedMode)
		if self.mode is None:
			raise drm.DrmError(0, "the TV lists no modes")
		self.buffers = [self.out.dumbBuffer(WIDTH, HEIGHT) for _ in range(2)]
		self.page = 0
		self.canvas = gfx.Canvas(WIDTH, HEIGHT)
		self.shown = False
		self.how = None
		self.model = "X5M"
		self.starting = False  # the start screen of a slot is shown

	@property
	def modeName(self):
		return drm.modeName(self.mode)

	def present(self):
		"""Shows the canvas: drawn into the hidden buffer, then that buffer goes on screen."""
		fb, _, pitch, memory = self.buffers[self.page]
		self.canvas.copyTo(memory, pitch)
		if not self.shown:
			self.how = self.out.show(fb, WIDTH, HEIGHT, self.mode)
			self.shown = True
			self.log(f"screen: {self.modeName} via {self.how}, master={self.out.master}, "
			         f"was {self.out.current}, plane {self.out.plane}, crtc {self.out.crtc}")
		elif self.out.flip(fb, WIDTH, HEIGHT):
			self.log("screen: flip failed")
		self.page ^= 1

	def hold(self, seconds=120):
		"""Keeps the picture on screen after this program ended: a small process holds the
		display's file (the kernel frees the picture with it) until Enigma2 shows its own."""
		if os.fork():
			return
		try:
			os.setsid()
			os.chdir("/")
			signal.signal(signal.SIGHUP, signal.SIG_IGN)
			null = os.open("/dev/null", os.O_RDWR)
			for fd in (0, 1, 2):
				os.dup2(null, fd)
			mine = [fb for fb, _, _, _ in self.buffers]
			end = time.monotonic() + seconds
			while time.monotonic() < end and self.out.shownBuffer() in mine:
				time.sleep(0.1)
		finally:
			os._exit(0)

	def close(self):
		for fb, handle, _, memory in self.buffers:
			try:
				self.out.freeBuffer(fb, handle, memory)
			except OSError:
				pass
		self.out.close()

	# -- layout

	def panel(self, title, step, headline, lines=(), footer="", headlineColor=None, brand="amlx5m"):
		"""Message screen in the amlx5m look (amlx5m.ui.panel); texts are translated there."""
		from . import ui
		tone = headlineColor if headlineColor is not None else ui.ACCENT
		ui.panel(self.canvas, self.fonts, title, step, headline, lines, footer, self.model, tone)
		self.present()

	def menu(self, title, items, selected, body="", footer="", brand="amlx5m"):
		"""A titled list with one selected entry, optional body text above and a key hint below."""
		c, f = self.canvas, self.fonts
		big, mid, small = f["title"], f["item"], f["small"]
		c.fill(0, 0, WIDTH, HEIGHT, BG)
		# header band
		c.fill(0, 0, WIDTH, 84, PANEL)
		c.fill(0, 84, WIDTH, 2, ACCENT)
		c.text(big, 64, 56, title, TEXT, PANEL)
		bw = small.width(brand)
		c.text(small, WIDTH - 64 - bw, 52, brand, ACCENT, PANEL)
		y = 128
		for line in body.splitlines()[:4]:
			c.text(small, 64, y, small.fit(line, WIDTH - 128), DIM, BG)
			y += small.lineHeight + 4
		if body:
			y += 12
		# list
		rowH = mid.lineHeight + 18
		visible = max(1, (HEIGHT - 70 - y) // rowH)
		first = min(max(0, selected - visible // 2), max(0, len(items) - visible))
		for i in range(first, min(len(items), first + visible)):
			top = y + (i - first) * rowH
			if i == selected:
				c.fill(48, top, WIDTH - 96, rowH - 6, SELECT_BG)
				c.fill(48, top, 6, rowH - 6, ACCENT)
				fg, bg = SELECT_TEXT, SELECT_BG
			else:
				fg, bg = TEXT, BG
			c.text(mid, 76, top + mid.ascent + 4, mid.fit(items[i], WIDTH - 170), fg, bg)
		if first > 0:
			c.text(small, WIDTH - 90, y - 4, "▲", DIM, BG)
		if first + visible < len(items):
			c.text(small, WIDTH - 90, y + visible * rowH - 10, "▼", DIM, BG)
		# footer
		c.fill(0, HEIGHT - 52, WIDTH, 52, PANEL)
		c.text(small, 64, HEIGHT - 18, small.fit(footer, WIDTH - 128), DIM, PANEL)
		self.present()
