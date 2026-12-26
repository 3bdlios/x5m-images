#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
# The faces of the amlx5m screens: DejaVu Sans for Latin, Noto Sans Arabic UI for Arabic;
# the boot menu (wheel*, help) in Roboto Regular (tools/fonts).
cd "$(dirname "$0")/.."
B=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
R=/usr/local/share/fonts/DejaVuSans.ttf
[ -f $R ] || R=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
AB=/usr/share/fonts/truetype/noto/NotoSansArabicUI-Bold.ttf
AR=/usr/share/fonts/truetype/noto/NotoSansArabicUI-Regular.ttf
RB=tools/fonts/Roboto-Regular.ttf
python3 tools/mkfont.py share/amlx5m-font.bin \
  hero=$B:44,$AB:46 title=$B:34,$AB:36 card=$B:26,$AB:28 \
  item=$R:30,$AR:32 body=$R:23,$AR:25 small=$R:22,$AR:24 tiny=$R:17,$AR:19 label=$B:16,$AB:17 \
  wheel0=$RB:40,$AR:40 wheel1=$RB:24,$AR:24 wheel2=$RB:19,$AR:19 help=$RB:15,$AR:16
