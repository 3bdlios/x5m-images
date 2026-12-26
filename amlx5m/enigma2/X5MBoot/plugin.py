# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""X5M Boot: the amlx5m boot system from Enigma2 (Menu > Setup > System, and the plugins).

Always starting Enigma2 from the USB flash or SD card, the boot menu (shown for some seconds or
hidden), its language, version and update from the X5M feed, and a restart into the amlx5m
recovery. The settings live in bootconfig.txt on the boot partition (always starting Enigma2:
x5m-autostart), the update is amlx5m-update (the same check and install as the recovery).
"""
import os
import re
import subprocess
import sys
import tempfile

from Components.config import config
from Components.X5MLook import X5MScreen, pluginIcon
from Plugins.Plugin import PluginDescriptor
from Screens.MessageBox import MessageBox
from Screens.Standby import TryQuitMainloop

sys.path.insert(0, "/usr/lib/amlx5m")

BOOT = "/dev/block/by-name/bootoptions"
TIMEOUTS = (0, 3, 5, 10, 20, 30)
AUTOSTART = "/usr/sbin/x5m-autostart"

AR = {
	"X5M Boot": "إقلاع X5M",
	"amlx5m boot system: version, update, boot menu": "نظام إقلاع amlx5m: الإصدار والتحديث وقائمة الإقلاع",
	"Look for an update": "البحث عن تحديث",
	"In the X5M feed": "من فيد X5M",
	"Update to {v}": "التحديث إلى {v}",
	"The current version stays as the fallback": "الإصدار الحالي يبقى احتياطيًا",
	"Always start Enigma2": "تشغيل الجهاز دائمًا على Enigma2",
	"USB flash or SD card, also after a power cut": "من فلاشة USB أو بطاقة SD، وبعد انقطاع الكهرباء",
	"on": "مفعّل", "off": "متوقف", "not available": "غير متاح",
	"Boot menu": "قائمة الإقلاع",
	"How long it waits before the system starts": "مدة الانتظار قبل تشغيل النظام",
	"{s} seconds": "{s} ثانية",
	"hidden": "مخفية",
	"Boot menu language": "لغة قائمة الإقلاع",
	"Of the menu and the recovery": "للقائمة والريكفري",
	"English": "الإنجليزية", "Arabic": "العربية",
	"Restart into the recovery": "إعادة التشغيل إلى الريكفري",
	"Repair, slots, remote control, images": "إصلاح، أنظمة، ريموت، نسخ",
	"Looking in the X5M feed…": "البحث في فيد X5M…",
	"amlx5m {v} is the newest.": "amlx5m {v} هو الأحدث.",
	"amlx5m {v} is available.": "amlx5m {v} متوفر.",
	"Installing amlx5m {v}… do not switch the box off.": "تثبيت amlx5m {v}… لا تطفئ الجهاز.",
	"amlx5m {v} is installed. Restart now?": "تم تثبيت amlx5m {v}. إعادة التشغيل الآن؟",
	"The feed cannot be read: {e}": "تعذّر قراءة الفيد: {e}",
	"Not installed: {e}": "لم يتم التثبيت: {e}",
	"Install amlx5m {v}? The current version stays as the fallback.": "تثبيت amlx5m {v}؟ الإصدار الحالي يبقى احتياطيًا.",
	"Restart into the amlx5m recovery?": "إعادة التشغيل إلى ريكفري amlx5m؟",
	"No amlx5m boot partition found.": "لم يتم العثور على قسم إقلاع amlx5m.",
	"Saving…": "جارٍ الحفظ…",
	"Not saved: {e}": "لم يتم الحفظ: {e}",
	"Save with green.": "احفظ بالزر الأخضر.",
	"Green saves it in the start settings of the internal memory. Android and its data are not touched, a copy of the settings is kept.":
		"الأخضر يحفظه في إعدادات الإقلاع بالذاكرة الداخلية. أندرويد وبياناته ما تتغير، وتُحفظ نسخة من الإعدادات.",
	"Green saves it: the box then starts Android at power-on again.": "الأخضر يحفظه، وبعدها يرجع الجهاز يشغّل أندرويد مع الكهرباء.",
	"The box now always starts Enigma2 from the USB flash or SD card.": "الجهاز يشتغل الآن دائمًا على Enigma2 من فلاشة USB أو بطاقة SD.",
	"The box starts Android at power-on again.": "الجهاز يرجع لتشغيل أندرويد مع الكهرباء.",
}


def _(text, **values):
	if config.osd.language.value.startswith("ar"):
		text = AR.get(text, text)
	return text.format(**values) if values else text


def fetch(url, limit=64 * 1024, progress=None, timeout=20):
	import ssl
	import urllib.request
	request = urllib.request.Request(url, headers={"User-Agent": "X5MBoot"})
	with urllib.request.urlopen(request, timeout=timeout, context=ssl.create_default_context()) as response:
		return response.read(limit)


class BootPartition:
	"""Reads and writes files of the amlx5m boot partition (mounted only for that)."""

	def run(self, action, writable=False):
		boot = os.path.realpath(BOOT)
		if not os.path.exists(boot):
			raise OSError(_("No amlx5m boot partition found."))
		path = tempfile.mkdtemp(prefix="x5mboot.")
		subprocess.run(["mount", "-t", "vfat", "-o", "rw" if writable else "ro", boot, path], check=True)
		try:
			return action(path)
		finally:
			subprocess.run(["umount", path])
			os.rmdir(path)

	def settings(self):
		def read(root):
			values = {}
			try:
				for line in open(os.path.join(root, "bootconfig.txt")):
					m = re.match(r"\s*(\w+)\s*=\s*(.*?)\s*$", line)
					if m:
						values[m[1]] = m[2]
			except OSError:
				pass
			return values
		return self.run(read)

	def store(self, values):
		def write(root):
			path = os.path.join(root, "bootconfig.txt")
			try:
				lines = open(path).read().splitlines()
			except OSError:
				lines = ["# Boot menu of the amlx5m boot system. timeout=0 starts the default slot without menu."]
			for key, value in values.items():
				lines = [x for x in lines if not re.match(rf"\s*{key}\s*=", x)] + [f"{key}={value}"]
			with open(path + ".new", "w") as f:
				f.write("\n".join(lines) + "\n")
			os.replace(path + ".new", path)
		self.run(write, writable=True)

	def startRecovery(self):
		"""The next start opens the recovery (STARTUP = STARTUP_RECOVERY); the boot menu puts
		the last slot back as STARTUP when it opens the recovery."""
		def write(root):
			record = open(os.path.join(root, "STARTUP_RECOVERY")).read()
			with open(os.path.join(root, "STARTUP.new"), "w") as f:
				f.write(record)
			os.replace(os.path.join(root, "STARTUP.new"), os.path.join(root, "STARTUP"))
		self.run(write, writable=True)


def autostart(action):
	"""x5m-autostart: "on", "off" (or "" for status and check on a box it does not know)."""
	result = subprocess.run([AUTOSTART, action], capture_output=True, text=True, timeout=60)
	if result.returncode:
		raise OSError((result.stderr or result.stdout).strip().splitlines()[-1])
	return result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ""


def autostartState():
	"""True or False, None when this box's U-Boot is not one it can be set on."""
	try:
		if autostart("status") == "on":
			return True
		autostart("check")
		return False
	except (OSError, subprocess.SubprocessError):
		return None


class X5MBoot(X5MScreen):
	ICON = "boot"

	def __init__(self, session):
		self.boot = BootPartition()
		self.feed = None
		self.version = "?"
		self.busy = False
		self.stored = {"autostart": None, "timeout": 20, "language": "en"}	# as it is on the box
		self.wanted = dict(self.stored)	# as it is on the screen
		X5MScreen.__init__(self, session, _("X5M Boot"), "amlx5m")
		self.skinName = "X5MBootX5M"
		self.onLayoutFinish.append(self.read)

	# -- state

	def installed(self):
		from amlx5m import update
		try:
			return self.boot.run(update.installed)[0] or "?"
		except Exception:
			return "?"

	def read(self):
		try:
			settings = self.boot.settings()
		except Exception as error:
			self["status"].setText(str(error))
			settings = {}
		self.version = self.installed()
		self["subtitle"].setText(f"amlx5m {self.version}")
		self.stored = {"autostart": autostartState(), "timeout": int(settings.get("timeout", "20") or 0), "language": settings.get("language", "en")}
		self.wanted = dict(self.stored)
		self.refresh()

	def rows(self):
		always, timeout, language = (self.wanted[key] for key in ("autostart", "timeout", "language"))
		new = self.feed and self.feed["version"]
		return [
			("autostart", "autostart", _("Always start Enigma2"), _("USB flash or SD card, also after a power cut"),
			 _("not available") if always is None else _("on") if always else _("off"), "" if always is None else "choice"),
			("timeout", "timer", _("Boot menu"), _("How long it waits before the system starts"),
			 _("{s} seconds", s=timeout) if timeout else _("hidden"), "choice"),
			("language", "language", _("Boot menu language"), _("Of the menu and the recovery"),
			 _("Arabic") if language == "ar" else _("English"), "choice"),
			("update", "update", _("Update to {v}", v=new) if new else _("Look for an update"),
			 _("The current version stays as the fallback") if new else _("In the X5M feed"), new or self.version, "start"),
			("recovery", "recovery", _("Restart into the recovery"), _("Repair, slots, remote control, images"), "", "start"),
		]

	# -- the values

	def step(self, code, direction):
		wanted = self.wanted
		if self.busy:
			return False
		if code == "autostart" and wanted[code] is not None:
			wanted[code] = not wanted[code]
		elif code == "timeout":
			choices = sorted({*TIMEOUTS, self.stored[code]})
			wanted[code] = choices[(choices.index(wanted[code]) + direction) % len(choices)]
		elif code == "language":
			wanted[code] = "en" if wanted[code] == "ar" else "ar"
		else:
			return False
		if wanted["autostart"] != self.stored["autostart"]:
			text = _("Green saves it in the start settings of the internal memory. Android and its data are not touched, a copy of the settings is kept.") if wanted["autostart"] else _("Green saves it: the box then starts Android at power-on again.")
		else:
			text = _("Save with green.") if self.changed() else ""
		self["status"].setText(text)
		return True

	def changed(self):
		return self.wanted != self.stored

	def store(self):
		if self.busy:
			return
		if not self.changed():
			self.close()
			return
		self.busy = True
		self["status"].setText(_("Saving…"))
		self.work(self.write, self.written, self.notWritten, dict(self.stored), dict(self.wanted))

	def write(self, stored, wanted):
		values = {key: wanted[key] for key in ("timeout", "language") if wanted[key] != stored[key]}
		if values:
			self.boot.store(values)
		if wanted["autostart"] != stored["autostart"]:
			autostart("on" if wanted["autostart"] else "off")
		return wanted

	def written(self, wanted):
		told = wanted["autostart"] != self.stored["autostart"]
		self.busy = False
		self.stored = wanted
		if not told:
			self.close()
			return
		text = _("The box now always starts Enigma2 from the USB flash or SD card.") if wanted["autostart"] else _("The box starts Android at power-on again.")
		self.session.openWithCallback(lambda *answer: self.close(), MessageBox, text, MessageBox.TYPE_INFO, timeout=8)

	def notWritten(self, error):
		self.busy = False
		self.read()	# what is on the box now
		self.failed(error, "Not saved: {e}")

	def leave(self):
		if not self.busy:	# saving or installing: it ends first
			X5MScreen.leave(self)

	def ask(self):
		if not self.busy:
			X5MScreen.ask(self)

	# -- update and recovery

	def begin(self, code):
		if self.busy:
			return True
		if code == "update":
			self.lookForUpdate()
		elif code == "recovery":
			self.session.openWithCallback(self.recoveryAnswer, MessageBox, _("Restart into the amlx5m recovery?"), MessageBox.TYPE_YESNO)
		else:
			return False
		return True

	def recoveryAnswer(self, yes):
		if yes:
			try:
				self.boot.startRecovery()
			except Exception as error:
				self["status"].setText(str(error))
				return
			self.session.open(TryQuitMainloop, 2)

	def lookForUpdate(self):
		from amlx5m import update
		if self.feed and update.versionKey(self.feed["version"]) > update.versionKey(self.version):
			self.session.openWithCallback(self.installAnswer, MessageBox,
			                              _("Install amlx5m {v}? The current version stays as the fallback.", v=self.feed["version"]),
			                              MessageBox.TYPE_YESNO)
			return
		self["status"].setText(_("Looking in the X5M feed…"))
		self.work(self.readFeed, self.feedRead, lambda error: self.failed(error, "The feed cannot be read: {e}"))

	def readFeed(self):
		from amlx5m import update
		return update.feedInfo(fetch)

	def feedRead(self, info):
		from amlx5m import update
		if update.versionKey(info["version"]) <= update.versionKey(self.version):
			self.feed = None
			self["status"].setText(_("amlx5m {v} is the newest.", v=self.version))
		else:
			self.feed = info
			notes = info.get("notes") or {}
			note = notes.get("ar" if config.osd.language.value.startswith("ar") else "en", "") if isinstance(notes, dict) else ""
			self["status"].setText(_("amlx5m {v} is available.", v=info["version"]) + ("\n" + note if note else ""))
		self.refresh()

	def installAnswer(self, yes):
		if not yes:
			return
		self["status"].setText(_("Installing amlx5m {v}… do not switch the box off.", v=self.feed["version"]))
		self.busy = True
		self.work(self.install, self.installDone, self.notInstalled)

	def install(self):
		result = subprocess.run(["/usr/bin/amlx5m-update", "--feed"], capture_output=True, text=True, timeout=600)
		if result.returncode:
			raise OSError((result.stderr or result.stdout).strip().splitlines()[-1])
		return result.stdout

	def notInstalled(self, error):
		self.busy = False
		self.failed(error, "Not installed: {e}")

	def installDone(self, output):
		version = self.feed["version"]
		self.feed = None
		self.busy = False
		self.version = self.installed()
		self["subtitle"].setText(f"amlx5m {self.version}")
		self.refresh()
		self["status"].setText(output.strip().splitlines()[-1] if output.strip() else "")
		self.session.openWithCallback(self.restartAnswer, MessageBox, _("amlx5m {v} is installed. Restart now?", v=version), MessageBox.TYPE_YESNO)

	def restartAnswer(self, yes):
		if yes:
			self.session.open(TryQuitMainloop, 2)

	def failed(self, error, template):
		self["status"].setText(_(template, e=str(error)[:120]))


def main(session, **kwargs):
	session.open(X5MBoot)


def menu(menuid, **kwargs):
	if menuid == "system":
		return [(_("X5M Boot"), main, "x5mboot", 50)]
	return []


def Plugins(**kwargs):
	return [PluginDescriptor(name=_("X5M Boot"), description=_("amlx5m boot system: version, update, boot menu"),
	                         where=PluginDescriptor.WHERE_PLUGINMENU, icon=pluginIcon(), fnc=main),
	        PluginDescriptor(name=_("X5M Boot"), where=PluginDescriptor.WHERE_MENU, fnc=menu)]
