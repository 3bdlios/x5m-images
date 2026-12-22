#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""On the box (Enigma2 stopped): the new boot menu with its animation, timed.

Usage: ui-test.py <dir with lib/ and share/> [en|ar] [seconds]
"""
import os
import sys
import time

root = sys.argv[1]
lang = sys.argv[2] if len(sys.argv) > 2 else "en"
seconds = float(sys.argv[3]) if len(sys.argv) > 3 else 15
sys.path.insert(0, os.path.join(root, "lib"))
from amlx5m import screen, ui  # noqa: E402

ui.setLanguage(lang)
t = time.monotonic()
s = screen.Screen(os.path.join(root, "share", "amlx5m-font.bin"))
print(f"fonts and screen: {1000 * (time.monotonic() - t):.0f} ms")
slots = [(1, {"distro": "openATV", "version": "8.0.1  X5M", "date": "2026-12-21"}),
         (2, {"distro": "OpenBH", "version": "6.0", "date": "2026-11-30"}), (3, None), (4, None)]
state = {"slots": slots, "default": 1, "index": 0, "actions": ["Android", "Recovery", "Teach the remote"],
         "total": 10, "model": "X5M  ·  S905X5M  ·  BM201"}
times = []
try:
	start = time.monotonic()
	sel, target = 0.0, 0
	while True:
		now = time.monotonic() - start
		if now > seconds:
			break
		# every 2 s the selection moves one card (after the entry animation)
		if now > 1.5:
			target = int((now - 1.5) / 2) % 4
		sel += (target - sel) * 0.35 if abs(target - sel) > 0.01 else 0
		t = time.monotonic()
		ui.bootMenu(s.canvas, s.fonts, dict(state, t=now, index=target, sel=sel, left=max(0, 10 - now)))
		draw = time.monotonic() - t
		s.present()
		times.append((draw, time.monotonic() - t))
finally:
	s.close()
n = len(times)
print(f"{n} frames in {seconds:.0f} s = {n / seconds:.1f} fps; draw avg {1000 * sum(d for d, _ in times) / n:.0f} ms, "
      f"draw+present avg {1000 * sum(p for _, p in times) / n:.0f} ms, max {1000 * max(p for _, p in times):.0f} ms")
