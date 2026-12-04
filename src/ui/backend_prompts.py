"""Dialogs that offer to install missing compatibility backends."""

from __future__ import annotations

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from src.system.deps import BackendStatus, DependencyChecker


def offer_backend_install(parent: Gtk.Window, status: BackendStatus, log_cb=None) -> bool:
    """Ask the user whether to install a missing backend.

    Returns True if packages were installed successfully (caller should re-check status).
    Returns False if the user cancelled, install failed, or install is not automated (e.g. Darling).
    """
    checker = DependencyChecker()
    name = status.name

    def log(msg: str) -> None:
        if log_cb:
            log_cb(msg)

    if name == "Darling" or (not status.can_install and name.lower() == "darling"):
        dialog = Gtk.MessageDialog(
            parent=parent,
            flags=0,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.OK,
            text="Darling is experimental and not installed",
        )
        body = (
            "macOS application support in Universal App Runner uses Darling.\n\n"
            "Darling is an incomplete compatibility layer. Many .dmg / .pkg / .app "
            "files will not install or run.\n\n"
            "Darling is usually not available as a simple distro package. "
            "See https://github.com/darlinghq/darling for build and install instructions.\n\n"
            "UAR will not pretend that unsupported macOS apps were installed successfully."
        )
        if status.setup_notes:
            body += "\n\n" + "\n".join(status.setup_notes)
        dialog.format_secondary_text(body)
        dialog.run()
        dialog.destroy()
        return False

    if not status.can_install or not status.install_packages:
        dialog = Gtk.MessageDialog(
            parent=parent,
            flags=0,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text=f"{name} is not installed",
        )
        dialog.format_secondary_text(
            f"{status.message}\n\n"
            "Automatic install is not available for this distribution. "
            "Install it with your package manager, then try again."
        )
        dialog.run()
        dialog.destroy()
        return False

    pkgs = ", ".join(status.install_packages)
    extra = ""
    if name == "Waydroid":
        extra = (
            "\n\nAfter installation you may need to run:\n"
            "  sudo waydroid init\n"
            "  waydroid session start\n"
            "Waydroid requires a compatible kernel and works best on Wayland."
        )
    elif name == "Wine":
        extra = (
            "\n\nWine lets Windows .exe and .msi installers run on Linux. "
            "Compatibility varies by application."
        )

    dialog = Gtk.MessageDialog(
        parent=parent,
        flags=0,
        message_type=Gtk.MessageType.QUESTION,
        buttons=Gtk.ButtonsType.YES_NO,
        text=f"Install {name}?",
    )
    dialog.format_secondary_text(
        f"{name} is required to open this file but is not installed.\n\n"
        f"UAR can install these packages via your system package manager:\n  {pkgs}\n"
        f"{extra}\n\n"
        "You will be asked for administrator permission. Continue?"
    )
    response = dialog.run()
    dialog.destroy()
    if response != Gtk.ResponseType.YES:
        return False

    log(f"Installing packages: {pkgs}")
    ok, msg = checker.install_packages(status.install_packages)
    log(msg)
    if not ok:
        err = Gtk.MessageDialog(
            parent=parent,
            flags=0,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.OK,
            text=f"Could not install {name}",
        )
        err.format_secondary_text(msg)
        err.run()
        err.destroy()
        return False

    if status.setup_notes:
        notes = "\n".join(f"• {n}" for n in status.setup_notes)
        info = Gtk.MessageDialog(
            parent=parent,
            flags=0,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text=f"{name} installed",
        )
        info.format_secondary_text(f"{msg}\n\nRecommended setup steps:\n{notes}")
        info.run()
        info.destroy()
    return True
