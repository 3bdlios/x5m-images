# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Teaching any infrared remote, key by key.

Rules (as printed in the X5M remote guide):
- the screen asks for one key at a time; one press teaches it,
- no press for WAIT seconds skips the key; once OK is taught, OK skips at once,
- EXIT pressed twice within FINISH_WINDOW seconds finishes (once EXIT is taught),
- SKIPS_TO_FINISH skipped keys in a row also finish,
- a key already taught for another button is refused, the screen asks again,
- once LEFT is taught (and the current key is not LEFT itself), LEFT goes back one key and
  forgets it: a wrong press is corrected without starting again.
"""
import time

from . import remote

WAIT = 10
SKIPS_TO_FINISH = 8
FINISH_WINDOW = 3.0
REPEAT_GAP = 0.3  # retransmissions of the key just taught arrive within this


class Result:
	def __init__(self):
		self.keymap = remote.Keymap()
		self.skipped = []
		self.journal = []
		self.finishedBy = "end of the list"

	@property
	def missing(self):
		return [k[4:] for k in remote.REQUIRED if k not in self.keymap.keys()]


def teach(screen, rc, log=print):
	"""Runs the teaching screens. Returns a Result (an empty keymap if nothing was taught)."""
	result = Result()
	km = result.keymap
	rc.setProtocols("all")
	reader = remote.ScancodeReader(rc)
	title = "Teach the remote control"
	last, note = "Point the remote at the box and press each key once.", ""
	ignoreScan, ignoreUntil = None, 0.0
	okScan = exitScan = None
	exitAt = 0.0
	inRow = 0
	leftScan = None
	taughtAt = {}  # TEACH_KEYS index -> scancode taught there (for going back)
	try:
		total = len(remote.TEACH_KEYS)
		index = 0
		while index < total:
			key, label = remote.TEACH_KEYS[index]
			number = index + 1
			deadline = time.monotonic() + WAIT
			note = ""
			back = False
			while True:
				left = deadline - time.monotonic()
				if left <= 0:
					inRow += 1
					result.skipped.append(label)
					result.journal.append(f"{key}: skipped (no press)")
					last = ("{label}: skipped", {"label": label})
					break
				hint = "OK skips this key.  EXIT twice finishes." if okScan is not None and exitScan is not None else \
					("No press for {wait} s skips a key.  {skips} skipped keys in a row finish.", {"wait": WAIT, "skips": SKIPS_TO_FINISH})
				if leftScan is not None and index > 0 and isinstance(hint, str):
					hint = hint + "  LEFT: back one key."
				screen.panel(title, ("Key {n} of {total}", {"n": number, "total": total}), label,
				             [("Press {label}.   Skipped in {s} s", {"label": label, "s": int(left + 0.99)}), last, note,
				              ("Taught {taught}, skipped {skipped}", {"taught": len(km.scancodes), "skipped": len(result.skipped)})],
				             footer=hint)
				press = reader.next(min(1.0, left))
				if press is None:
					continue
				scan, proto = press
				now = time.monotonic()
				if scan == ignoreScan and now < ignoreUntil:
					ignoreUntil = now + REPEAT_GAP
					continue
				ignoreScan, ignoreUntil = scan, now + REPEAT_GAP
				if scan == okScan:
					inRow = 0
					result.skipped.append(label)
					result.journal.append(f"{key}: skipped with OK")
					last = ("{label}: skipped with OK", {"label": label})
					break
				if scan == leftScan and key == "KEY_LEFT":
					taughtAt[index] = scan  # back at LEFT itself: LEFT keeps it
					inRow = 0
					last = "LEFT kept"
					break
				if scan == leftScan and index > 0:
					back = True
					break
				if scan == exitScan:
					if now - exitAt <= FINISH_WINDOW:
						result.finishedBy = "EXIT twice"
						result.journal.append("finished with EXIT twice")
						return result
					exitAt = now
					note = ("!Press EXIT again to finish, or press {label}.", {"label": label})
					continue
				if scan in km.scancodes:
					note = ("!That key is already {key}. Press {label}.", {"key": km.scancodes[scan][4:], "label": label})
					result.journal.append(f"{key}: 0x{scan:x} already {km.scancodes[scan]}")
					deadline = now + WAIT
					continue
				km.scancodes[scan] = key
				km.variants[scan] = remote.protocolName(proto)
				taughtAt[index] = scan
				result.journal.append(f"{key}: 0x{scan:x} {remote.protocolName(proto)}")
				if key == "KEY_OK":
					okScan = scan
				elif key == "KEY_EXIT":
					exitScan = scan
				elif key == "KEY_LEFT":
					leftScan = scan
				inRow = 0
				last = ("{label} taught ({proto} 0x{scan})", {"label": label, "proto": remote.protocolName(proto), "scan": f"{scan:x}"})
				break
			if back:
				index -= 1
				prevKey, prevLabel = remote.TEACH_KEYS[index]
				scan = taughtAt.pop(index, None)
				if scan is not None and scan != leftScan:
					forgotten = km.scancodes.pop(scan, None)
					km.variants.pop(scan, None)
					if forgotten == "KEY_OK":
						okScan = None
					elif forgotten == "KEY_EXIT":
						exitScan = None
				if prevLabel in result.skipped:
					result.skipped.remove(prevLabel)
				result.journal.append(f"{prevKey}: back (LEFT)")
				last = ("Back to {label}: press it again.", {"label": prevLabel})
				inRow = 0
				continue
			if inRow >= SKIPS_TO_FINISH:
				result.finishedBy = f"{SKIPS_TO_FINISH} skipped keys in a row"
				result.journal.append(result.finishedBy)
				break
			index += 1
		return result
	finally:
		reader.close()
		start = reader.events[0][0] if reader.events else 0
		result.journal.append("")
		result.journal.append("# decoded presses: seconds scancode protocol flags (1 toggle, 2 repeat)")
		result.journal += [f"{t - start:8.3f} 0x{s:x} {remote.protocolName(p)} {fl}" for t, s, p, fl in reader.events]


def summary(result):
	"""Lines for the screen after teaching ((template, values) tuples, translated by ui)."""
	from . import ui
	how = result.finishedBy
	how = ui.T.raw("{n} skipped keys in a row").format(n=SKIPS_TO_FINISH) if how.endswith("skipped keys in a row") else ui.T.raw(how)
	lines = [("{taught} keys taught, {skipped} skipped ({how}).",
	          {"taught": len(result.keymap.scancodes), "skipped": len(result.skipped), "how": how})]
	if result.missing:
		lines.append(("!Missing: {keys}. Menus need them: teach again.", {"keys": ", ".join(result.missing)}))
	else:
		lines.append("The boot menu, the recovery and Enigma2 use this remote from now on.")
	return lines
