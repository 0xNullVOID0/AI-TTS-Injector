import json
import os
import threading
from collections.abc import Mapping
from typing import Any

from helpers import Color, pprint

CONFIG_FILE = "config.json"
LOCAL_CONFIG_FILE = "config.local.json"
_WRITE_LOCK = threading.RLock()


class ConfigStore:
    def __init__(self, filename: str = CONFIG_FILE) -> None:
        self.filename = filename
        self.json: dict[str, Any] = {}
        self.load(filename, prefer_local=filename == CONFIG_FILE)

    def _read_json(self, filename: str) -> dict[str, Any]:
        """Parse filename into a dict. Returns {} when the top level is not a dict; raises on bad JSON."""
        with open(filename, "r") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}

    def load_json(self, filename: str) -> bool | None:
        if not os.path.exists(filename):
            pprint("CONFIG not found")
            return None

        print(f"Loading config from {filename}")
        try:
            self.json = self._read_json(filename)
            return True
        except Exception as error:
            print(f"Failed to load config from {filename}, error: {error}")
            return False

    def load(self, filename: str, prefer_local: bool = True) -> bool | None:
        # the main config is the base layer
        loaded = self.load_json(filename)

        # local overrides are merged on top: local values win, but any key that
        # only exists in the main config is still picked up (the old behavior
        # shadowed the main file entirely, and clobbered local overrides)
        if prefer_local and os.path.exists(LOCAL_CONFIG_FILE):
            print(f"Merging local overrides from {LOCAL_CONFIG_FILE}")
            try:
                self.json.update(self._read_json(LOCAL_CONFIG_FILE))
            except Exception as error:
                print(f"Failed to load {LOCAL_CONFIG_FILE}, error: {error}")
            return True

        return loaded

    def get(self, key: str) -> Any:
        if key in self.json:
            return self.json[key]
        print(f"ERROR: Could not find {key} in config")
        return None

    def has_keys(self, *keys: str) -> bool:
        return all(key in self.json for key in keys)

    def update(self, key: str, value: object, filename: str | None = None) -> None:
        self.update_many({key: value}, filename)

    def update_many(self, values: Mapping[str, object], filename: str | None = None) -> None:
        filename = filename or self.filename
        with _WRITE_LOCK:
            self.json.update(values)
            if filename == LOCAL_CONFIG_FILE:
                # the local file is an override layer: it only holds local keys,
                # so changes to the main config still reach the merged view
                local = self._read_json(filename) if os.path.exists(filename) else {}
                local.update(values)
                to_write = local
            else:
                to_write = self.json

            temp_filename = f"{filename}.tmp"
            with open(temp_filename, "w") as file:
                json.dump(to_write, file, indent=4)
            os.replace(temp_filename, filename)
        print(f"Saved {', '.join(values)} to {filename}")
