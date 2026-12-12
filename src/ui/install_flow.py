"""Install and compatibility-tab helpers mixed into MainWindow."""
from __future__ import annotations

from gi.repository import Gtk, GLib

from src.installers.detector import detect_installer


class InstallFlowMixin:
    def start_install(self, path: str):
        self.stack.set_visible_child_name("install")
        info = detect_installer(path)
        self._pending_info = info

        backend_name = info.suggested_backend or ""
        backend_status = None
        if backend_name:
            backend = self.app.backends.get(backend_name)
            if backend:
                backend_status = backend.status()

        extra = ""
        if backend_status and not backend_status.available:
            if backend_name == "wine":
                extra = "\n\n<b>Wine is not installed.</b> UAR can offer to install it when you click Install."
            elif backend_name == "waydroid":
                extra = "\n\n<b>Waydroid is not installed.</b> UAR can offer to install it when you click Install, then guide the one-time setup."
            elif backend_name == "darling":
                extra = (
                    "\n\n<b>Darling is not installed.</b> macOS support is experimental. "
                    "UAR will explain options when you click Install."
                )
        elif backend_name == "waydroid" and backend_status is not None:
            if backend_status.state == "not_initialised":
                extra = (
                    "\n\n<b>Waydroid is installed but not initialised yet.</b> "
                    "Run <tt>sudo waydroid init</tt> once (downloads the Android "
                    "images), then <tt>waydroid session start</tt>."
                )
            elif backend_status.state == "stopped":
                extra = (
                    "\n\n<b>Waydroid session is stopped.</b> "
                    "UAR will try to start it when you click Install."
                )
            elif backend_status.state == "running":
                extra = "\n\n<b>Waydroid session is running.</b>"

        text = (
            f"<b>{GLib.markup_escape_text(info.display_name)}</b>\n"
            f"Format: {info.format.value} · Platform: {info.platform}\n"
            f"Backend: {info.suggested_backend or 'none'}\n"
            f"Size: {info.size // 1024} KiB\n\n"
            f"{GLib.markup_escape_text(info.notes)}"
            f"{extra}"
        )
        self.install_info.set_markup(text)
        # Allow install attempt for any known platform so we can offer backend setup
        can_try = info.platform in ("windows", "android", "macos") and bool(info.suggested_backend)
        self.install_btn.set_sensitive(can_try)
        self._append_log(f"Detected: {info.path}")
        if not info.supported and info.platform == "macos":
            self._append_log("macOS support is experimental. Many apps will not work even with Darling.")
        elif not info.supported:
            self._append_log("This format is not fully supported. See notes above.")

    def on_confirm_install(self, button):
        info = self._pending_info
        if not info:
            return

        backend_name = info.suggested_backend
        if not backend_name:
            self._show_msg("Unsupported", "No backend is available for this file type.")
            return

        backend = self.app.backends.get(backend_name)
        if not backend:
            self._show_msg("Unsupported", f"Backend '{backend_name}' is not available.")
            return

        status = backend.status()
        if backend_name == "waydroid" and status.state == "not_initialised":
            self._append_log(
                "Waydroid is installed but not initialised. "
                "Run: sudo waydroid init, then: waydroid session start"
            )
            self._show_msg(
                "Waydroid not initialised yet",
                "Waydroid is installed, but its one-time setup has not run.\n\n"
                "In a terminal, run:\n"
                "  sudo waydroid init\n"
                "  waydroid session start\n\n"
                "Init downloads the Android images and needs a Wayland "
                "session and a compatible kernel (binder). Then try "
                "installing the APK again.",
            )
            return
        if not status.available:
            ok = self.offer_backend_install(status, for_platform=info.platform)
            if not ok:
                self._append_log(f"{status.name} is required but was not installed.")
                return
            # Re-check after install attempt
            status = backend.status()
            if not status.available:
                self._append_log(f"{status.name} is still not available after install attempt.")
                self._show_msg(
                    f"{status.name} not ready",
                    "The backend was not detected after installation. "
                    "You may need to log out/in, finish setup steps, or install packages manually.",
                )
                return

        self.install_btn.set_sensitive(False)
        self.progress.set_fraction(0.05)
        self.progress.set_text("Starting…")

        def progress_cb(pct, msg):
            GLib.idle_add(self.progress.set_fraction, pct / 100.0)
            GLib.idle_add(self.progress.set_text, msg)
            GLib.idle_add(self._append_log, msg)

        result = self.app.backends.install(info, progress_cb=progress_cb)
        for line in result.log:
            self._append_log(line)
        if result.success and result.record:
            self.app.db.add(result.record)
            try:
                self.app.integrator.create_launcher(result.record)
            except Exception as e:
                self._append_log(f"Desktop launcher warning: {e}")
            self.progress.set_fraction(1.0)
            self.progress.set_text("Done")
            self._append_log(result.message)
            self.refresh_library()
            self.refresh_home()
        else:
            self.progress.set_text("Failed")
            self._append_log(result.message)
            if result.error:
                self._append_log(f"Error: {result.error}")
        self.install_btn.set_sensitive(True)

    def offer_backend_install(self, status, for_platform: str = "") -> bool:
        """Ask the user whether to install a missing backend. Returns True if packages installed."""
        from src.ui.backend_prompts import offer_backend_install as _offer

        if hasattr(self, "progress"):
            self.progress.set_text(f"Installing {status.name}…")
        return _offer(self, status, log_cb=self._append_log)

    def refresh_compat(self):
        for c in list(self.compat_box.get_children()):
            self.compat_box.remove(c)
        statuses = self.app.backends.status_all()
        for name, st in statuses.items():
            frame = Gtk.Frame(label=st.name)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            v.set_border_width(8)
            status_lbl = Gtk.Label(label=st.message)
            status_lbl.set_halign(Gtk.Align.START)
            v.pack_start(status_lbl, False, False, 0)
            if st.version:
                v.pack_start(Gtk.Label(label=f"Version: {st.version}", xalign=0), False, False, 0)
            for lim in st.limitations:
                l = Gtk.Label(label=f"• {lim}")
                l.set_halign(Gtk.Align.START)
                l.set_line_wrap(True)
                v.pack_start(l, False, False, 0)
            for note in st.setup_notes:
                l = Gtk.Label(label=f"→ {note}")
                l.set_halign(Gtk.Align.START)
                l.set_line_wrap(True)
                v.pack_start(l, False, False, 0)
            if name == "waydroid" and st.available:
                actions = Gtk.Box(spacing=8)
                ui_btn = Gtk.Button(label="Open Android UI")
                ui_btn.connect("clicked", lambda b: self.open_android_ui())
                actions.pack_start(ui_btn, False, False, 0)
                refresh_btn = Gtk.Button(label="Refresh Android apps")
                refresh_btn.connect("clicked", lambda b: self.refresh_android_apps())
                actions.pack_start(refresh_btn, False, False, 0)
                v.pack_start(actions, False, False, 4)
            if not st.available:
                if st.can_install and st.install_packages:
                    hint = Gtk.Label(label=f"Packages: {', '.join(st.install_packages)}")
                    hint.set_halign(Gtk.Align.START)
                    v.pack_start(hint, False, False, 0)
                    btn = Gtk.Button(label=f"Install {st.name}…")
                    btn.connect("clicked", lambda b, s=st: self._on_compat_install(s))
                    v.pack_start(btn, False, False, 4)
                elif st.name == "Darling":
                    btn = Gtk.Button(label="How to install Darling…")
                    btn.connect("clicked", lambda b, s=st: self.offer_backend_install(s))
                    v.pack_start(btn, False, False, 4)
            frame.add(v)
            self.compat_box.pack_start(frame, False, False, 0)
        self.compat_box.show_all()

    def _on_compat_install(self, status):
        self.offer_backend_install(status)
        self.refresh_compat()
        self.refresh_home()
