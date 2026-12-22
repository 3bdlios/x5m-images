# SPDX-License-Identifier: GPL-3.0-only
# X5M. Copyright 2026 FARES3NZI.
"""X5M Front Display: the channel name, or the time, on the front display that x5m_display
drives (/dev/dbox/lcd0). Names longer than the display scroll once; in standby the time,
dimmed. Names without Latin letters (Arabic) show the channel number instead.
"""
import os
import re
import time

from enigma import eTimer, iPlayableService
from Components.ActionMap import ActionMap
from Components.config import ConfigSelection, ConfigSubsection, ConfigSelectionNumber, config, getConfigListEntry
from Components.ConfigList import ConfigListScreen
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
import Screens.Standby

LCD = "/dev/x5m-display"	# x5m_display: what is written here stays, Enigma2's own clock waits
BRIGHTNESS = "/proc/stb/lcd/oled_brightness"
POSITIONS = "/sys/module/x5m_display/parameters/chip"	# set when the box's Android named the display

AR = {
	"X5M Front Display": "شاشة X5M الأمامية",
	"Channel name, time in standby": "اسم القناة، والوقت في الاستعداد",
	"Show": "العرض",
	"Channel name": "اسم القناة",
	"Time": "الوقت",
	"Channel name, then the time": "اسم القناة ثم الوقت",
	"Brightness": "السطوع",
	"Brightness in standby": "السطوع في الاستعداد",
	"Scroll long names": "تمرير الأسماء الطويلة",
	"Yes": "نعم", "No": "لا",
	"Save": "حفظ", "Cancel": "إلغاء",
}


def _(text):
	return AR.get(text, text) if config.osd.language.value.startswith("ar") else text


config.plugins.x5mfrontdisplay = ConfigSubsection()
config.plugins.x5mfrontdisplay.mode = ConfigSelection(default="name", choices=[("name", _("Channel name")), ("time", _("Time")), ("name_time", _("Channel name, then the time"))])
config.plugins.x5mfrontdisplay.brightness = ConfigSelectionNumber(1, 8, 1, default=8)
config.plugins.x5mfrontdisplay.standby = ConfigSelectionNumber(0, 8, 1, default=2)
config.plugins.x5mfrontdisplay.scroll = ConfigSelection(default="yes", choices=[("yes", _("Yes")), ("no", _("No"))])


def positions():
	try:
		return 8 if open(POSITIONS).read().strip() == "aip1944" else 4
	except OSError:
		return 4


def write(path, text):
	try:
		with open(path, "w") as f:
			f.write(text)
	except OSError:
		pass


def displayName(name):
	"""Latin letters, digits and spaces of a channel name, upper case; "" when none."""
	name = re.sub(r"[\x80-\x9f]", "", name or "")	# Enigma2's emphasis marks
	name = re.sub(r"[^A-Za-z0-9 +\-]", " ", name)
	name = re.sub(r" +", " ", name).strip().upper()
	return name if re.search(r"[A-Z0-9]", name) else ""


class FrontDisplay:
	def __init__(self, session):
		self.session = session
		self.width = positions()
		self.text = ""
		self.offset = 0
		self.scroller = eTimer()
		self.scroller.callback.append(self.scroll)
		self.clock = eTimer()
		self.clock.callback.append(self.showTime)
		self.back = eTimer()
		self.back.callback.append(self.showTime)
		session.nav.event.append(self.event)
		config.misc.standbyCounter.addNotifier(self.standby, initial_call=False)
		for item in (config.plugins.x5mfrontdisplay.mode, config.plugins.x5mfrontdisplay.brightness):
			item.addNotifier(self.changed, initial_call=False)
		self.brightness()
		self.changed()

	# -- what to show

	def changed(self, *args):
		self.brightness()
		if Screens.Standby.inStandby:
			self.showTime()
		else:
			self.showService()

	def event(self, what):
		if what in (iPlayableService.evStart, iPlayableService.evUpdatedInfo) and not Screens.Standby.inStandby:
			self.showService()

	def showService(self):
		mode = config.plugins.x5mfrontdisplay.mode.value
		if mode == "time":
			self.showTime()
			return
		name = ""
		ref = self.session.nav.getCurrentlyPlayingServiceReference()
		service = self.session.nav.getCurrentService()
		if service and service.info():
			name = displayName(service.info().getName())
		if not name and ref:
			number = ref.getChannelNum() if hasattr(ref, "getChannelNum") else 0
			name = str(number) if number else ""
		if not name:
			self.showTime()
			return
		self.clock.stop()
		self.back.stop()
		self.show(name)
		if mode == "name_time":
			self.back.start(5000 + 350 * max(0, len(name) - self.width), True)

	def showTime(self):
		self.scroller.stop()
		self.write(time.strftime("%H:%M"))
		self.clock.start((60 - time.localtime().tm_sec) * 1000 + 50, True)	# at the next minute

	def show(self, text):
		self.text = text
		self.offset = 0
		self.scroller.stop()
		self.write(text)
		if len(text) > self.width and config.plugins.x5mfrontdisplay.scroll.value == "yes":
			self.scroller.start(1200, True)	# a moment on the start, then along

	def scroll(self):
		self.offset += 1
		if self.offset > len(self.text) - self.width:
			self.write(self.text)	# back to the start, once
			return
		self.write(self.text[self.offset:])
		self.scroller.start(350, True)

	def write(self, text):
		write(LCD, text)

	# -- standby

	def brightness(self):
		level = config.plugins.x5mfrontdisplay.standby.value if Screens.Standby.inStandby else config.plugins.x5mfrontdisplay.brightness.value
		write(BRIGHTNESS, str(int(level) * 255 // 8))

	def standby(self, counter):
		self.brightness()
		self.back.stop()
		self.showTime()
		Screens.Standby.inStandby.onClose.append(self.awake)

	def awake(self):
		self.brightness()
		self.showService()


class FrontDisplaySetup(ConfigListScreen, Screen):
	skin = """
	<screen name="X5MFrontDisplaySetup" position="center,center" size="900,330" title="X5M Front Display">
		<widget name="config" position="20,20" size="860,240" itemHeight="50" font="Regular;28" scrollbarMode="showOnDemand" />
		<widget source="key_red" render="Label" position="20,275" size="250,40" font="Regular;26" foregroundColor="#ff6464" />
		<widget source="key_green" render="Label" position="290,275" size="250,40" font="Regular;26" foregroundColor="#64ff64" />
	</screen>"""

	def __init__(self, session):
		Screen.__init__(self, session)
		from Components.Sources.StaticText import StaticText
		self.setTitle(_("X5M Front Display"))
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("Save"))
		c = config.plugins.x5mfrontdisplay
		ConfigListScreen.__init__(self, [
			getConfigListEntry(_("Show"), c.mode),
			getConfigListEntry(_("Brightness"), c.brightness),
			getConfigListEntry(_("Brightness in standby"), c.standby),
			getConfigListEntry(_("Scroll long names"), c.scroll),
		], session=session)
		self["actions"] = ActionMap(["SetupActions", "ColorActions"], {
			"ok": self.keySave, "save": self.keySave, "green": self.keySave,
			"cancel": self.keyCancel, "red": self.keyCancel}, -2)


display = None


def sessionstart(reason, session=None, **kwargs):
	global display
	if reason == 0 and session and display is None and os.path.exists(LCD):
		display = FrontDisplay(session)


def setup(session, **kwargs):
	session.open(FrontDisplaySetup)


def menu(menuid, **kwargs):
	if menuid == "system" and os.path.exists(LCD):
		return [(_("X5M Front Display"), setup, "x5mfrontdisplay", 51)]
	return []


def Plugins(**kwargs):
	return [PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART, fnc=sessionstart),
	        PluginDescriptor(name=_("X5M Front Display"), description=_("Channel name, time in standby"),
	                         where=PluginDescriptor.WHERE_PLUGINMENU, icon="plugin.png", fnc=setup),
	        PluginDescriptor(name=_("X5M Front Display"), where=PluginDescriptor.WHERE_MENU, fnc=menu)]
