# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Arabic for the boot menu: contextual letter forms and right-to-left order.

No shaping library runs in the initramfs. Letters become their Unicode presentation forms
(Arabic Presentation Forms-B, which the bitmap font carries), lam + alef become one
ligature, and a line is put into visual order for a left-to-right glyph renderer:
Arabic runs reversed, Latin words and numbers kept in their own order.
"""

# letter: (isolated, final, initial, medial); right-joining letters have no initial/medial
FORMS = {
	"ء": (0xFE80, None, None, None),
	"آ": (0xFE81, 0xFE82, None, None), "أ": (0xFE83, 0xFE84, None, None),
	"ؤ": (0xFE85, 0xFE86, None, None), "إ": (0xFE87, 0xFE88, None, None),
	"ئ": (0xFE89, 0xFE8A, 0xFE8B, 0xFE8C), "ا": (0xFE8D, 0xFE8E, None, None),
	"ب": (0xFE8F, 0xFE90, 0xFE91, 0xFE92), "ة": (0xFE93, 0xFE94, None, None),
	"ت": (0xFE95, 0xFE96, 0xFE97, 0xFE98), "ث": (0xFE99, 0xFE9A, 0xFE9B, 0xFE9C),
	"ج": (0xFE9D, 0xFE9E, 0xFE9F, 0xFEA0), "ح": (0xFEA1, 0xFEA2, 0xFEA3, 0xFEA4),
	"خ": (0xFEA5, 0xFEA6, 0xFEA7, 0xFEA8), "د": (0xFEA9, 0xFEAA, None, None),
	"ذ": (0xFEAB, 0xFEAC, None, None), "ر": (0xFEAD, 0xFEAE, None, None),
	"ز": (0xFEAF, 0xFEB0, None, None), "س": (0xFEB1, 0xFEB2, 0xFEB3, 0xFEB4),
	"ش": (0xFEB5, 0xFEB6, 0xFEB7, 0xFEB8), "ص": (0xFEB9, 0xFEBA, 0xFEBB, 0xFEBC),
	"ض": (0xFEBD, 0xFEBE, 0xFEBF, 0xFEC0), "ط": (0xFEC1, 0xFEC2, 0xFEC3, 0xFEC4),
	"ظ": (0xFEC5, 0xFEC6, 0xFEC7, 0xFEC8), "ع": (0xFEC9, 0xFECA, 0xFECB, 0xFECC),
	"غ": (0xFECD, 0xFECE, 0xFECF, 0xFED0), "ف": (0xFED1, 0xFED2, 0xFED3, 0xFED4),
	"ق": (0xFED5, 0xFED6, 0xFED7, 0xFED8), "ك": (0xFED9, 0xFEDA, 0xFEDB, 0xFEDC),
	"ل": (0xFEDD, 0xFEDE, 0xFEDF, 0xFEE0), "م": (0xFEE1, 0xFEE2, 0xFEE3, 0xFEE4),
	"ن": (0xFEE5, 0xFEE6, 0xFEE7, 0xFEE8), "ه": (0xFEE9, 0xFEEA, 0xFEEB, 0xFEEC),
	"و": (0xFEED, 0xFEEE, None, None), "ى": (0xFEEF, 0xFEF0, None, None),
	"ي": (0xFEF1, 0xFEF2, 0xFEF3, 0xFEF4),
}
# lam + alef variants: (isolated, final)
LAM_ALEF = {"آ": (0xFEF5, 0xFEF6), "أ": (0xFEF7, 0xFEF8), "إ": (0xFEF9, 0xFEFA), "ا": (0xFEFB, 0xFEFC)}
TATWEEL = "ـ"
MARKS = set(chr(c) for c in range(0x064B, 0x0653)) | {"ٰ"}
MIRROR = {"(": ")", ")": "(", "[": "]", "]": "[", "<": ">", ">": "<", "«": "»", "»": "«", "◀": "▶", "▶": "◀"}
DIGITS = {chr(0x0660 + n): str(n) for n in range(10)}


def isArabic(ch):
	return "؀" <= ch <= "ۿ" or "ﹰ" <= ch <= "﻿"


def joinsLeft(ch):
	"""Can this letter connect to the following one (it has initial/medial forms)?"""
	forms = FORMS.get(ch)
	return ch == TATWEEL or bool(forms and forms[2])


def joinsRight(ch):
	return ch == TATWEEL or ch in FORMS and ch != "ء"


def shapeWord(text):
	"""Logical Arabic text -> presentation forms, still in logical order."""
	chars = [DIGITS.get(c, c) for c in text if c not in MARKS]
	out = []
	i = 0
	while i < len(chars):
		ch = chars[i]
		prev = chars[i - 1] if i > 0 else ""
		nxt = chars[i + 1] if i + 1 < len(chars) else ""
		joinPrev = joinsLeft(prev) if prev else False
		if ch == "ل" and nxt in LAM_ALEF:
			iso, fin = LAM_ALEF[nxt]
			out.append(chr(fin if joinPrev else iso))
			i += 2
			continue
		forms = FORMS.get(ch)
		if not forms:
			out.append(ch)
			i += 1
			continue
		joinNext = joinsLeft(ch) and nxt and joinsRight(nxt)
		iso, fin, ini, med = forms
		if joinPrev and joinNext:
			code = med
		elif joinPrev:
			code = fin or iso
		elif joinNext:
			code = ini
		else:
			code = iso
		out.append(chr(code))
		i += 1
	return "".join(out)


def visual(text):
	"""A right-to-left line in visual (left-to-right glyph) order.

	A small subset of the Unicode bidi algorithm, enough for menu texts:
	- Arabic letters are right to left (level 1), Latin letters left to right (level 2);
	- numbers keep their digit order (level 2); after Latin text they belong to it;
	- spaces and punctuation between two Latin pieces join them ("openATV 8.0.1"),
	  everywhere else they follow the line (level 1).
	Without Arabic the text stays as it is."""
	if not any(isArabic(c) for c in text):
		return text
	chars = list(shapeWord(text))
	kinds = []
	for i, ch in enumerate(chars):
		if isArabic(ch):
			kinds.append("R")
		elif ch.isdigit():
			kinds.append("EN")
		elif ch.isalpha():
			kinds.append("L")
		elif ch in ".:/,-" and 0 < i < len(chars) - 1 and chars[i - 1].isdigit() and chars[i + 1].isdigit():
			kinds.append("EN")  # 8.0.1, 12:30, 2026-12-21
		else:
			kinds.append("N")
	# numbers after Latin text (previous strong letter L) are Latin (rule W7)
	strong = "R"
	for i, kind in enumerate(kinds):
		if kind in ("L", "R"):
			strong = kind
		elif kind == "EN" and strong == "L":
			kinds[i] = "L"
	# neutrals: between two L (or Latin numbers) -> L, otherwise the line's direction (N1/N2)
	i = 0
	while i < len(kinds):
		if kinds[i] != "N":
			i += 1
			continue
		j = i
		while j < len(kinds) and kinds[j] == "N":
			j += 1
		before = kinds[i - 1] if i > 0 else "R"
		after = kinds[j] if j < len(kinds) else "R"
		side = "L" if before == "L" and after == "L" else "R"
		for k in range(i, j):
			kinds[k] = side
		i = j
	levels = [2 if kind in ("L", "EN") else 1 for kind in kinds]
	# reorder: reverse the whole line, then reverse back every run of level 2
	order = list(range(len(chars)))[::-1]
	out, run = [], []
	for idx in order:
		if levels[idx] == 2:
			run.append(idx)
			continue
		if run:
			out.extend(reversed(run))
			run = []
		out.append(idx)
	if run:
		out.extend(reversed(run))
	return "".join(MIRROR.get(chars[i], chars[i]) if levels[i] == 1 else chars[i] for i in out)
