# X5M adaptation Copyright © 2026 FARES3NZI.
# Optional EPG failure fix adapted from XC 0013-timeshift-optional-eit.patch.
from Plugins.Plugin import PluginDescriptor

def apply_eit_patch(reason, **kwargs):
    if reason != 0:
        return
    import Components.Timeshift as module
    cls = module.InfoBarTimeshift
    if getattr(cls, "_x5m_optional_eit", False):
        return
    original = cls.ptsCreateEITFile
    if "timeshiftMetadataWritten" not in original.__code__.co_names:
        print("[X5M] Optional EIT patch skipped: unsupported or already fixed")
        return
    scope = dict(module.__dict__)
    exec(SOURCE, scope)
    def event_written(self, result, entry):
        if isinstance(result, module.Failure) or (isinstance(result, int) and result != 0):
            print("[X5M] Optional EPG export failed; retaining timeshift buffer:", result)
        self.timeshiftMetadataWritten(None, entry)
    cls.timeshiftEventWritten = event_written
    cls.ptsCreateEITFile = scope["_create_eit"]
    cls._x5m_optional_eit = True
    print("[X5M] Optional EIT timeshift fix active")


SOURCE = "def _create_eit(self, filename):\n    if self.pts_curevent_eventid is not None:\n        try:\n            serviceref = ServiceReference(self.session.nav.getCurrentlyPlayingServiceOrGroup()).ref\n            entry = next((x for x in self.timeshiftRegistry.buffers.values() if x.path == filename), None)\n            if entry:\n                self.timeshiftRegistry.acquire(entry)\n                entry.pendingWrites += 1\n                entry.sidecarsReady.clear()\n                deferToThread(self.timeshiftRegistry.writeEvent, entry, eEPGCache.getInstance().saveEventToFile, serviceref, self.pts_curevent_eventid, -1, -1).addBoth(self.timeshiftEventWritten, entry)\n        except Exception as err:\n            print(f'[Timeshift] Error: {str(err)}')"


_timer = None

def sample():
    import json, os, time
    from pathlib import Path
    try:
        from Screens.InfoBar import InfoBar
        bar = InfoBar.instance
        if bar is None:
            return
        service = bar.session.nav.getCurrentService()
        seek = service.seek() if service else None
        state = {"time": time.time(), "pid": os.getpid(),
                 "patch_active": bool(getattr(bar, "_x5m_optional_eit", False)),
                 "seekstate": getattr(bar, "seekstate", None),
                 "enabled": bool(bar.timeshiftEnabled()),
                 "position": seek.getPlayPosition() if seek else None,
                 "length": seek.getLength() if seek else None,
                 "buffers": []}
        registry = getattr(bar, "timeshiftRegistry", None)
        if registry:
            for entry in registry.buffers.values():
                state["buffers"].append({"path": str(entry.path), "pendingWrites": entry.pendingWrites})
        target = Path("/tmp/x5m-timeshift-state.json")
        tmp = target.with_suffix(".new")
        tmp.write_text(json.dumps(state))
        os.replace(tmp, target)
    except Exception as error:
        Path("/tmp/x5m-timeshift-diagnostic-error").write_text(type(error).__name__ + ": " + str(error))

def autostart(reason, **kwargs):
    global _timer
    if reason:
        if _timer is not None:
            _timer.stop()
        return
    try:
        apply_eit_patch(reason, **kwargs)
        from enigma import eTimer
        _timer = eTimer()
        _timer.callback.append(sample)
        _timer.start(1000)
    except Exception as error:
        print("[X5M Timeshift] patch not activated:", type(error).__name__, str(error))

def Plugins(**kwargs):
    return [PluginDescriptor(name="X5M timeshift EIT compatibility", where=PluginDescriptor.WHERE_AUTOSTART, fnc=autostart)]
