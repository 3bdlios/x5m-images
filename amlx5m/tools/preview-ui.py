#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""On the PC: renders the amlx5m screens to PNG files (and the boot menu animation to a GIF).

Usage: preview-ui.py outdir
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
from PIL import Image  # noqa: E402

from amlx5m import gfx, ui  # noqa: E402

root = os.path.join(os.path.dirname(__file__), "..")
out = sys.argv[1]
lang = sys.argv[2] if len(sys.argv) > 2 else "en"
ui.setLanguage(lang)
suffix = "" if lang == "en" else "-" + lang
os.makedirs(out, exist_ok=True)
fonts = gfx.loadFonts(os.path.join(root, "share", "amlx5m-font.bin"))


def image(c):
	return Image.frombuffer("RGBX", (c.width, c.height), bytes(c.pixels), "raw", "BGRX", 0, 1).convert("RGB")


ui.LOGOS = os.path.join(root, "share", "amlx5m-logos.bin")


def entries():
	slots = [(1, "openATV", "openATV 8.0.1  X5M (2026-12-21)"), (2, "OpenBh", "OpenBh 6.0 005 (2026-12-03)"),
	         (3, "OpenViX", "OpenViX 6.7.001 (2026-12-10)")]
	out = [{"label": ui.slotLabel(t, n), "logo": ui.logoKey(d), "counter": ui.T("Slot {n} / {m}", n=n, m=4)}
	       for n, d, t in slots]
	out.append({"label": ui.T("Android"), "logo": "android", "counter": ""})
	out.append({"label": ui.T("Recovery"), "logo": "recovery", "counter": ""})
	return out


boot = {"entries": entries(), "index": 0, "left": 7.4, "total": 10}

c = gfx.Canvas(ui.W, ui.H)
t0 = time.time()
ui.bootMenu(c, fonts, boot)
print(f"boot menu frame: {1000 * (time.time() - t0):.0f} ms on the PC (first, with sprites)")
t0 = time.time()
ui.bootMenu(c, fonts, boot)
print(f"boot menu frame: {1000 * (time.time() - t0):.0f} ms on the PC (cached)")
image(c).save(os.path.join(out, suffix + "1-boot-menu.png"))

ui.bootMenu(c, fonts, dict(boot, index=1, sel=1, left=None))
image(c).save(os.path.join(out, suffix + "2-boot-menu-slot2.png"))

ui.bootMenu(c, fonts, dict(boot, index=4, sel=4, left=None))
image(c).save(os.path.join(out, suffix + "3-boot-menu-recovery.png"))

ui.bootMenu(c, fonts, dict(boot, left=None, hint="No remote control is taught yet: press any key on your remote to teach it."))
image(c).save(os.path.join(out, suffix + "3b-boot-menu-new-remote.png"))

rec = {"section": 1, "focus": "items", "item": 1, "model": "X5M  ·  S905X5M  ·  BM201",
       "items": [("Default system", "Slot 1  ·  openATV", "action"), ("Boot menu", "Shown  ·  10 s", "on"),
                 ("Start Enigma2 at every power-on", "Off", "off"), ("Start the boot menu once more", "", ""),
                 ("Emergency recovery key", "MENU at the logo", "action")],
       "help": "Boot menu: shown for the set time before the default system starts, or hidden: the default system starts at once. The recovery stays reachable with MENU at the logo."}
ui.recovery(c, fonts, rec)
image(c).save(os.path.join(out, suffix + "4-recovery-boot.png"))

ui.recovery(c, fonts, dict(rec, section=0, item=0, items=[("Slot 1", "openATV 8.0.1", "on"), ("Slot 2", "OpenBH 6.0", "on"),
            ("Slot 3", "empty", "off"), ("Slot 4", "empty", "off"), ("Install a system from the USB stick", "zip", "action"),
            ("Download a system", "X5M feed", "action")],
            help="Slot 1: openATV 8.0.1 X5M (2026-12-21). OK: start it once, make it the default, or replace it."))
image(c).save(os.path.join(out, suffix + "5-recovery-systems.png"))

ui.recovery(c, fonts, dict(rec, section=3, item=1, items=[("Ethernet", "Connected  ·  192.168.8.10", "on"), ("Wi-Fi", "Off", "off"),
            ("Wi-Fi network", "choose…", "action"), ("Address", "Automatic (DHCP)", "action"), ("Test the connection", "", "")],
            help="Wi-Fi: the box's own chip (RTL8822CS). OK switches it on and lists the networks around."))
image(c).save(os.path.join(out, suffix + "6-recovery-network.png"))

ui.recovery(c, fonts, dict(rec, section=0, item=0, emergency="Enigma2 did not start 3 times in a row",
            items=[("Start slot 1 again", "", ""), ("Start slot 1 in safe mode", "no plugins", "warn"),
                   ("Start Android", "", ""), ("Reinstall slot 1", "keeps settings", "warn"),
                   ("Show what went wrong", "boot log", "action")],
            help="The last starts of slot 1 stopped before Enigma2 ran. The boot log of each start is kept on the data partition."))
image(c).save(os.path.join(out, suffix + "7-emergency-recovery.png"))

# animation: the selection moves from slot 1 to 2
frames, durations = [], []
sel = 0.0
for n in range(14):
	sel += (1 - sel) * 0.4 if abs(1 - sel) > 0.02 else 1 - sel
	ui.bootMenu(c, fonts, dict(boot, index=1, sel=sel, left=6))
	frames.append(image(c).resize((640, 360)))
	durations.append(40)
durations[-1] = 1200
frames[0].save(os.path.join(out, suffix + "8-animation.gif"), save_all=True, append_images=frames[1:], duration=durations, loop=0)
print("written:", sorted(os.listdir(out)))

ui.starting(c, fonts, ui.logoKey("openATV"), ui.slotLabel("openATV 8.0.1  X5M (2026-12-21)", 1))
image(c).save(os.path.join(out, suffix + "9-starting.png"))
