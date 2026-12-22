# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""X5M Boot: the amlx5m boot system from Enigma2 (Menu > Setup > System, and the plugins).

Version and update from the X5M feed, the boot menu (shown for some seconds or hidden), its
language, and a restart into the amlx5m recovery. The settings live in bootconfig.txt on the
boot partition, the update is amlx5m-update (the same check and install as the recovery).
"""
import os
import re
import subprocess
import sys
import tempfile

from Components.ActionMap import ActionMap
from Components.config import config
from Components.Label import Label
from Components.MenuList import MenuList
from Plugins.Plugin import PluginDescriptor
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Screens.Standby import TryQuitMainloop
from twisted.internet.threads import deferToThread

sys.path.insert(0, "/usr/lib/amlx5m")

BOOT = "/dev/block/by-name/bootoptions"
TIMEOUTS = (0, 3, 5, 10, 20, 30)

AR = {
	"X5M Boot": "إقلاع X5M",
	"amlx5m boot system: version, update, boot menu": "نظام إقلاع amlx5m: الإصدار والتحديث وقائمة الإقلاع",
	"Installed version": "الإصدار المثبت",
	"Look for an update": "البحث عن تحديث",
	"Update to {v}": "التحديث إلى {v}",
	"Boot menu": "قائمة الإقلاع",
	"shown for {s} s": "ظاهرة {s} ث",
	"hidden": "مخفية",
	"Boot menu language": "لغة قائمة الإقلاع",
	"English": "الإنجليزية", "Arabic": "العربية",
	"Restart into the recovery": "إعادة التشغيل إلى الريكفري",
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
	"OK: change or start": "OK: تغيير أو تنفيذ",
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

	def set(self, key, value):
		def write(root):
			path = os.path.join(root, "bootconfig.txt")
			try:
				lines = open(path).read().splitlines()
			except OSError:
				lines = ["# Boot menu of the amlx5m boot system. timeout=0 starts the default slot without menu."]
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


class X5MBoot(Screen):
	skin = """
	<screen name="X5MBoot" position="center,center" size="1200,640" title="X5M Boot">
		<widget name="list" position="30,30" size="1140,420" itemHeight="60" font="Regular;30" scrollbarMode="showOnDemand" />
		<eLabel position="30,470" size="1140,2" backgroundColor="#2bb3bf" />
		<widget name="status" position="30,490" size="1140,90" font="Regular;26" foregroundColor="#c9d2da" />
		<widget name="hint" position="30,590" size="1140,36" font="Regular;22" foregroundColor="#8796a3" />
	</screen>"""

	def __init__(self, session):
		Screen.__init__(self, session)
		self.setTitle(_("X5M Boot"))
		self.boot = BootPartition()
		self.feed = None
		self["list"] = MenuList([])
		self["status"] = Label("")
		self["hint"] = Label(_("OK: change or start"))
		self["actions"] = ActionMap(["OkCancelActions"], {"ok": self.ok, "cancel": self.close}, -1)
		self.onLayoutFinish.append(self.refresh)

	# -- state

	def installed(self):
		from amlx5m import update
		try:
			return self.boot.run(update.installed)[0] or "?"
		except Exception:
			return "?"

	def refresh(self):
		try:
			settings = self.boot.settings()
		except Exception as error:
			self["status"].setText(str(error))
			settings = {}
		timeout = int(settings.get("timeout", "20") or 0)
		language = settings.get("language", "en")
		self.version = self.installed()
		update = _("Update to {v}", v=self.feed["version"]) if self.feed else _("Look for an update")
		self.entries = [
			("version", f"{_('Installed version')}:  amlx5m {self.version}"),
			("update", update),
			("timeout", f"{_('Boot menu')}:  {_('shown for {s} s', s=timeout) if timeout else _('hidden')}"),
			("language", f"{_('Boot menu language')}:  {_('Arabic') if language == 'ar' else _('English')}"),
			("recovery", _("Restart into the recovery")),
		]
		self.timeout, self.language = timeout, language
		self["list"].setList([label for code, label in self.entries])

	# -- actions

	def ok(self):
		code = self.entries[self["list"].getSelectedIndex()][0]
		try:
			if code == "timeout":
				nxt = TIMEOUTS[(TIMEOUTS.index(self.timeout) + 1) % len(TIMEOUTS)] if self.timeout in TIMEOUTS else 20
				self.boot.set("timeout", nxt)
				self.refresh()
			elif code == "language":
				self.boot.set("language", "en" if self.language == "ar" else "ar")
				self.refresh()
			elif code == "update":
				self.update()
			elif code == "recovery":
				self.session.openWithCallback(self.recoveryAnswer, MessageBox, _("Restart into the amlx5m recovery?"), MessageBox.TYPE_YESNO)
		except Exception as error:
			self["status"].setText(str(error))

	def recoveryAnswer(self, yes):
		if yes:
			self.boot.startRecovery()
			self.session.open(TryQuitMainloop, 2)

	def update(self):
		from amlx5m import update
		if self.feed and update.versionKey(self.feed["version"]) > update.versionKey(self.version):
			self.session.openWithCallback(self.installAnswer, MessageBox,
			                              _("Install amlx5m {v}? The current version stays as the fallback.", v=self.feed["version"]),
			                              MessageBox.TYPE_YESNO)
			return
		self["status"].setText(_("Looking in the X5M feed…"))
		deferToThread(self.readFeed).addCallbacks(self.feedRead, self.failed, errbackArgs=("The feed cannot be read: {e}",))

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
		deferToThread(self.install).addCallbacks(self.installed_, self.failed, errbackArgs=("Not installed: {e}",))

	def install(self):
		result = subprocess.run(["/usr/bin/amlx5m-update", "--feed"], capture_output=True, text=True, timeout=600)
		if result.returncode:
			raise OSError((result.stderr or result.stdout).strip().splitlines()[-1])
		return result.stdout

	def installed_(self, output):
		version = self.feed["version"]
		self.feed = None
		self.refresh()
		self["status"].setText(output.strip().splitlines()[-1] if output.strip() else "")
		self.session.openWithCallback(self.restartAnswer, MessageBox, _("amlx5m {v} is installed. Restart now?", v=version), MessageBox.TYPE_YESNO)

	def restartAnswer(self, yes):
		if yes:
			self.session.open(TryQuitMainloop, 2)

	def failed(self, failure, template):
		self["status"].setText(_(template, e=str(failure.value)[:120]))


def main(session, **kwargs):
	session.open(X5MBoot)


def menu(menuid, **kwargs):
	if menuid == "system":
		return [(_("X5M Boot"), main, "x5mboot", 50)]
	return []


def Plugins(**kwargs):
	return [PluginDescriptor(name=_("X5M Boot"), description=_("amlx5m boot system: version, update, boot menu"),
	                         where=PluginDescriptor.WHERE_PLUGINMENU, icon="plugin.png", fnc=main),
	        PluginDescriptor(name=_("X5M Boot"), where=PluginDescriptor.WHERE_MENU, fnc=menu)]
