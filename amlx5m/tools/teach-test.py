#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""On the box (Enigma2 stopped): teach the remote with the amlx5m screens, then use it in a menu.

Usage: teach-test.py <dir with lib/ and share/> [menu seconds]
Writes <dir>/rc_keymap.toml and <dir>/rcu-teach.log.
"""
import os
import sys
import time

root = sys.argv[1]
menuSeconds = float(sys.argv[2]) if len(sys.argv) > 2 else 40
sys.path.insert(0, os.path.join(root, "lib"))
from amlx5m import remote, screen, teach  # noqa: E402

rc = remote.RcDevice.find()
print("rc:", rc.name if rc else None, rc and rc.lirc, rc and rc.event, rc and rc.driver())
s = screen.Screen(os.path.join(root, "share", "amlx5m-font.bin"))
try:
	result = teach.teach(s, rc)
	km = result.keymap
	with open(os.path.join(root, "rcu-teach.log"), "w") as f:
		f.write("\n".join(result.journal) + "\n")
	print("\n".join(result.journal[:80]))
	if km.scancodes:
		with open(os.path.join(root, "rc_keymap.toml"), "w") as f:
			f.write(km.toml())
		rc.loadKeymap(km)
	s.panel("Remote control saved" if km.scancodes else "Nothing taught", "Result", "Remote control" if km.scancodes else "No key received",
	        teach.summary(result), footer="The menu test starts in 5 s")
	time.sleep(5)
	inp = remote.Input(rc)
	inp.useKeymap(km if km.scancodes else None)
	items = ["Slot 1:  openATV 8.0.1", "Slot 2:  empty", "Android (internal eMMC)", "Recovery", "Teach the remote control"]
	index, last = 0, "Use UP / DOWN and OK. EXIT ends the test."
	end = time.monotonic() + menuSeconds
	while time.monotonic() < end:
		s.menu("amlx5m menu test", items, index, body=f"{last}\nEnds in {int(end - time.monotonic() + 0.99)} s",
		       footer="UP/DOWN: choose   OK: select   EXIT: end")
		action = inp.read(1.0)
		if action is None:
			continue
		print("action:", action)
		if action == "up":
			index = (index - 1) % len(items)
		elif action in ("down", "any"):
			index = (index + 1) % len(items)
		elif action == "ok":
			last = f"OK on: {items[index]}"
		elif action == "back":
			break
		else:
			last = f"Key: {action}"
	inp.close()
finally:
	s.close()
