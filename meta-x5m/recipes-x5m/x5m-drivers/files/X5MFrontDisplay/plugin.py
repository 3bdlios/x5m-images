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
from Components.config import ACTIONKEY_LEFT, ACTIONKEY_RIGHT, ConfigSelection, ConfigSubsection, ConfigSelectionNumber, config
from Components.X5MLook import X5MScreen, pluginIcon
from Plugins.Plugin import PluginDescriptor
import Screens.Standby

LCD = "/dev/x5m-display"	# x5m_display: what is written here stays, Enigma2's own clock waits
BRIGHTNESS = "/proc/stb/lcd/oled_brightness"
POSITIONS = "/sys/module/x5m_display/parameters/chip"	# set when the box's Android named the display

AR = {
	"X5M Front Display": "شاشة X5M الأمامية",
	"Channel name, time in standby": "اسم القناة، والوقت في الاستعداد",
	"Show": "العرض",
	"What the display says while a channel runs": "ما يظهر على الشاشة أثناء تشغيل القناة",
	"While the box is in use": "أثناء استخدام الجهاز",
	"In standby; 0 switches it off": "في الاستعداد، و0 يطفئها",
	"Names longer than the display move along once": "الاسم الأطول من الشاشة يتحرك مرة واحدة",
	"Try the display": "تجربة الشاشة",
	"Writes X5M TEST for some seconds": "يكتب X5M TEST عدة ثوانٍ",
	"{n} positions": "{n} خانات",
	"Channel name": "اسم القناة",
	"Time": "الوقت",
	"Name, then time": "الاسم ثم الوقت",
	"Brightness": "السطوع",
	"Brightness in standby": "السطوع في الاستعداد",
	"Scroll long names": "تمرير الأسماء الطويلة",
	"Yes": "نعم", "No": "لا",
}


def _(text):
	return AR.get(text, text) if config.osd.language.value.startswith("ar") else text


config.plugins.x5mfrontdisplay = ConfigSubsection()
config.plugins.x5mfrontdisplay.mode = ConfigSelection(default="name", choices=[("name", _("Channel name")), ("time", _("Time")), ("name_time", _("Name, then time"))])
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
		self.text = self.shown = ""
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
		self.shown = text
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


class FrontDisplaySetup(X5MScreen):
	ICON = "display"

	def __init__(self, session):
		self.POSITIONS = positions()
		c = config.plugins.x5mfrontdisplay
		self.options = {"mode": c.mode, "brightness": c.brightness, "standby": c.standby, "scroll": c.scroll}
		X5MScreen.__init__(self, session, _("X5M Front Display"), _("{n} positions").format(n=self.POSITIONS))
		self.skinName = "FrontDisplaySetupX5M"
		self.refresher = eTimer()
		self.refresher.callback.append(self.showDisplay)
		self.testing = eTimer()
		self.testing.callback.append(self.testDone)
		self.onLayoutFinish.append(self.opened)
		self.onClose.append(self.end)

	def opened(self):
		self.refresh()
		self.showDisplay()
		self.refresher.start(150)

	def end(self):
		self.refresher.stop()
		if self.testing.isActive():
			self.testing.stop()
			self.testDone()

	def showDisplay(self):
		self.showSegments(display.shown if display else "X5M")

	def rows(self):
		c = config.plugins.x5mfrontdisplay
		level = lambda item: "%d / 8" % int(item.value)
		return [
			("mode", "show", _("Show"), _("What the display says while a channel runs"), c.mode.getText(), "choice"),
			("brightness", "sun", _("Brightness"), _("While the box is in use"), level(c.brightness), "choice"),
			("standby", "moon", _("Brightness in standby"), _("In standby; 0 switches it off"), level(c.standby), "choice"),
			("scroll", "scroll", _("Scroll long names"), _("Names longer than the display move along once"), c.scroll.getText(), "choice"),
			("test", "test", _("Try the display"), _("Writes X5M TEST for some seconds"), "", "start"),
		]

	def step(self, code, direction):
		item = self.options.get(code)
		if item:
			item.handleKey(ACTIONKEY_LEFT if direction < 0 else ACTIONKEY_RIGHT)
		return bool(item)

	def begin(self, code):
		if code != "test":
			return False
		if display:
			display.clock.stop()
			display.back.stop()
			display.show("X5M TEST")
			self.testing.start(5000, True)
		return True

	def testDone(self):
		if display:
			display.changed()

	def changed(self):
		return any(item.isChanged() for item in self.options.values())

	def store(self):
		for item in self.options.values():
			item.save()
		self.close()

	def discard(self):
		for item in self.options.values():
			item.cancel()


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
	                         where=PluginDescriptor.WHERE_PLUGINMENU, icon=pluginIcon(), fnc=setup),
	        PluginDescriptor(name=_("X5M Front Display"), where=PluginDescriptor.WHERE_MENU, fnc=menu)]
