import os
import sys


def get_resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller"""
    if hasattr(sys, "_MEIPASS"):
        base_path = sys._MEIPASS  # type: ignore
    else:
        base_path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    path = os.path.join(base_path, relative_path)
    if not os.path.exists(path):
        # Fallback for dev if not found relative to base_path
        dev_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", relative_path))
        if os.path.exists(dev_path):
            return dev_path
        return os.path.abspath(relative_path)
    return path
