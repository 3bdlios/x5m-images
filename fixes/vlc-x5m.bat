@echo off
rem SPDX-License-Identifier: GPL-3.0-only
rem X5M: VLC settings for X5M streams (Windows). Copyright 2026 FARES3NZI.
rem Video decoded by the CPU; deinterlacing Yadif 2x (still pictures do not shake, 10-bit feeds work). Close VLC first.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$f = Join-Path $env:APPDATA 'vlc\vlcrc'; New-Item -ItemType Directory -Force (Split-Path $f) | Out-Null; if (Test-Path $f) { Copy-Item $f ($f + '.before-x5m') -Force; $t = @(Get-Content $f -Encoding UTF8) } else { $t = @() }; foreach ($o in @(@('avcodec-hw','none'), @('deinterlace-mode','yadif2x'))) { $k = $o[0]; $v = $o[1]; if ($t -match ('^#?' + $k + '=')) { $t = $t -replace ('^#?' + $k + '=.*'), ($k + '=' + $v) } else { $t += ($k + '=' + $v) } }; Set-Content $f $t -Encoding UTF8"
echo X5M: VLC ready - close VLC and open it again
pause
