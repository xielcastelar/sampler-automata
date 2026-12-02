import json
import os
import time

from .constantes import OLD_CONFIG_FILE, PREFERENCES_FILE


class Preferences(dict):
    SAVE_EVERY = 2.0

    def __init__(self):
        super().__init__()
        for path in (PREFERENCES_FILE, OLD_CONFIG_FILE):
            try:
                with open(path, encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    self.update(data)
                    break
            except (OSError, ValueError):
                continue
        self._dirty_since = None

    def section(self, name):
        value = self.get(name)
        if not isinstance(value, dict):
            value = self[name] = {}
        return value

    def set(self, key, value):
        if self.get(key) != value:
            self[key] = value
            self.changed()

    def changed(self):
        if self._dirty_since is None:
            self._dirty_since = time.monotonic()

    def save_if_due(self):
        if self._dirty_since is not None and time.monotonic() - self._dirty_since >= self.SAVE_EVERY:
            self.save()

    def save(self):
        self._dirty_since = None
        temp = PREFERENCES_FILE + ".tmp"
        try:
            with open(temp, "w", encoding="utf-8") as fh:
                json.dump(self, fh, ensure_ascii=False, indent=2)
            os.replace(temp, PREFERENCES_FILE)
        except OSError:
            pass
