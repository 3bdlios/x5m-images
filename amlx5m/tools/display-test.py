#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""On the box (Enigma2 stopped): shows the amlx5m menu through KMS for some seconds.

Usage: display-test.py <dir with lib/ and share/> [seconds] [mode]
"""
import os
import sys
import time

root = sys.argv[1]
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 20
wanted = sys.argv[3] if len(sys.argv) > 3 else None
sys.path.insert(0, os.path.join(root, "lib"))
from amlx5m import screen  # noqa: E402

items = ["Slot 1:  openATV 8.0.1", "Slot 2:  empty", "Android (internal eMMC)", "Recovery", "Teach the remote control"]
s = screen.Screen(os.path.join(root, "share", "amlx5m-font.bin"), wanted)
print("modes:", [screen.drm.modeName(m) for m in s.out.modes][:12])
print("running:", s.out.current, "chosen:", s.modeName, "plane:", s.out.plane, "crtc:", s.out.crtc, "atomic:", s.out.atomic)
try:
	end, i = time.monotonic() + seconds, 0
	while time.monotonic() < end:
		left = int(end - time.monotonic() + 0.99)
		t = time.monotonic()
		s.menu("amlx5m display test", items, i % len(items),
		       body=f"Output {s.modeName}, shown via {s.how or '…'}\nX5M MENU TEST: closes in {left} s",
		       footer="If you can read this, the amlx5m screen works on this box.")
		if i == 0:
			print(f"first frame {1000 * (time.monotonic() - t):.0f} ms, via {s.how}")
		i += 1
		time.sleep(1)
finally:
	s.close()
