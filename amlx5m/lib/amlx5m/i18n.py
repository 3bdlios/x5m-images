# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Languages of the amlx5m screens: English (the texts in the code) and Arabic."""
from . import arabic

LANGUAGES = (("en", "English"), ("ar", "العربية"))

AR = {
	# boot menu
	"Choose a system": "اختر النظام",
	"boot system": "نظام الإقلاع",
	"slot 1 starts by itself": "النظام 1 يبدأ تلقائيًا",
	"starts by itself": "يبدأ تلقائيًا",
	"SLOT": "نظام",
	"DEFAULT": "افتراضي",
	"Empty": "فارغ",
	"Install a system": "ثبّت نظامًا",
	"from the recovery": "من الريكفري",
	"Android": "أندرويد",
	"Recovery": "الريكفري",
	"Teach the remote": "تعليم الريموت",
	"Teach the remote control": "تعليم الريموت",
	"Starting {name} in {s} s": "تشغيل {name} خلال {s} ث",
	"any key stops the countdown": "أي زر يوقف العد",
	"the default system": "النظام الافتراضي",
	"No remote control is taught yet: press any key on your remote to teach it.":
		"لا يوجد ريموت معرّف: اضغط أي زر في الريموت لتعليمه.",
	"choose": "اختيار", "start": "تشغيل", "more": "المزيد", "recovery": "الريكفري",
	"select": "تحديد", "systems": "الأنظمة", "section": "القسم", "back": "رجوع",
	"teach the remote": "تعليم الريموت", "works too": "يعمل أيضًا",
	"any key": "أي زر", "USB keyboard": "كيبورد USB",
	# recovery sections
	"Systems": "الأنظمة", "Boot": "الإقلاع", "Remote control": "الريموت", "Network": "الشبكة",
	"Device": "الجهاز", "Advanced": "متقدم", "Power": "الطاقة",
	"Emergency recovery": "ريكفري الطوارئ",
	"Enigma2 did not start 3 times in a row": "فشل تشغيل Enigma2 ثلاث مرات متتالية",
	# recovery items
	"Default system": "النظام الافتراضي",
	"Boot menu": "قائمة الإقلاع",
	"Start Enigma2 at every power-on": "تشغيل Enigma2 دائمًا عند التشغيل",
	"Start the boot menu once more": "إظهار قائمة الإقلاع مرة أخرى",
	"Emergency recovery key": "زر ريكفري الطوارئ",
	"Shown  ·  10 s": "ظاهرة  ·  10 ث",
	"Off": "متوقف", "On": "يعمل",
	"MENU at the logo": "MENU عند الشعار",
	"Slot 1  ·  openATV": "النظام 1  ·  openATV",
	"Slot 1": "النظام 1", "Slot 2": "النظام 2", "Slot 3": "النظام 3", "Slot 4": "النظام 4",
	"empty": "فارغ",
	"Install a system from the USB stick": "تثبيت نظام من الفلاش",
	"Download a system": "تحميل نظام",
	"X5M feed": "فيد X5M",
	"Ethernet": "إيثرنت", "Wi-Fi": "واي فاي",
	"Connected  ·  192.168.8.10": "متصل  ·  192.168.8.10",
	"Wi-Fi network": "شبكة الواي فاي", "choose…": "اختر…",
	"Address": "العنوان", "Automatic (DHCP)": "تلقائي (DHCP)",
	"Test the connection": "اختبار الاتصال",
	"Start slot 1 again": "تشغيل النظام 1 مرة أخرى",
	"Start slot 1 in safe mode": "تشغيل النظام 1 بالوضع الآمن",
	"no plugins": "بدون بلجنات",
	"Start Android": "تشغيل أندرويد",
	"Reinstall slot 1": "إعادة تثبيت النظام 1",
	"keeps settings": "يحفظ الإعدادات",
	"Show what went wrong": "عرض سبب المشكلة",
	"boot log": "سجل الإقلاع",
	"Language": "اللغة",
	"Recovery Manager of slot {n}": "Recovery Manager للنظام {n}",
	"Starts the slot with openATV's Recovery Manager instead of Enigma2, once: online images, backups and flashing.":
		"تشغيل النظام مرة واحدة مع Recovery Manager من openATV بدل Enigma2: تحميل الصور والنسخ الاحتياطي والفلاش.",
	"amlx5m version": "إصدار amlx5m", "Update the boot system": "تحديث نظام الإقلاع", "Installed {v}": "المثبت {v}",
	"OK: look for a newer amlx5m in the X5M feed (needs the network) and install it. The current one stays as the fallback.":
		"OK: البحث عن إصدار أحدث من amlx5m في فيد X5M (يحتاج الشبكة) وتثبيته. الإصدار الحالي يبقى احتياطيًا.",
	"No network": "لا توجد شبكة", "Connect the box with a cable (Network section).": "صِل الجهاز بكابل (قسم الشبكة).",
	"Looking in the X5M feed…": "البحث في فيد X5M…", "The feed cannot be read": "تعذّر قراءة الفيد",
	"amlx5m {v} is the newest": "amlx5m {v} هو الأحدث", "Install amlx5m {v}?": "تثبيت amlx5m {v}؟",
	"OK: yes    EXIT: no": "OK: نعم    EXIT: لا", "Downloading {p} %": "التحميل {p} %", "amlx5m {v}": "amlx5m {v}",
	"Installing…": "جارٍ التثبيت…", "Do not switch the box off.": "لا تطفئ الجهاز.", "Not installed": "لم يتم التثبيت",
	"The boot system was not changed.": "نظام الإقلاع لم يتغير.", "amlx5m {v} installed": "تم تثبيت amlx5m {v}",
	"Restart now to use it?": "إعادة التشغيل الآن لاستخدامه؟",
	"Connected  ·  {ip}": "متصل  ·  {ip}", "Cable connected": "الكابل موصول", "No cable": "لا يوجد كابل",
	"not found": "غير موجود", "Soon": "قريبًا", "Connecting…": "جارٍ الاتصال…", "Ethernet ({iface})": "إيثرنت ({iface})",
	"No address": "لم يتم الحصول على عنوان", "Check the cable and the router.": "تحقق من الكابل والراوتر.",
	"OK: ask the router for an address (DHCP).": "OK: طلب عنوان من الراوتر (DHCP).",
	"Wi-Fi in the recovery comes with the next version of amlx5m.": "الواي فاي في الريكفري يأتي في الإصدار القادم من amlx5m.",
	"Slot {n}": "النظام {n}", "Hidden": "مخفية", "Shown  ·  {s} s": "ظاهرة  ·  {s} ث",
	"Android model": "موديل أندرويد", "Kernel": "النواة", "Display": "الشاشة", "Boot medium": "وسيط الإقلاع",
	"Copy the video firmware from Android again": "نسخ ملفات الفيديو من أندرويد من جديد",
	"Write the diagnostics to the boot partition": "كتابة ملف التشخيص في قسم الإقلاع",
	"Restart": "إعادة التشغيل", "Power off": "إطفاء", "Diagnostics": "التشخيص",
	"Forget the taught remote control": "نسيان الريموت المعرّف",
	"Asked for by the file amlx5m/recovery": "مطلوب بملف amlx5m/recovery",
	"OK: start it once. RIGHT: make it the default.": "OK: تشغيله مرة واحدة. اليمين: جعله الافتراضي.",
	"Empty slot.": "نظام فارغ.",
	"OK: the next system with an image becomes the default.": "OK: النظام التالي المثبت يصبح الافتراضي.",
	"MENU, OK or Esc right after the logo opens the recovery. It also opens by itself when Enigma2 failed to start 3 times.":
		"زر MENU أو OK أو Esc بعد الشعار مباشرة يفتح الريكفري. ويفتح تلقائيًا إذا فشل تشغيل Enigma2 ثلاث مرات.",
	"Teach any infrared remote, key by key.": "تعليم أي ريموت بالأشعة تحت الحمراء، زرًا زرًا.",
	"OK: switch between English and Arabic.": "OK: التبديل بين الإنجليزية والعربية.",
	"The video decoder of this SoC runs only with the signed firmware of the box's own Android. It is copied once per box, read only.":
		"فك الفيديو في هذا المعالج يعمل فقط بملفات موقعة من أندرويد نفس الجهاز. تُنسخ مرة واحدة لكل جهاز للقراءة فقط.",
	"amlx5m/diag-menu.txt on the boot partition, for support.": "الملف amlx5m/diag-menu.txt في قسم الإقلاع، للدعم الفني.",
	# teaching the remote and messages
	"Key {n} of {total}": "الزر {n} من {total}",
	"Press {label}.   Skipped in {s} s": "اضغط {label}.   يُتخطى خلال {s} ث",
	"Point the remote at the box and press each key once.": "وجّه الريموت للجهاز واضغط كل زر مرة واحدة.",
	"{label}: skipped": "{label}: تم التخطي",
	"{label}: skipped with OK": "{label}: تخطي بزر OK",
	"{label} taught ({proto} 0x{scan})": "تم تعليم {label} ({proto} 0x{scan})",
	"Press EXIT again to finish, or press {label}.": "اضغط EXIT مرة أخرى للإنهاء، أو اضغط {label}.",
	"That key is already {key}. Press {label}.": "هذا الزر مسجل مسبقًا كـ {key}. اضغط {label}.",
	"Back to {label}: press it again.": "رجوع إلى {label}: اضغطه مرة أخرى.",
	"LEFT kept": "تم حفظ زر اليسار",
	"Taught {taught}, skipped {skipped}": "تم تعليم {taught}، وتخطي {skipped}",
	"OK skips this key.  EXIT twice finishes.": "OK يتخطى الزر.  EXIT مرتين للإنهاء.",
	"No press for {wait} s skips a key.  {skips} skipped keys in a row finish.": "عدم الضغط {wait} ث يتخطى الزر.  {skips} أزرار متخطاة متتالية تنهي التعليم.",
	"  LEFT: back one key.": "  اليسار: رجوع زر واحد.",
	"{taught} keys taught, {skipped} skipped ({how}).": "تم تعليم {taught} زرًا، وتخطي {skipped} ({how}).",
	"EXIT twice": "EXIT مرتين", "end of the list": "نهاية القائمة",
	"{n} skipped keys in a row": "{n} أزرار متخطاة متتالية",
	"Missing: {keys}. Menus need them: teach again.": "ناقص: {keys}. القوائم تحتاجها: أعد التعليم.",
	"The boot menu, the recovery and Enigma2 use this remote from now on.": "قائمة الإقلاع والريكفري وEnigma2 تستخدم هذا الريموت من الآن.",
	"Remote control saved": "تم حفظ الريموت", "Nothing taught": "لم يتم تعليم شيء",
	"No key was received": "لم يصل أي زر", "Result": "النتيجة",
	"Starting": "جارٍ التشغيل",
	"First start on this box: copying the video firmware from Android (once).": "أول تشغيل على هذا الجهاز: نسخ ملفات الفيديو من أندرويد (مرة واحدة فقط).", "Preparing the video firmware…": "تجهيز ملفات الفيديو…",
	"Checking the data partition…": "فحص قسم البيانات…",
	"The last shutdown left it open: ext4 repairs its journal first.": "آخر إيقاف تركه مفتوحًا: يتم إصلاحه أولًا.",
	"Forgotten": "تم النسيان", "The next start asks for a remote control again.": "الإقلاع القادم يطلب تعليم الريموت من جديد.",
	"No IR receiver": "لا يوجد مستقبل ريموت", "This box has no infrared receiver the kernel knows.": "لا يوجد مستقبل أشعة تحت حمراء معروف لهذا الجهاز.",
	"Video firmware": "ملفات الفيديو", "Copying from Android…": "النسخ من أندرويد…", "The eMMC is only read.": "الذاكرة الداخلية للقراءة فقط.",
	"Done": "تم", "Not copied": "لم يتم النسخ", "See amlx5m/diag-menu.txt on the boot partition.": "راجع amlx5m/diag-menu.txt في قسم الإقلاع.",
	# help lines
	"Boot menu: shown for the set time before the default system starts, or hidden: the default system starts at once. The recovery stays reachable with MENU at the logo.":
		"قائمة الإقلاع: تظهر للمدة المحددة ثم يبدأ النظام الافتراضي، أو مخفية فيبدأ مباشرة. الريكفري متاح دائمًا بزر MENU عند الشعار.",
	"Slot 1: openATV 8.0.1 X5M (2026-12-21). OK: start it once, make it the default, or replace it.":
		"النظام 1: openATV 8.0.1 X5M بتاريخ 2026-12-21. زر OK: تشغيله مرة، أو جعله الافتراضي، أو استبداله.",
	"Wi-Fi: the box's own chip (RTL8822CS). OK switches it on and lists the networks around.":
		"الواي فاي: شريحة الجهاز RTL8822CS. زر OK يشغّلها ويعرض الشبكات القريبة.",
	"The last starts of slot 1 stopped before Enigma2 ran. The boot log of each start is kept on the data partition.":
		"توقفت آخر محاولات تشغيل النظام 1 قبل وصول Enigma2. سجل كل إقلاع محفوظ في قسم البيانات.",
}


class Language:
	def __init__(self, code="en"):
		self.code = code if code in dict(LANGUAGES) else "en"

	@property
	def rtl(self):
		return self.code == "ar"

	def raw(self, text):
		"""Translated text in logical order (to be put into another text)."""
		return AR.get(text, text) if self.code == "ar" else text

	def __call__(self, text, **values):
		"""Translated text, ready to draw (visual order for Arabic)."""
		if self.code == "ar":
			text = AR.get(text, text)
		if values:
			text = text.format(**values)
		return arabic.visual(text) if self.rtl else text
