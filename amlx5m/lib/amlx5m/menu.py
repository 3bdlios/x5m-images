# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""The amlx5m boot menu and recovery.

Called by /init. "protect" makes the eMMC read-only. "boot" / "recovery" show the menu;
the chosen slot is written to /run/amlx5m/boot.env for /init (SLOT, DATA, BOOT, KERNEL).
Android, restart and power off reboot from here.
"""
import ctypes
import os
import subprocess
import sys
import threading
import time

from . import android, boot, i18n, net, remote, screen, storage, teach, ui, update

RUN = "/run/amlx5m"
SLOTDATA = "/slotdata"     # data partition, mounted once (rw) and handed to /init
SHARE = "/usr/share/amlx5m"
SYSTEM = "amlx5m"            # our folder on the boot partition (kernel image, logs)
EXCHANGE = android.EXCHANGE  # amlx5m/: remote, firmware and model for the slots
KEYMAP = "rc_keymap.toml"
TRIES = "tries"            # amlx5m/tries: slot starts not yet confirmed by Enigma2 (amlx5m-ok)
MAX_TRIES = 3
RECOVERY_FLAG = "recovery" # amlx5m/recovery, put there on a PC: the recovery opens once
ORM_PLUGIN = "usr/lib/enigma2/python/Plugins/SystemPlugins/RecoveryManager"
ORM_ONCE = "etc/enigma2/.orm-once"  # openATV's enigma2.sh starts the Recovery Manager once


def uptime():
	return storage.read("/proc/uptime", "0").split()[0]


def log(*args):
	print(f"{uptime():>8} amlx5m:", *args, flush=True)


def rebootTo(target):
	"""target: "sd" (vendor U-Boot runs aml_autoscript again), "android" or "off"."""
	os.sync()
	if target == "off":
		subprocess.run(["poweroff", "-f"])
	elif target == "android":
		subprocess.run(["reboot", "-f"])
	else:
		libc = ctypes.CDLL(None, use_errno=True)
		# reboot(MAGIC1, MAGIC2, LINUX_REBOOT_CMD_RESTART2, "update")
		libc.syscall(ctypes.c_long(142), ctypes.c_ulong(0xFEE1DEAD), ctypes.c_ulong(672274793),
		             ctypes.c_ulong(0xA1B2C3D4), ctypes.c_char_p(b"update"))
		subprocess.run(["reboot", "-f"])
	time.sleep(30)


class App:
	def __init__(self):
		os.makedirs(RUN, exist_ok=True)
		self.medium = storage.Medium(log=log)
		self.bootRoot = os.path.join(RUN, "boot")
		self.dataRoot = os.path.join(RUN, "data")
		self.bootRw = False
		storage.mount(storage.Medium.node(self.medium.boot), self.bootRoot, "vfat", "ro,noexec,umask=022")
		self.settings = boot.Settings(self.bootRoot, self.rw)
		ui.setLanguage(self.settings.language() or "en")
		uuid = storage.blkid(storage.Medium.node(self.medium.data), "UUID")
		self.settings.fixKernelDevice(storage.Medium.node(self.medium.kernel), uuid)

		self.rc = remote.RcDevice.find()
		self.keymap = None
		self.screen = self.input = None
		self.slots = {}
		# The data partition is mounted in the background: after an unclean shutdown ext4
		# replays its journal first (10 s and more on a USB stick); the menu shows meanwhile.
		self.dataReady = threading.Event()
		self.preparing = False  # first start: the data partition is being enlarged
		self.quiet = False      # hidden menu: the start screen is the logo alone
		self.network = None     # thread that connects the cable while the recovery is open
		threading.Thread(target=self.mountData, daemon=True).start()
		log(f"next start: {self.settings.next()}, menu timeout {self.settings.timeout()} s, remote {self.rc.name if self.rc else 'none'}")

	# -- helpers

	def rw(self):
		"""The boot partition becomes writable (once), for settings, the remote and firmware."""
		if not self.bootRw:
			subprocess.run(["mount", "-o", "remount,rw", self.bootRoot], capture_output=True)
			self.bootRw = True
			os.makedirs(os.path.join(self.bootRoot, SYSTEM), exist_ok=True)

	def path(self, *parts):
		return os.path.join(self.bootRoot, *parts)

	def mountData(self):
		try:
			node = storage.Medium.node(self.medium.data)
			grow = False
			try:
				storage.growPartition(self.medium.disk, self.medium.data, log=log)
				grow = storage.filesystemSmaller(node, self.medium.data)
			except (OSError, ValueError) as error:
				log(f"grow: {error}")
			if not storage.isMounted(SLOTDATA):
				storage.mount(node, SLOTDATA, "ext4", "rw,noatime")
			log("data partition mounted")
			if grow:
				self.preparing = True
				storage.growFilesystem(node, log=log)
			for slot in boot.SLOTS:
				info = boot.slotInfo(SLOTDATA, slot)
				if info:
					self.slots[slot] = info
		except OSError as error:
			log(error)
		finally:
			self.dataReady.set()

	def waitData(self, title="Starting"):
		"""Waits for the data partition, with a notice on screen if that takes a while."""
		if self.dataReady.wait(0.5):
			return
		if self.screen:
			if self.preparing:
				self.screen.panel(title, "", "Preparing the storage…", ["First start only. Do not switch the box off."], footer="")
			else:
				self.screen.panel(title, "", "Checking the data partition…",
				                  ["The last shutdown left it open: ext4 repairs its journal first."], footer="")
		self.dataReady.wait()

	def openScreen(self):
		if self.screen:
			return
		wanted = storage.read(os.path.join(RUN, "uboot-mode")) or None
		log("opening the screen")
		self.screen = screen.Screen(os.path.join(SHARE, "amlx5m-font.bin"), wanted, log=log)
		self.screen.model = self.modelText()
		self.input = remote.Input(self.rc)
		self.loadKeymap()
		log("screen and remote ready")
		# No diagnostics file at every start (it competed with the start for the USB stick):
		# the log of each start is on the data partition, the file on errors or on request.

	def loadKeymap(self):
		path = self.path(EXCHANGE, KEYMAP)
		self.keymap = None
		if self.rc and os.path.isfile(path):
			try:
				km = remote.Keymap.load(path)
				if km.scancodes:
					self.rc.loadKeymap(km)
					self.keymap = km
			except OSError as error:
				log(f"keymap: {error}")
		elif self.rc:
			self.rc.setProtocols("all")
		if self.input:
			self.input.useKeymap(self.keymap)

	def diagnostics(self, name):
		parts = [("cmdline", storage.read("/proc/cmdline")), ("kernel", os.uname().release),
		         ("display", f"{self.screen.modeName if self.screen else '-'} via {self.screen.how if self.screen else '-'}"),
		         ("modes", " ".join(screen.drm.modeName(m) for m in self.screen.out.modes) if self.screen else ""),
		         ("medium", f"{self.medium.disk} {self.medium.boot} {self.medium.kernel} {self.medium.data} {self.medium.hdd}"),
		         ("slots", repr(self.slots)), ("remote", f"{self.rc.name if self.rc else 'none'}, keymap {'yes' if self.keymap else 'no'}"),
		         ("menu.log", storage.read(os.path.join(RUN, "menu.log"))[-30000:]),
		         ("init.log", storage.read(os.path.join(RUN, "init.log"))[-30000:]),
		         ("dmesg", subprocess.run(["dmesg"], capture_output=True, text=True, errors="replace").stdout[-120000:])]
		try:
			self.rw()
			storage.write(self.path(SYSTEM, name), "".join(f"===== {t}\n{v}\n\n" for t, v in parts))
		except OSError as error:
			log(f"diagnostics: {error}")

	def notice(self, title, headline, lines, seconds=4):
		self.screen.panel(title, "", headline, lines, footer="")
		time.sleep(seconds)

	def modelText(self):
		info = android.readProps(self.path(EXCHANGE, "android.txt"))
		name = info.get("model") or ""
		parts = ["X5M", "S905X5M"] + ([name] if name and name.lower() not in ("ross", "amlogic") else [])
		return "  ·  ".join(parts)

	# -- remote teaching

	def firstStart(self):
		"""Language, then the remote. Works with any remote: no key is known yet."""
		codes = [code for code, _ in i18n.LANGUAGES]
		names = [name for _, name in i18n.LANGUAGES]
		index = 0
		while True:
			ui.languageChoice(self.screen.canvas, self.screen.fonts, names, index, self.screen.model)
			self.screen.present()
			if self.input.read(3.0) is not None:
				break
			index = (index + 1) % len(codes)
		log(f"language {codes[index]}")
		ui.setLanguage(codes[index])
		try:
			self.settings.set("language", codes[index])
		except OSError as error:
			log(f"language save: {error}")
		self.drain()
		if self.rc:
			self.teachRemote()

	def drain(self, seconds=0.5):
		"""Drops the repeats of the last key press."""
		end = time.monotonic() + seconds
		while time.monotonic() < end:
			self.input.read(max(0.0, end - time.monotonic()))

	def teachRemote(self):
		if not self.rc:
			self.notice("Remote control", "No IR receiver", ["!This box has no infrared receiver the kernel knows."])
			return
		self.screen.panel(teach.TITLE, "", "Press any key to start",
		                  ["1.  Point your remote at the box.", "2.  Press the key whose name is on the screen, once.",
		                   "3.  Your remote does not have that key? Press OK.", "4.  To finish, press EXIT twice."])
		if self.input.read(None) in ("back", "key:KEY_ESC"):
			return
		self.drain()
		if self.keymap:
			self.rc.clearKeymap(self.keymap)
		result = teach.teach(self.screen, self.rc, log=log)
		try:
			self.rw()
			os.makedirs(self.path(EXCHANGE), exist_ok=True)
			storage.write(self.path(EXCHANGE, "rcu-teach.log"), "\n".join(result.journal) + "\n")
			if not result.missing:  # without arrows, OK and EXIT the menus could not be used
				storage.write(self.path(EXCHANGE, KEYMAP), result.keymap.toml())
		except OSError as error:
			log(f"keymap save: {error}")
		os.sync()
		self.loadKeymap()
		self.notice(teach.TITLE, "Not saved" if result.missing else "Remote control saved", teach.summary(result), 5)

	# -- boot menu

	def menuEntries(self):
		"""[(code, entry)] of the boot menu wheel: the slots with an image, Android, recovery."""
		out = []
		for n in boot.SLOTS:
			info = self.slots.get(n)
			if info:
				out.append((n, {"label": ui.slotLabel(info["text"], n),
				                "logo": ui.logoKey(info["distro"]),
				                "counter": ui.T("Slot {n} / {m}", n=n, m=len(boot.SLOTS))}))
		out.append(("android", {"label": ui.T("Android"), "logo": "android", "counter": ""}))
		out.append(("recovery", {"label": ui.T("Recovery"), "logo": "recovery", "counter": ""}))
		return out

	def bootMenu(self, default):
		"""Returns a slot number, "android" or "recovery"."""
		timeout = self.settings.timeout()
		self.openScreen()
		if timeout == 0 and self.keymap:
			# Hidden menu: a short window for MENU / OK / Esc, then the default system.
			if self.keyWindow(2.0):
				return "recovery"
			self.waitData()
			if default in self.slots:
				self.quiet = True
				return default
		# The wheel lists the slots found so far; it is filled again once the data partition
		# is mounted (a journal replay may take a while after an unclean shutdown).
		ui.logos()
		if not self.keymap and not self.settings.language():
			self.firstStart()
		entries = self.menuEntries()
		codes = [code for code, _ in entries]
		index = codes.index(default) if default in codes else 0
		sel = float(index)
		total = float(timeout or boot.DEFAULT_TIMEOUT)
		deadline = time.monotonic() + total
		known = self.dataReady.is_set()
		while True:
			now = time.monotonic()
			if not known and self.dataReady.is_set():
				known = True
				current = codes[index]
				entries = self.menuEntries()
				codes = [code for code, _ in entries]
				index = codes.index(current if current in codes else default) if (current in codes or default in codes) else 0
				sel = float(index)
			left = None if deadline is None else max(0.0, deadline - now)
			if left == 0:
				self.waitData()
				return default if default in self.slots else (min(self.slots) if self.slots else "recovery")
			sel += (index - sel) * 0.4 if abs(index - sel) > 0.02 else index - sel
			animating = abs(index - sel) > 0.001
			state = {"entries": [entry for _, entry in entries], "index": index, "sel": sel,
			         "left": left, "total": total}
			if not self.keymap:
				state.update(left=None, hint="No remote control is taught yet: press any key on your remote to teach it.")
			ui.bootMenu(self.screen.canvas, self.screen.fonts, state)
			self.screen.present()
			action = self.input.read(0.02 if animating else 0.25)
			if action is None:
				continue
			deadline = None
			if action == "any" and not self.keymap:
				self.teachRemote()
				continue
			if action in ("up", "left"):
				index = max(0, index - 1)
			elif action in ("down", "right"):
				index = min(len(entries) - 1, index + 1)
			elif action in ("menu", "back", "key:KEY_ESC"):
				return "recovery"
			elif action == "ok":
				code = codes[index]
				if isinstance(code, int):
					self.waitData()
					return code if code in self.slots else "recovery"
				return code

	def keyWindow(self, seconds):
		"""True if MENU, OK, BACK or Esc is pressed within seconds (hidden boot menu)."""
		end = time.monotonic() + seconds
		while time.monotonic() < end:
			action = self.input.read(max(0.0, end - time.monotonic()))
			if action in ("menu", "ok", "back", "key:KEY_ESC"):
				log(f"recovery asked for with {action}")
				return True
		return False

	# -- recovery

	def sectionItems(self, code):
		"""[(key, label, value, kind, help)] of a recovery section."""
		s = self.settings
		timeout = s.timeout()
		items = []
		if code == "systems":
			for n in boot.SLOTS:
				info = self.slots.get(n)
				items.append((("slot", n), ("Slot {n}", {"n": n}), info["text"] if info else "empty", "on" if info else "off",
				              "OK: start it once. RIGHT: make it the default." if info else "Empty slot."))
			for n in boot.SLOTS:
				if self.slots.get(n) and os.path.exists(os.path.join(SLOTDATA, f"linuxrootfs{n}", ORM_PLUGIN)):
					items.append((("orm", n), ("Recovery Manager of slot {n}", {"n": n}), "openATV", "action",
					              "Starts the slot with openATV's Recovery Manager instead of Enigma2, once: online images, backups and flashing."))
		elif code == "boot":
			default = s.next()
			items.append(("default", "Default system", (("Slot {n}", {"n": default}) if isinstance(default, int) else str(default)), "action",
			              "OK: the next system with an image becomes the default."))
			items.append(("timeout", "Boot menu", ("Hidden" if timeout == 0 else ("Shown  ·  {s} s", {"s": timeout})), "on" if timeout else "off",
			              "Boot menu: shown for the set time before the default system starts, or hidden: the default system starts at once. The recovery stays reachable with MENU at the logo."))
			items.append(("emergency", "Emergency recovery key", "MENU at the logo", "action",
			              "MENU, OK or Esc right after the logo opens the recovery. It also opens by itself when Enigma2 failed to start 3 times."))
		elif code == "remote":
			items.append(("teach", "Teach the remote control", "", "", "Teach any infrared remote, key by key."))
			items.append(("forget", "Forget the taught remote control", "", "", "The next start asks for a remote control again."))
		elif code == "network":
			eth = net.ethernet()
			cable, ip = net.status(eth)
			if not eth:
				value, kind = "not found", "off"
			elif ip:
				value, kind = ("Connected  ·  {ip}", {"ip": ip}), "on"
			elif self.network and self.network.is_alive():
				value, kind = "Connecting…", "warn"
			elif cable:
				value, kind = "Cable connected, no address", "warn"
			else:
				value, kind = "No cable", "off"
			items.append(("ethernet", "Ethernet", value, kind, "OK: ask the router for an address (DHCP)."))
			items.append(("wifi", "Wi-Fi", "Soon", "off", "Wi-Fi in the recovery comes with an update. Use a cable until then."))
		elif code == "device":
			name = dict(i18n.LANGUAGES)[ui.T.code]
			items.append(("language", "Language", name, "action", "OK: switch between English and Arabic."))
			items.append(("info", "amlx5m version", storage.read(os.path.join(SHARE, "version"), "?"), "action", ""))
			info = android.readProps(self.path(EXCHANGE, "android.txt"))
			items.append(("info", "Android model", " ".join(x for x in (info.get("brand"), info.get("model")) if x) or "?", "action", ""))
			items.append(("info", "Kernel", os.uname().release, "action", ""))
			items.append(("info", "Display", self.screen.modeName, "action", ""))
			items.append(("info", "Boot medium", f"{self.medium.disk}  ·  {storage.sectors(self.medium.disk) * 512 // 10**9} GB", "action", ""))
		elif code == "advanced":
			items.append(("update", "Update the boot system", ("Installed {v}", {"v": storage.read(os.path.join(SHARE, "version"), "?")}), "action",
			              "OK: look for a newer amlx5m in the X5M feed (needs the network) and install it. The current one stays as the fallback."))
			items.append(("firmware", "Copy the video firmware from Android again", "", "",
			              "The video decoder of this SoC runs only with the signed firmware of the box's own Android. It is copied once per box, read only."))
			items.append(("diag", "Write the diagnostics to the boot partition", "", "", "amlx5m/diag-menu.txt on the boot partition, for support."))
		elif code == "power":
			items.append(("android", "Start Android", "", "", ""))
			items.append(("restart", "Restart", "", "", ""))
			items.append(("off", "Power off", "", "", ""))
		return items

	def recovery(self, emergency=None):
		"""Returns a slot number, "android", "restart", "off" or "menu"."""
		self.openScreen()
		self.connectNetwork()
		section, item, focus = 0, 0, "sections"
		while True:
			code = ui.SECTIONS[section][0]
			items = self.sectionItems(code)
			item = min(item, max(0, len(items) - 1))
			state = {"section": section, "focus": focus, "item": item, "model": self.screen.model, "emergency": emergency,
			         "items": [(label, value, kind) for _, label, value, kind, _ in items],
			         "help": items[item][4] if focus == "items" and items else ""}
			ui.recovery(self.screen.canvas, self.screen.fonts, state)
			self.screen.present()
			# The network section shows the connection as it comes up.
			action = self.input.read(1.0 if code == "network" else None)
			if action is None:
				continue
			if ui.T.rtl and action in ("left", "right"):
				action = "right" if action == "left" else "left"
			if action in ("up", "down"):
				step = -1 if action == "up" else 1
				if focus == "sections":
					section = (section + step) % len(ui.SECTIONS)
					item = 0
				elif items:
					item = (item + step) % len(items)
			elif action == "right" and focus == "sections" and items:
				focus, item = "items", 0
			elif action in ("left", "back", "key:KEY_ESC"):
				if focus == "items":
					focus = "sections"
				else:
					return "menu"
			elif action == "right" and focus == "items" and items and items[item][0][0] == "slot" and items[item][0][1] in self.slots:
				self.settings.setNext(items[item][0][1])
			elif action == "ok":
				if focus == "sections":
					focus, item = "items", 0
					continue
				if not items:
					continue
				result = self.doItem(items[item][0])
				if result:
					return result
			elif action == "any":
				if focus == "sections":
					section = (section + 1) % len(ui.SECTIONS)

	def connectNetwork(self):
		"""Ethernet comes up by itself while the recovery is open."""
		if not (self.network and self.network.is_alive()):
			self.network = threading.Thread(target=net.connect, kwargs={"log": log}, daemon=True)
			self.network.start()

	def doItem(self, key):
		"""Runs a recovery item; returns a result for recovery() to return, or None."""
		if isinstance(key, tuple) and key[0] == "orm":
			self.waitData()
			try:
				with open(os.path.join(SLOTDATA, f"linuxrootfs{key[1]}", ORM_ONCE), "w"):
					pass
			except OSError as error:
				log(f"orm: {error}")
				return None
			return key[1]
		if isinstance(key, tuple) and key[0] == "slot":
			if key[1] in self.slots:
				return key[1]
			return None
		if key == "default":
			slots = sorted(self.slots)
			if slots:
				current = self.settings.next()
				nxt = slots[(slots.index(current) + 1) % len(slots)] if current in slots else slots[0]
				self.settings.setNext(nxt)
		elif key == "timeout":
			values = boot.TIMEOUTS
			timeout = self.settings.timeout()
			self.settings.setTimeout(values[(values.index(timeout) + 1) % len(values)] if timeout in values else boot.DEFAULT_TIMEOUT)
		elif key == "teach":
			self.teachRemote()
		elif key == "forget":
			if self.keymap:
				self.rc.clearKeymap(self.keymap)
			try:
				self.rw()
				os.remove(self.path(EXCHANGE, KEYMAP))
			except OSError:
				pass
			self.loadKeymap()
			self.notice("Remote control", "Forgotten", ["The next start asks for a remote control again."])
		elif key == "ethernet":
			eth = net.ethernet()
			if eth:
				self.screen.panel("Network", "", "Connecting…", [("Ethernet ({iface})", {"iface": eth})])
				self.connectNetwork()
				self.network.join(40)
				ip = net.status(eth)[1]
				self.notice("Network", ("Connected  ·  {ip}", {"ip": ip}) if ip else "No address", [] if ip else ["!Check the cable and the router."], 3)
		elif key == "update":
			self.updateBootSystem()
		elif key == "language":
			codes = [code for code, _ in i18n.LANGUAGES]
			new = codes[(codes.index(ui.T.code) + 1) % len(codes)]
			self.settings.set("language", new)
			ui.setLanguage(new)
		elif key == "firmware":
			self.screen.panel("Video firmware", "", "Copying from Android…", ["The eMMC is only read."])
			self.rw()
			ok = android.export(self.bootRoot, log=log, force=True)
			self.notice("Video firmware", "Done" if ok else "Not copied", ["See amlx5m/diag-menu.txt on the boot partition."])
		elif key == "diag":
			self.diagnostics("diag-menu.txt")
			self.notice("Diagnostics", "Done", ["amlx5m/diag-menu.txt"], 2)
		elif key in ("android", "restart", "off"):
			return key
		return None

	# -- updating amlx5m itself

	def confirm(self, title, headline, lines):
		"""OK: yes, EXIT / BACK / LEFT: no."""
		self.screen.panel(title, "", headline, list(lines) + ["", "OK: yes    EXIT: no"])
		while True:
			action = self.input.read(None)
			if action == "ok":
				return True
			if action in ("back", "left", "right", "menu", "key:KEY_ESC"):
				return False

	def updateBootSystem(self):
		title = "Update the boot system"
		current = storage.read(os.path.join(SHARE, "version"), "0")
		eth = net.ethernet()
		if eth and not net.status(eth)[1]:
			self.screen.panel(title, "", "Connecting…", [("Ethernet ({iface})", {"iface": eth})])
			self.connectNetwork()
			self.network.join(40)
		if not net.status(eth)[1] if eth else True:
			self.notice(title, "No network", ["!Connect the box with a cable (Network section)."], 4)
			return
		self.screen.panel(title, "", "Looking in the X5M feed…", [("Installed {v}", {"v": current})])
		try:
			net.setClock(log=log)
			info = update.feedInfo(net.fetch)
		except Exception as error:  # network, TLS, JSON
			log(f"update: feed: {error}")
			self.notice(title, "The feed cannot be read", [f"!{error}"[:90]], 5)
			return
		latest = info["version"]
		if update.versionKey(latest) <= update.versionKey(current):
			self.notice(title, ("amlx5m {v} is the newest", {"v": current}), [], 4)
			return
		notes = info.get("notes", {})
		note = notes.get(ui.T.code) or notes.get("en") or "" if isinstance(notes, dict) else str(notes)
		if not self.confirm(title, ("Install amlx5m {v}?", {"v": latest}),
		                    [("Installed {v}", {"v": current}), note[:100]] if note else [("Installed {v}", {"v": current})]):
			return
		def progress(done, total):
			if total:
				self.screen.panel(title, "", ("Downloading {p} %", {"p": done * 100 // total}), [("amlx5m {v}", {"v": latest})])
		try:
			data = update.download(info, net.fetch, progress)
			self.screen.panel(title, "", "Installing…", ["Do not switch the box off."])
			self.rw()
			update.install(self.bootRoot, storage.Medium.node(self.medium.kernel), data, log=log)
		except Exception as error:
			log(f"update: {error}")
			self.notice(title, "Not installed", [f"!{error}"[:90], "The boot system was not changed."], 6)
			return
		if self.confirm(title, ("amlx5m {v} installed", {"v": latest}), ["Restart now to use it?"]):
			self.close()
			self.releaseData()
			rebootTo("sd")

	# -- emergency

	def triesPath(self):
		"""On the data partition (ext4 writes in the background; FAT would cost seconds)."""
		return os.path.join(SLOTDATA, "amlx5m", TRIES)

	def tries(self):
		self.dataReady.wait(30)
		try:
			return int(storage.read(self.triesPath(), "0") or 0)
		except ValueError:
			return 0

	def setTries(self, n):
		try:
			os.makedirs(os.path.dirname(self.triesPath()), exist_ok=True)
			storage.write(self.triesPath(), f"{n}\n", durable=False)
		except OSError as error:
			log(f"tries: {error}")

	def emergencyReason(self):
		"""Why the emergency recovery opens by itself, or None."""
		flag = self.path(SYSTEM, RECOVERY_FLAG)
		if os.path.exists(flag) or os.path.exists(self.path(RECOVERY_FLAG)):
			self.rw()
			for path in (flag, self.path(RECOVERY_FLAG)):
				try:
					os.remove(path)
				except OSError:
					pass
			return "Asked for by the file amlx5m/recovery"
		if self.tries() >= MAX_TRIES:
			return "Enigma2 did not start 3 times in a row"
		return None

	# -- starting a slot

	def startSlot(self, slot):
		log(f"starting slot {slot}")
		first = not android.exported(self.bootRoot)
		log(f"video firmware {'missing' if first else 'present'}")
		if self.screen:
			info = self.slots.get(slot) or {}
			lines = ["First start on this box: copying the video firmware from Android (once)."] if first else []
			ui.starting(self.screen.canvas, self.screen.fonts, ui.logoKey(info.get("distro", "")),
			            ui.slotLabel(info.get("text", ""), slot), lines, quiet=self.quiet and not first)
			self.screen.present()
			self.screen.starting = True
			log("start screen shown")
		if first:
			try:
				self.rw()
				android.export(self.bootRoot, log=log)
			except (OSError, ValueError) as error:
				log(f"android export: {error}")
		log("firmware checked")
		self.settings.ranLast(slot)
		log("start records written")
		# Counted until Enigma2 confirms the start (amlx5m-ok in the slot resets it).
		self.setTries(self.tries() + 1)
		log("start counted")
		storage.write(os.path.join(RUN, "boot.env"),
		              f"SLOT=linuxrootfs{slot}\nDATA={storage.Medium.node(self.medium.data)}\n"
		              f"BOOT={storage.Medium.node(self.medium.boot)}\nKERNEL={storage.Medium.node(self.medium.kernel)}\n")

	def releaseData(self):
		"""Before a reboot: the data partition is unmounted cleanly."""
		self.dataReady.wait(30)
		storage.umount(SLOTDATA)

	def close(self):
		# The kernel log of this start goes to the data partition (/init); nothing more here.
		if self.input:
			self.input.close()
		# The screen is not released: its last picture ("Starting…") stays until the slot's
		# boot logo replaces it, and the kernel frees it when this process ends (0.7 s saved).
		if self.screen:
			self.screen.out.lib.drmDropMaster(self.screen.out.fd)
			if self.screen.starting:
				self.screen.hold()
		# No global sync: ext4 (journaled) keeps writing in the background while the slot
		# starts; unmounting the FAT boot partition writes that one out.
		# Read-only in a normal start: the unmount is immediate. After a write (settings, a new
		# remote, another slot) it writes the FAT out, about 2 s on a USB stick.
		storage.umount(self.bootRoot)
		log(f"closed ({'written' if self.bootRw else 'read-only'})")


def run(mode):
	log(f"menu start ({mode})")
	app = App()
	try:
		target = app.settings.next()
		if target == "android":
			app.settings.setNext(app.settings.slotOf(app.settings.record("cmdline.txt")) or 1)
			app.close()
			app.releaseData()
			rebootTo("android")
			return 1
		emergency = app.emergencyReason()
		if emergency:
			log(f"emergency recovery: {emergency}")
			app.setTries(0)
			choice = "emergency"
		elif target == "recovery" or mode == "recovery":
			app.settings.setNext(app.settings.slotOf(app.settings.record("cmdline.txt")) or 1)
			choice = "recovery"
		else:
			choice = app.bootMenu(target if target in boot.SLOTS else 1)
		while True:
			if choice in ("recovery", "emergency"):
				choice = app.recovery(emergency if choice == "emergency" else None)
				continue
			if choice == "menu":
				choice = app.bootMenu(app.settings.next() if app.settings.next() in boot.SLOTS else 1)
				continue
			if choice in ("android", "off"):
				app.close()
				app.releaseData()
				rebootTo(choice)
				return 1
			if choice == "restart":
				app.close()
				app.releaseData()
				rebootTo("sd")
				return 1
			if isinstance(choice, int):
				app.waitData()
			if isinstance(choice, int) and choice in app.slots:
				app.startSlot(choice)
				app.close()
				return 0
			choice = "recovery"
	except Exception:
		import traceback
		log(traceback.format_exc())
		try:
			app.diagnostics("diag-error.txt")
		finally:
			app.close()
		raise


def main(argv):
	mode = argv[1] if len(argv) > 1 else "boot"
	if mode == "protect":
		storage.protectEmmc(log=log)
		return 0
	return run(mode)


if __name__ == "__main__":
	sys.exit(main(sys.argv))
