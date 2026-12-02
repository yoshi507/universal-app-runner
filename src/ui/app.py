"""Main application window and navigation."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Gio

from src.core.config import get_config, VERSION
from src.database.db import ApplicationDatabase
from src.backends.manager import BackendManager
from src.installers.detector import detect_installer
from src.integration.desktop import DesktopIntegrator
from src.system.deps import DependencyChecker


class UniversalAppRunner(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id="com.universalapprunner.UAR",
            flags=Gio.ApplicationFlags.HANDLES_OPEN,
        )
        self.cfg = get_config()
        self.db = ApplicationDatabase()
        self.backends = BackendManager()
        self.integrator = DesktopIntegrator()
        self.window = None

    def do_activate(self):
        if not self.window:
            self.window = MainWindow(self)
            self.window.show_all()
        self.window.present()

    def do_open(self, files, n_files, hint):
        # File association / double-click install
        self.activate()
        if files:
            path = files[0].get_path()
            if path and self.window:
                self.window.start_install(path)

    def run(self, argv):
        return super().run(argv)


class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, app: UniversalAppRunner):
        super().__init__(application=app, title="Universal App Runner")
        self.app = app
        self.set_default_size(960, 640)
        self.set_border_width(0)

        # Header bar
        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.props.title = "Universal App Runner"
        header.props.subtitle = f"v{VERSION}"
        self.set_titlebar(header)

        # Theme toggle
        self.theme_btn = Gtk.Button.new_from_icon_name("weather-clear-symbolic", Gtk.IconSize.BUTTON)
        self.theme_btn.set_tooltip_text("Toggle theme")
        self.theme_btn.connect("clicked", self.on_toggle_theme)
        header.pack_end(self.theme_btn)

        # Main layout: sidebar + stack
        paned = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.add(paned)

        # Sidebar
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        sidebar.set_size_request(180, -1)
        sidebar.get_style_context().add_class("sidebar")
        paned.pack_start(sidebar, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)
        paned.pack_start(self.stack, True, True, 0)

        # Navigation buttons
        self.nav_buttons = {}
        for name, label, icon in [
            ("home", "Home", "go-home-symbolic"),
            ("library", "My Applications", "view-list-symbolic"),
            ("install", "Install", "document-open-symbolic"),
            ("compat", "Compatibility", "preferences-system-symbolic"),
            ("settings", "Settings", "emblem-system-symbolic"),
        ]:
            btn = Gtk.Button()
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
            box.pack_start(img, False, False, 0)
            box.pack_start(Gtk.Label(label=label), False, False, 0)
            btn.add(box)
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.connect("clicked", self.on_nav, name)
            sidebar.pack_start(btn, False, False, 2)
            self.nav_buttons[name] = btn

        # Pages
        self.stack.add_named(self._build_home(), "home")
        self.stack.add_named(self._build_library(), "library")
        self.stack.add_named(self._build_install(), "install")
        self.stack.add_named(self._build_compat(), "compat")
        self.stack.add_named(self._build_settings(), "settings")

        self.stack.set_visible_child_name("home")
        self._apply_theme(self.app.cfg.get("theme", "system"))

        # Drag and drop on window
        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
        self.drag_dest_add_uri_targets()
        self.connect("drag-data-received", self.on_drag_data)

    def on_nav(self, button, name):
        self.stack.set_visible_child_name(name)
        if name == "library":
            self.refresh_library()
        elif name == "compat":
            self.refresh_compat()
        elif name == "home":
            self.refresh_home()

    def _build_home(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.set_border_width(24)

        title = Gtk.Label()
        title.set_markup("<span size='xx-large' weight='bold'>Welcome to Universal App Runner</span>")
        title.set_halign(Gtk.Align.START)
        box.pack_start(title, False, False, 0)

        subtitle = Gtk.Label(label="Install and launch Windows, Android and (limited) macOS applications on Linux.")
        subtitle.set_halign(Gtk.Align.START)
        subtitle.set_line_wrap(True)
        box.pack_start(subtitle, False, False, 0)

        # Quick actions
        actions = Gtk.Box(spacing=12)
        install_btn = Gtk.Button(label="Install an Application")
        install_btn.connect("clicked", lambda b: self.stack.set_visible_child_name("install"))
        actions.pack_start(install_btn, False, False, 0)
        box.pack_start(actions, False, False, 8)

        # Backend overview
        self.home_backend_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.pack_start(Gtk.Label(label="Backend status", xalign=0), False, False, 0)
        box.pack_start(self.home_backend_box, False, False, 0)

        # Recent
        self.home_recent = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.pack_start(Gtk.Label(label="Recently installed", xalign=0), False, False, 8)
        box.pack_start(self.home_recent, False, False, 0)

        self.refresh_home()
        return box

    def refresh_home(self):
        for c in list(self.home_backend_box.get_children()):
            self.home_backend_box.remove(c)
        for c in list(self.home_recent.get_children()):
            self.home_recent.remove(c)

        statuses = self.app.backends.status_all()
        for name, st in statuses.items():
            label = Gtk.Label()
            icon = "✓" if st.available else "✗"
            label.set_markup(f"{icon} <b>{st.name}</b> — {st.message}")
            label.set_halign(Gtk.Align.START)
            self.home_backend_box.pack_start(label, False, False, 0)
        self.home_backend_box.show_all()

        for rec in self.app.db.recent_installs(5):
            row = Gtk.Box(spacing=8)
            row.pack_start(Gtk.Label(label=f"{rec.name} ({rec.platform})"), False, False, 0)
            launch = Gtk.Button(label="Launch")
            launch.connect("clicked", lambda b, r=rec: self.launch_app(r))
            row.pack_end(launch, False, False, 0)
            self.home_recent.pack_start(row, False, False, 0)
        self.home_recent.show_all()

    def _build_library(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(16)

        header = Gtk.Box(spacing=8)
        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Search applications…")
        self.search_entry.connect("search-changed", lambda e: self.refresh_library())
        header.pack_start(self.search_entry, True, True, 0)
        box.pack_start(header, False, False, 0)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.library_list = Gtk.ListBox()
        self.library_list.set_selection_mode(Gtk.SelectionMode.NONE)
        scrolled.add(self.library_list)
        box.pack_start(scrolled, True, True, 0)

        self.refresh_library()
        return box

    def refresh_library(self):
        for c in list(self.library_list.get_children()):
            self.library_list.remove(c)

        query = self.search_entry.get_text().strip() if hasattr(self, "search_entry") else ""
        apps = self.app.db.search(query) if query else self.app.db.list_all()

        if not apps:
            row = Gtk.ListBoxRow()
            row.add(Gtk.Label(label="No applications installed yet. Use the Install tab."))
            self.library_list.add(row)
        else:
            for rec in apps:
                row = Gtk.ListBoxRow()
                hbox = Gtk.Box(spacing=12)
                hbox.set_border_width(8)
                name = Gtk.Label()
                name.set_markup(f"<b>{rec.name}</b>\n{rec.platform} · {rec.backend} · {rec.status}")
                name.set_halign(Gtk.Align.START)
                hbox.pack_start(name, True, True, 0)

                launch = Gtk.Button(label="Launch")
                launch.connect("clicked", lambda b, r=rec: self.launch_app(r))
                hbox.pack_end(launch, False, False, 0)

                remove = Gtk.Button(label="Uninstall")
                remove.connect("clicked", lambda b, r=rec: self.uninstall_app(r))
                hbox.pack_end(remove, False, False, 0)

                row.add(hbox)
                self.library_list.add(row)
        self.library_list.show_all()

    def _build_install(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_border_width(24)

        title = Gtk.Label()
        title.set_markup("<span size='large' weight='bold'>Install Application</span>")
        title.set_halign(Gtk.Align.START)
        box.pack_start(title, False, False, 0)

        self.drop_label = Gtk.Label()
        self.drop_label.set_markup(
            "<span size='large'>Drop an installer here\n\n"
            "Supported: .exe .msi .apk .xapk .apks .dmg .pkg</span>"
        )
        self.drop_label.set_justify(Gtk.Justification.CENTER)
        self.drop_label.set_margin_top(40)
        self.drop_label.set_margin_bottom(40)
        frame = Gtk.Frame()
        frame.add(self.drop_label)
        box.pack_start(frame, False, False, 0)

        btn = Gtk.Button(label="Choose file…")
        btn.connect("clicked", self.on_choose_file)
        box.pack_start(btn, False, False, 0)

        self.install_info = Gtk.Label(label="")
        self.install_info.set_line_wrap(True)
        self.install_info.set_halign(Gtk.Align.START)
        box.pack_start(self.install_info, False, False, 8)

        self.progress = Gtk.ProgressBar()
        self.progress.set_show_text(True)
        box.pack_start(self.progress, False, False, 0)

        self.log_view = Gtk.TextView()
        self.log_view.set_editable(False)
        self.log_view.set_wrap_mode(Gtk.WrapMode.WORD)
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_min_content_height(120)
        scrolled.add(self.log_view)
        expander = Gtk.Expander(label="Installation log")
        expander.add(scrolled)
        box.pack_start(expander, True, True, 0)

        self.install_btn = Gtk.Button(label="Install")
        self.install_btn.set_sensitive(False)
        self.install_btn.connect("clicked", self.on_confirm_install)
        box.pack_start(self.install_btn, False, False, 0)

        self._pending_info = None
        return box

    def on_choose_file(self, button):
        dialog = Gtk.FileChooserDialog(
            title="Select installer",
            parent=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OPEN, Gtk.ResponseType.OK,
        )
        filter_any = Gtk.FileFilter()
        filter_any.set_name("Supported installers")
        for pat in ("*.exe", "*.msi", "*.apk", "*.xapk", "*.apks", "*.dmg", "*.pkg"):
            filter_any.add_pattern(pat)
        dialog.add_filter(filter_any)
        response = dialog.run()
        if response == Gtk.ResponseType.OK:
            self.start_install(dialog.get_filename())
        dialog.destroy()

    def on_drag_data(self, widget, drag_context, x, y, data, info, time):
        uris = data.get_uris()
        if uris:
            path = uris[0]
            if path.startswith("file://"):
                path = path[7:]
            from urllib.parse import unquote
            path = unquote(path)
            self.start_install(path)
        Gtk.drag_finish(drag_context, True, False, time)

    def start_install(self, path: str):
        self.stack.set_visible_child_name("install")
        info = detect_installer(path)
        self._pending_info = info
        text = (
            f"<b>{info.display_name}</b>\n"
            f"Format: {info.format.value} · Platform: {info.platform}\n"
            f"Backend: {info.suggested_backend or 'none'}\n"
            f"Size: {info.size // 1024} KiB\n\n"
            f"{info.notes}"
        )
        self.install_info.set_markup(text)
        self.install_btn.set_sensitive(info.supported)
        self._append_log(f"Detected: {info.path}")
        if not info.supported:
            self._append_log("This format is not fully supported. See notes above.")

    def on_confirm_install(self, button):
        info = self._pending_info
        if not info:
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

    def _append_log(self, text: str):
        buf = self.log_view.get_buffer()
        end = buf.get_end_iter()
        buf.insert(end, text + "\n")

    def _build_compat(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_border_width(24)
        title = Gtk.Label()
        title.set_markup("<span size='large' weight='bold'>Compatibility Backends</span>")
        title.set_halign(Gtk.Align.START)
        box.pack_start(title, False, False, 0)

        self.compat_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.pack_start(self.compat_box, True, True, 0)
        self.refresh_compat()
        return box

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
            if not st.available and st.can_install and st.install_packages:
                hint = Gtk.Label(label=f"Suggested packages: {', '.join(st.install_packages)}")
                hint.set_halign(Gtk.Align.START)
                v.pack_start(hint, False, False, 0)
            frame.add(v)
            self.compat_box.pack_start(frame, False, False, 0)
        self.compat_box.show_all()

    def _build_settings(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_border_width(24)
        title = Gtk.Label()
        title.set_markup("<span size='large' weight='bold'>Settings</span>")
        title.set_halign(Gtk.Align.START)
        box.pack_start(title, False, False, 0)

        theme_box = Gtk.Box(spacing=8)
        theme_box.pack_start(Gtk.Label(label="Theme:"), False, False, 0)
        self.theme_combo = Gtk.ComboBoxText()
        for t in ("system", "light", "dark"):
            self.theme_combo.append(t, t.title())
        self.theme_combo.set_active_id(self.app.cfg.get("theme", "system"))
        self.theme_combo.connect("changed", self.on_theme_changed)
        theme_box.pack_start(self.theme_combo, False, False, 0)
        box.pack_start(theme_box, False, False, 0)

        arch_box = Gtk.Box(spacing=8)
        arch_box.pack_start(Gtk.Label(label="Default Wine architecture:"), False, False, 0)
        self.arch_combo = Gtk.ComboBoxText()
        self.arch_combo.append("win64", "64-bit (win64)")
        self.arch_combo.append("win32", "32-bit (win32)")
        self.arch_combo.set_active_id(self.app.cfg.get("wine_arch", "win64"))
        self.arch_combo.connect("changed", lambda c: self.app.cfg.set("wine_arch", c.get_active_id()))
        arch_box.pack_start(self.arch_combo, False, False, 0)
        box.pack_start(arch_box, False, False, 0)

        confirm = Gtk.CheckButton(label="Confirm before starting installers")
        confirm.set_active(self.app.cfg.get("confirm_before_install", True))
        confirm.connect("toggled", lambda b: self.app.cfg.set("confirm_before_install", b.get_active()))
        box.pack_start(confirm, False, False, 0)

        info = Gtk.Label()
        info.set_markup(
            f"<small>Config: {self.app.cfg.config_dir}\n"
            f"Data: {self.app.cfg.data_dir}\n"
            f"Database: {self.app.cfg.db_path}</small>"
        )
        info.set_halign(Gtk.Align.START)
        box.pack_start(info, False, False, 16)
        return box

    def on_theme_changed(self, combo):
        theme = combo.get_active_id()
        self.app.cfg.set("theme", theme)
        self._apply_theme(theme)

    def on_toggle_theme(self, button):
        current = self.app.cfg.get("theme", "system")
        next_t = {"system": "light", "light": "dark", "dark": "system"}[current]
        self.app.cfg.set("theme", next_t)
        if hasattr(self, "theme_combo"):
            self.theme_combo.set_active_id(next_t)
        self._apply_theme(next_t)

    def _apply_theme(self, theme: str):
        settings = Gtk.Settings.get_default()
        if theme == "dark":
            settings.set_property("gtk-application-prefer-dark-theme", True)
        elif theme == "light":
            settings.set_property("gtk-application-prefer-dark-theme", False)

    def launch_app(self, record):
        backend = self.app.backends.get(record.backend)
        if not backend:
            self._show_msg("No backend", f"Backend '{record.backend}' not available.")
            return
        result = backend.launch(record)
        if result.success:
            self.app.db.record_launch(record.id)
        else:
            self._show_msg("Launch failed", result.message + (f"\n{result.error}" if result.error else ""))

    def uninstall_app(self, record):
        dialog = Gtk.MessageDialog(
            parent=self,
            flags=0,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=f"Uninstall {record.name}?",
        )
        dialog.format_secondary_text(
            "This will remove the application from UAR and delete its Wine prefix (if any). "
            "User data inside the prefix may be lost."
        )
        response = dialog.run()
        dialog.destroy()
        if response != Gtk.ResponseType.YES:
            return
        backend = self.app.backends.get(record.backend)
        if backend:
            backend.uninstall(record)
        self.app.integrator.remove_launcher(record)
        self.app.db.remove(record.id)
        self.refresh_library()
        self.refresh_home()

    def _show_msg(self, title, text):
        dialog = Gtk.MessageDialog(
            parent=self, flags=0,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text=title,
        )
        dialog.format_secondary_text(text)
        dialog.run()
        dialog.destroy()
