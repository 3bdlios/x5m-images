# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Infrared remote and USB keyboard input through the kernel's rc-core and evdev.

- Teaching reads decoded scancodes from /dev/lircN in LIRC_MODE_SCANCODE: the kernel's
  protocol decoders (NEC, RC-5, RC-6, ...) do the work, every protocol is switched on.
- A taught remote is a scancode -> key table in the ir-keytable TOML format. It is loaded
  straight into the rc input device with EVIOCSKEYCODE_V2 (no ir-keytable needed), and
  Enigma2 loads the same file.
"""
import fcntl
import os
import re
import select
import struct
import time

# Linux key codes (include/uapi/linux/input-event-codes.h)
KEYCODES = {
	"KEY_ESC": 1, "KEY_1": 2, "KEY_2": 3, "KEY_3": 4, "KEY_4": 5, "KEY_5": 6, "KEY_6": 7, "KEY_7": 8,
	"KEY_8": 9, "KEY_9": 10, "KEY_0": 11, "KEY_BACKSPACE": 14, "KEY_ENTER": 28, "KEY_F1": 59, "KEY_F2": 60,
	"KEY_F3": 61, "KEY_F4": 62, "KEY_F10": 68, "KEY_KPENTER": 96, "KEY_HOME": 102, "KEY_UP": 103,
	"KEY_PAGEUP": 104, "KEY_LEFT": 105, "KEY_RIGHT": 106, "KEY_DOWN": 108, "KEY_PAGEDOWN": 109,
	"KEY_MUTE": 113, "KEY_VOLUMEDOWN": 114, "KEY_VOLUMEUP": 115, "KEY_POWER": 116, "KEY_PAUSE": 119,
	"KEY_STOP": 128, "KEY_HELP": 138, "KEY_MENU": 139, "KEY_SLEEP": 142, "KEY_FILE": 144,
	"KEY_BOOKMARKS": 156, "KEY_BACK": 158, "KEY_PLAYPAUSE": 164, "KEY_RECORD": 167, "KEY_REWIND": 168,
	"KEY_EXIT": 174, "KEY_PLAY": 207, "KEY_FASTFORWARD": 208, "KEY_MEDIA": 226, "KEY_SWITCHVIDEOMODE": 227,
	"KEY_OK": 352, "KEY_OPTION": 357, "KEY_INFO": 358, "KEY_TIME": 359, "KEY_PROGRAM": 362,
	"KEY_FAVORITES": 364, "KEY_EPG": 365, "KEY_PVR": 366, "KEY_MODE": 373, "KEY_SUBTITLE": 370,
	"KEY_ZOOM": 372, "KEY_SCREEN": 375, "KEY_TV": 377, "KEY_TV2": 378, "KEY_SAT": 381, "KEY_RADIO": 385,
	"KEY_PLAYER": 387, "KEY_TEXT": 388, "KEY_MP3": 391, "KEY_AUDIO": 392, "KEY_VIDEO": 393,
	"KEY_LIST": 395, "KEY_RED": 398, "KEY_GREEN": 399, "KEY_YELLOW": 400, "KEY_BLUE": 401,
	"KEY_CHANNELUP": 402, "KEY_CHANNELDOWN": 403, "KEY_NEXT": 407, "KEY_PREVIOUS": 412,
	"KEY_CONTEXT_MENU": 438, "KEY_VOD": 627,
}
KEYNAMES = {code: name for name, code in KEYCODES.items()}

# Keys taught one after the other (Enigma2 names; label as the screen shows it): the main ones
# first, arrows, OK and EXIT in front (they skip, go back and finish), then more on request.
TEACH_MAIN = (
	("KEY_UP", "UP"), ("KEY_DOWN", "DOWN"), ("KEY_LEFT", "LEFT"), ("KEY_RIGHT", "RIGHT"),
	("KEY_OK", "OK"), ("KEY_EXIT", "EXIT"), ("KEY_MENU", "MENU"), ("KEY_POWER", "POWER"),
	*((f"KEY_{n}", str(n)) for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 0)),
	("KEY_RED", "RED"), ("KEY_GREEN", "GREEN"), ("KEY_YELLOW", "YELLOW"), ("KEY_BLUE", "BLUE"),
	("KEY_CHANNELUP", "CHANNEL + / BOUQUET +"), ("KEY_CHANNELDOWN", "CHANNEL - / BOUQUET -"),
	("KEY_VOLUMEUP", "VOLUME +"), ("KEY_VOLUMEDOWN", "VOLUME -"), ("KEY_MUTE", "MUTE"),
	("KEY_INFO", "INFO"), ("KEY_EPG", "EPG"), ("KEY_BACK", "BACK / RECALL"),
)
TEACH_MORE = (
	("KEY_PLAYPAUSE", "PLAY / PAUSE (one key)"), ("KEY_PLAY", "PLAY (own key)"), ("KEY_PAUSE", "PAUSE (own key)"),
	("KEY_STOP", "STOP"), ("KEY_REWIND", "REWIND"), ("KEY_FASTFORWARD", "FAST FORWARD"), ("KEY_RECORD", "RECORD"),
	("KEY_PVR", "PVR / RECORDINGS"), ("KEY_TEXT", "TEXT"), ("KEY_AUDIO", "AUDIO"), ("KEY_SUBTITLE", "SUBTITLE"),
	("KEY_TV2", "TV / RADIO (one key)"), ("KEY_TV", "TV (own key)"), ("KEY_RADIO", "RADIO (own key)"),
	("KEY_FAVORITES", "FAVORITES"), ("KEY_PREVIOUS", "PREVIOUS"), ("KEY_NEXT", "NEXT"), ("KEY_HELP", "HELP"),
	("KEY_F10", "MAGIC"), ("KEY_F1", "F1"), ("KEY_F2", "F2"), ("KEY_F3", "F3"), ("KEY_F4", "F4"),
	("KEY_OPTION", "OPTION"), ("KEY_SAT", "SAT"), ("KEY_MODE", "MODE"), ("KEY_SWITCHVIDEOMODE", "VMODE / ASPECT"),
	("KEY_VIDEO", "VIDEO / VOD"), ("KEY_VOD", "WEBTV"), ("KEY_MP3", "YOUTUBE"), ("KEY_PLAYER", "KODI"),
	("KEY_PAGEUP", "PAGE UP"), ("KEY_PAGEDOWN", "PAGE DOWN"), ("KEY_HOME", "HOME"), ("KEY_LIST", "LIST"),
	("KEY_CONTEXT_MENU", "CONTEXT"), ("KEY_MEDIA", "MEDIA"), ("KEY_FILE", "FILE"), ("KEY_TIME", "TIMESHIFT / TIME"),
	("KEY_PROGRAM", "TIMER"), ("KEY_SLEEP", "SLEEP"), ("KEY_ZOOM", "ZOOM"), ("KEY_SCREEN", "PIP"),
	("KEY_BOOKMARKS", "BOOKMARKS / PORTAL"),
)
TEACH_KEYS = TEACH_MAIN + TEACH_MORE
REQUIRED = ("KEY_UP", "KEY_DOWN", "KEY_OK", "KEY_EXIT")

# Menu actions of a key (remote or keyboard)
ACTIONS = {
	"KEY_UP": "up", "KEY_DOWN": "down", "KEY_LEFT": "left", "KEY_RIGHT": "right",
	"KEY_OK": "ok", "KEY_ENTER": "ok", "KEY_KPENTER": "ok",
	"KEY_EXIT": "back", "KEY_BACK": "back", "KEY_ESC": "back", "KEY_BACKSPACE": "back",
	"KEY_MENU": "menu", "KEY_POWER": "power",
}

# enum rc_proto (include/uapi/linux/lirc.h) -> (sysfs protocol, TOML variant)
PROTOCOLS = {
	2: ("rc-5", "rc-5"), 3: ("rc-5", "rc-5x-20"), 4: ("rc-5-sz", "rc-5-sz"), 5: ("jvc", "jvc"),
	6: ("sony", "sony-12"), 7: ("sony", "sony-15"), 8: ("sony", "sony-20"),
	9: ("nec", "nec"), 10: ("nec", "necx"), 11: ("nec", "nec-32"), 12: ("sanyo", "sanyo"),
	15: ("rc-6", "rc-6-0"), 16: ("rc-6", "rc-6-6a-20"), 17: ("rc-6", "rc-6-6a-24"),
	18: ("rc-6", "rc-6-6a-32"), 19: ("rc-6", "rc-6-mce"), 20: ("sharp", "sharp"), 21: ("xmp", "xmp"),
	24: ("rc-mm", "rc-mm-12"), 25: ("rc-mm", "rc-mm-24"), 26: ("rc-mm", "rc-mm-32"),
}
VARIANTS = {variant: proto for proto, (_, variant) in PROTOCOLS.items()}

EV_KEY, EV_MSC, MSC_SCAN = 1, 4, 4
INPUT_EVENT = struct.Struct("llHHi")  # struct input_event on 64 bit: timeval, type, code, value
LIRC_SET_REC_MODE = 0x40046912
LIRC_MODE_SCANCODE = 0x00000008
LIRC_SCANCODE = struct.Struct("<QHHIQ")  # timestamp, flags, rc_proto, keycode, scancode
LIRC_FLAG_REPEAT = 2
EVIOCSKEYCODE_V2 = 0x40284504
EVIOCGNAME = 0x80ff4506
RC = "/sys/class/rc"


def protocolName(proto):
	return PROTOCOLS.get(proto, (f"proto{proto}", f"proto{proto}"))[1]


class RcDevice:
	"""An rc-core receiver (the SoC's IR input): /sys/class/rc/rcN, its lirc and event nodes."""

	def __init__(self, name):
		self.name = name
		self.path = os.path.join(RC, name)
		self.lirc = self.event = None
		for entry in os.listdir(self.path):
			if entry.startswith("lirc"):
				self.lirc = "/dev/" + entry
			if entry.startswith("input"):
				for sub in os.listdir(os.path.join(self.path, entry)):
					if sub.startswith("event"):
						self.event = "/dev/input/" + sub

	@staticmethod
	def find():
		"""The IR receiver of the box: the rc device with a lirc node (meson-ir), or None."""
		try:
			names = sorted(os.listdir(RC))
		except OSError:
			return None
		devices = [RcDevice(n) for n in names]
		for d in devices:
			if d.lirc and "meson" in d.driver():
				return d
		return next((d for d in devices if d.lirc), None)

	def driver(self):
		try:
			return os.path.basename(os.readlink(os.path.join(self.path, "device", "driver")))
		except OSError:
			return ""

	def protocols(self):
		"""(available, enabled) protocol names from sysfs ("[nec] rc-5 ...": enabled in brackets)."""
		with open(os.path.join(self.path, "protocols")) as f:
			words = f.read().split()
		available = [w.strip("[]") for w in words]
		enabled = [w.strip("[]") for w in words if w.startswith("[")]
		return available, enabled

	def setProtocols(self, names):
		"""Enables exactly these protocols ("all": every decoder of the kernel)."""
		available, _ = self.protocols()
		wanted = [n for n in available if n not in ("lirc", "none")] if names == "all" else [n for n in names if n in available]
		with open(os.path.join(self.path, "protocols"), "w") as f:
			f.write("none")
		for n in wanted:
			with open(os.path.join(self.path, "protocols"), "w") as f:
				f.write("+" + n)
		return wanted

	def clearKeymap(self, keymap):
		"""Maps the scancodes of keymap to KEY_RESERVED again (before another one is loaded)."""
		self._setKeys({scan: 0 for scan in keymap.scancodes})

	def loadKeymap(self, keymap):
		self.setProtocols(sorted(keymap.protocols) or "all")
		self._setKeys({scan: KEYCODES.get(key, 0) for scan, key in keymap.scancodes.items()})

	def _setKeys(self, table):
		if not self.event:
			raise OSError(f"{self.name}: no input device")
		fd = os.open(self.event, os.O_RDWR | os.O_CLOEXEC)
		try:
			for scan, code in table.items():
				entry = struct.pack("<BBHI32s", 0, 4, 0, code, struct.pack("<I", scan & 0xFFFFFFFF))
				fcntl.ioctl(fd, EVIOCSKEYCODE_V2, entry)
		finally:
			os.close(fd)


class Keymap:
	"""scancode -> Enigma2 key name, with the protocol variant of each scancode."""

	def __init__(self):
		self.scancodes = {}  # scan -> "KEY_..."
		self.variants = {}   # scan -> TOML variant ("necx", ...)

	@property
	def protocols(self):
		return {PROTOCOLS[VARIANTS[v]][0] for v in self.variants.values() if v in VARIANTS}

	def keys(self):
		return set(self.scancodes.values())

	def toml(self, title="amlx5m"):
		"""ir-keytable TOML: one [[protocols]] table per variant."""
		lines = [f"# Taught on the box with the {title} boot menu.", ""]
		for variant in sorted(set(self.variants.values())):
			proto = PROTOCOLS[VARIANTS[variant]][0] if variant in VARIANTS else variant
			lines += ["[[protocols]]", f'name = "{title}-{variant}"', f'protocol = "{proto}"']
			if proto in ("nec", "rc-5", "rc-6", "sony", "rc-mm") and proto != variant:
				lines.append(f'variant = "{variant}"')
			lines.append("[protocols.scancodes]")
			for scan in sorted(s for s, v in self.variants.items() if v == variant):
				lines.append(f'0x{scan:x} = "{self.scancodes[scan]}"')
			lines.append("")
		return "\n".join(lines)

	@staticmethod
	def parse(text):
		"""Reads the TOML written by toml() (and plain ir-keytable files of the same shape)."""
		km, proto, variant = Keymap(), None, None
		for raw in text.splitlines():
			line = raw.split("#", 1)[0].strip()
			if line.startswith("[[protocols]]"):
				proto = variant = None
				continue
			m = re.match(r'(protocol|variant)\s*=\s*"([^"]+)"', line)
			if m:
				if m[1] == "protocol":
					proto = m[2]
				else:
					variant = m[2]
				continue
			m = re.match(r'(0x[0-9a-fA-F]+|\d+)\s*=\s*"(KEY_\w+)"', line)
			if m:
				scan = int(m[1], 0)
				km.scancodes[scan] = m[2]
				km.variants[scan] = variant or proto or "nec"
		return km

	@staticmethod
	def load(path):
		with open(path) as f:
			return Keymap.parse(f.read())


class ScancodeReader:
	"""Decoded remote presses from /dev/lircN: (scancode, rc_proto) per new press."""

	def __init__(self, rc):
		self.fd = os.open(rc.lirc, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
		fcntl.ioctl(self.fd, LIRC_SET_REC_MODE, struct.pack("I", LIRC_MODE_SCANCODE))
		self.events = []  # (seconds, scancode, proto, flags) for the teach log

	def close(self):
		os.close(self.fd)

	def next(self, timeout):
		"""The next press within timeout seconds as (scancode, proto), None on timeout.
		Repeat frames of a held key are skipped."""
		end = time.monotonic() + timeout
		while True:
			left = end - time.monotonic()
			if left <= 0:
				return None
			if not select.select([self.fd], [], [], left)[0]:
				return None
			try:
				data = os.read(self.fd, LIRC_SCANCODE.size * 16)
			except BlockingIOError:
				continue
			for i in range(0, len(data) - LIRC_SCANCODE.size + 1, LIRC_SCANCODE.size):
				stamp, flags, proto, _, scan = LIRC_SCANCODE.unpack_from(data, i)
				self.events.append((stamp / 1e9, scan, proto, flags))
				if not flags & LIRC_FLAG_REPEAT:
					return scan, proto


class Input:
	"""Menu keys from the IR receiver and from USB keyboards.

	With a keymap the remote's keys arrive as KEY_ events. Without one every scancode is
	reported as "any" (an unknown remote can still step through a menu)."""

	def __init__(self, rc=None):
		self.rc = rc
		self.keymap = None
		self.fds = {}
		self.reopen()

	def reopen(self):
		for fd in self.fds:
			os.close(fd)
		self.fds = {}
		try:
			names = sorted(os.listdir("/dev/input"))
		except OSError:
			names = []
		for n in names:
			if not n.startswith("event"):
				continue
			path = "/dev/input/" + n
			try:
				fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
			except OSError:
				continue
			self.fds[fd] = path

	def close(self):
		for fd in self.fds:
			os.close(fd)
		self.fds = {}

	def useKeymap(self, keymap):
		self.keymap = keymap

	def read(self, timeout):
		"""The next action ("up", "down", "left", "right", "ok", "back", "menu", "power",
		"key:<name>" for other keys, "any" for an unknown remote) or None on timeout."""
		end = time.monotonic() + timeout if timeout is not None else None
		rcEvent = self.rc.event if self.rc else None
		while True:
			left = None if end is None else end - time.monotonic()
			if left is not None and left <= 0:
				return None
			ready = select.select(list(self.fds), [], [], left)[0]
			if not ready:
				return None
			for fd in ready:
				try:
					data = os.read(fd, INPUT_EVENT.size * 32)
				except (BlockingIOError, OSError):
					continue
				fromRc = self.fds[fd] == rcEvent
				for i in range(0, len(data) - INPUT_EVENT.size + 1, INPUT_EVENT.size):
					_, _, kind, code, value = INPUT_EVENT.unpack_from(data, i)
					if kind == EV_KEY and value in (1, 2):  # press and auto repeat
						name = KEYNAMES.get(code)
						if name:
							return ACTIONS.get(name, "key:" + name)
					elif kind == EV_MSC and code == MSC_SCAN and fromRc:
						if not self.keymap or (value & 0xFFFFFFFF) not in self.keymap.scancodes:
							return "any"
