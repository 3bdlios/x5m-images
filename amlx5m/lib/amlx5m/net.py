# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
"""Network in the recovery: Ethernet with DHCP (Wi-Fi follows with its driver)."""
import os
import subprocess
import time

from . import storage

NET = "/sys/class/net"


def interfaces():
	try:
		return sorted(n for n in os.listdir(NET) if n != "lo")
	except OSError:
		return []


def ethernet():
	return next((n for n in interfaces() if n.startswith(("eth", "end"))), None)


def address(iface):
	out = subprocess.run(["ip", "-4", "-o", "addr", "show", "dev", iface], capture_output=True, text=True).stdout
	for word in out.split():
		if "/" in word and word[0].isdigit():
			return word.split("/")[0]
	return ""


def status(iface):
	"""(connected cable, IPv4 address)"""
	if not iface:
		return False, ""
	carrier = storage.read(os.path.join(NET, iface, "carrier"), "0") == "1"
	return carrier, address(iface)


def connect(log=print, wait=10):
	"""Cable: switches the port on (without that the kernel reports no cable), waits for the
	link and asks for an address. Returns the address or ""."""
	iface = ethernet()
	if not iface:
		return ""
	if address(iface):
		return address(iface)
	subprocess.run(["ip", "link", "set", iface, "up"], capture_output=True)
	end = time.monotonic() + wait
	while not status(iface)[0]:
		if time.monotonic() > end:
			log(f"net: {iface}: no cable")
			return ""
		time.sleep(0.2)
	return dhcp(iface, log=log)


def dhcp(iface, log=print, seconds=10):
	"""Brings the interface up and asks for an address. Returns the address or ""."""
	subprocess.run(["ip", "link", "set", iface, "up"], capture_output=True)
	result = subprocess.run(["udhcpc", "-i", iface, "-n", "-q", "-t", str(max(3, seconds // 3)), "-T", "3"],
	                        capture_output=True, text=True, timeout=seconds + 15)
	log(f"net: udhcpc {iface}: rc {result.returncode} {result.stdout.strip()[-200:]}")
	return address(iface)


def setClock(log=print):
	"""TLS needs the right date: the box has no RTC battery, the initramfs may run in 1970."""
	if time.gmtime().tm_year >= 2025:
		return True
	for server in ("time.google.com", "pool.ntp.org", "time.cloudflare.com"):
		if subprocess.run(["ntpd", "-n", "-q", "-p", server], capture_output=True, timeout=15).returncode == 0:
			log(f"net: clock set from {server}")
			return True
	log("net: clock not set")
	return False


def fetch(url, limit=80 * 1024 * 1024, progress=None, timeout=20):
	"""The body of an HTTPS URL (certificates checked), at most limit bytes."""
	import ssl
	import urllib.request
	context = ssl.create_default_context(cafile="/etc/ssl/certs/ca-certificates.crt")
	request = urllib.request.Request(url, headers={"User-Agent": "amlx5m"})
	with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
		total = int(response.headers.get("Content-Length") or 0)
		data = bytearray()
		while True:
			chunk = response.read(256 * 1024)
			if not chunk:
				break
			data += chunk
			if len(data) > limit:
				raise OSError(f"{url}: more than {limit} bytes")
			if progress:
				progress(len(data), total)
	return bytes(data)
