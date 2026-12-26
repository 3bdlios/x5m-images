# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Teaching any infrared remote, key by key.

- the screen asks for one key at a time; one press teaches it,
- arrows, OK and EXIT come first. From then on OK goes on without the key (the remote does not
  have it), LEFT goes back one key and forgets it, EXIT twice finishes,
- after the main keys the screen asks whether to teach more keys (OK) or to finish (EXIT),
- a key already taught for another button is refused, the screen asks again,
- a remote nobody uses for IDLE seconds finishes too (nothing on the screen says so).
"""
import time

from . import remote

IDLE = 120
FINISH_WINDOW = 3.0
REPEAT_GAP = 0.3  # retransmissions of the key just taught arrive within this
TITLE = "Teach the remote control"
HINT = "OK: my remote does not have it   ·   LEFT: one key back   ·   EXIT twice: finish"


class Result:
	def __init__(self):
		self.keymap = remote.Keymap()
		self.skipped = []
		self.journal = []
		self.finishedBy = "end of the list"

	@property
	def missing(self):
		return [k[4:] for k in remote.REQUIRED if k not in self.keymap.keys()]


class Finished(Exception):
	pass


class Teacher:
	def __init__(self, screen, reader):
		self.screen = screen
		self.reader = reader
		self.result = Result()
		self.last = ""
		self.ignore = (None, 0.0)
		self.exitAt = 0.0
		self.taughtAt = {}  # index of a key -> scancode taught there (for going back)

	def scanOf(self, key):
		return next((s for s, k in self.result.keymap.scancodes.items() if k == key), None)

	def press(self):
		"""(scancode, protocol) of the next press, without the repeats of the last one."""
		end = time.monotonic() + IDLE
		while True:
			got = self.reader.next(max(0.0, min(1.0, end - time.monotonic())))
			now = time.monotonic()
			if got is None:
				if now >= end:
					raise Finished("nobody pressed a key")
				continue
			repeat = got[0] == self.ignore[0] and now < self.ignore[1]
			self.ignore = (got[0], now + REPEAT_GAP)
			if not repeat:
				return got

	def exitTwice(self):
		"""True for the first EXIT; the second one within FINISH_WINDOW finishes."""
		now = time.monotonic()
		if now - self.exitAt <= FINISH_WINDOW:
			raise Finished("EXIT twice")
		self.exitAt = now

	def ask(self, keys, index):
		"""Teaches one key. Returns the step to the next one: 1 or -1."""
		km, journal = self.result.keymap, self.result.journal
		key, label = keys[index]
		note = ""
		while True:
			self.screen.panel(TITLE, ("Key {n} of {total}", {"n": index + 1, "total": len(keys)}), label,
			                  ["Press this key on your remote once.", self.last, note],
			                  footer=HINT if self.scanOf("KEY_EXIT") is not None and self.scanOf("KEY_OK") is not None else "")
			scan, proto = self.press()
			known = km.scancodes.get(scan)
			if known == "KEY_OK":
				self.result.skipped.append(label)
				journal.append(f"{key}: skipped with OK")
				self.last = ("{label}: not on this remote", {"label": label})
				return 1
			if known == "KEY_LEFT" and key == "KEY_LEFT":  # back at LEFT itself: it stays
				return 1
			if known == "KEY_LEFT" and index > 0:
				return -1
			if known == "KEY_EXIT":
				self.exitTwice()
				note = "!Press EXIT once more to finish."
				continue
			if known:
				note = ("!This key is already {key}. Press {label}.", {"key": known[4:], "label": label})
				journal.append(f"{key}: 0x{scan:x} already {known}")
				continue
			km.scancodes[scan] = key
			km.variants[scan] = remote.protocolName(proto)
			self.taughtAt[key] = scan
			journal.append(f"{key}: 0x{scan:x} {remote.protocolName(proto)}")
			self.last = ("{label}: saved", {"label": label})
			return 1

	def forget(self, key, label):
		"""Going back to a key: it is taught again. LEFT itself stays (it goes back)."""
		km = self.result.keymap
		if label in self.result.skipped:
			self.result.skipped.remove(label)
		if key != "KEY_LEFT":
			scan = self.taughtAt.pop(key, None)
			km.scancodes.pop(scan, None)
			km.variants.pop(scan, None)
		self.result.journal.append(f"{key}: back (LEFT)")
		self.last = ""

	def part(self, keys):
		index = 0
		while index < len(keys):
			step = self.ask(keys, index)
			index += step
			if step < 0:
				key, label = keys[index]
				if key == "KEY_LEFT":  # one step more: LEFT is taught and stays
					index = max(0, index - 1)
					key, label = keys[index]
				self.forget(key, label)

	def more(self):
		"""After the main keys: True to go on with the others."""
		km = self.result.keymap
		if self.scanOf("KEY_OK") is None:
			return False
		self.screen.panel(TITLE, "", "The main keys are ready",
		                  ["OK: teach more keys (play, record, text…)", "EXIT: save and finish"])
		while True:
			known = km.scancodes.get(self.press()[0])
			if known in ("KEY_OK", "KEY_EXIT"):
				return known == "KEY_OK"


def teach(screen, rc, log=print):
	"""Runs the teaching screens. Returns a Result (an empty keymap if nothing was taught)."""
	rc.setProtocols("all")
	reader = remote.ScancodeReader(rc)
	teacher = Teacher(screen, reader)
	result = teacher.result
	try:
		teacher.part(remote.TEACH_MAIN)
		if teacher.more():
			teacher.last = ""
			teacher.part(remote.TEACH_MORE)
	except Finished as reason:
		result.finishedBy = str(reason)
	finally:
		reader.close()
		result.journal.append("finished: " + result.finishedBy)
		start = reader.events[0][0] if reader.events else 0
		result.journal.append("")
		result.journal.append("# decoded presses: seconds scancode protocol flags (1 toggle, 2 repeat)")
		result.journal += [f"{t - start:8.3f} 0x{s:x} {remote.protocolName(p)} {fl}" for t, s, p, fl in reader.events]
	return result


def summary(result):
	"""Lines for the screen after teaching ((template, values) tuples, translated by ui)."""
	if result.missing:
		return [("!These keys are needed: {keys}", {"keys": ", ".join(result.missing)}), "Please teach the remote again."]
	return [("{taught} keys saved.", {"taught": len(result.keymap.scancodes)}),
	        "The boot menu, the recovery and Enigma2 use this remote from now on."]
