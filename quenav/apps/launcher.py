import os
import shlex
import subprocess

from gi.repository import Gdk, GLib

from .desktop import app_info


def _launch_desktop(desktop_id):
    info = app_info(desktop_id)
    if info is None:
        return False
    try:
        return info.launch([], Gdk.Display.get_default().get_app_launch_context())
    except GLib.Error:
        return False


def _launch_command(command):
    try:
        subprocess.Popen(
            shlex.split(os.path.expanduser(command)),
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, ValueError):
        return False
    return True


def launch(entry):
    """An explicit command wins; otherwise go through the .desktop file, which
    gives startup notification and the right environment."""
    if entry.command:
        return _launch_command(entry.command)
    return bool(entry.desktop) and _launch_desktop(entry.desktop)
