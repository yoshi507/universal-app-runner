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
from src.ui.install_flow import InstallFlowMixin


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


class MainWindow(InstallFlowMixin, Gtk.ApplicationWindow):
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

        actions = Gtk.Box(spacing=12)
        install_btn = Gtk.Button(label="Install an Application")
        install_btn.connect("clicked", lambda b: self.stack.set_visible_child_name("install"))
        actions.pack_start(install_btn, False, False, 0)
        box.pack_start(actions, False, False, 8)

        self.home_backend_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.pack_start(Gtk.Label(label="Backend status", xalign=0), False, False, 0)
        box.pack_start(self.home_backend_box, False, False, 0)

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
            label.set_markup(
                f"{icon} <b>{GLib.markup_escape_text(st.name)}</b> — "
                f"{GLib.markup_escape_text(st.message)}"
            )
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
        refresh_android = Gtk.Button(label="Refresh Android apps")
        refresh_android.set_tooltip_text(
            "Import apps already installed in Waydroid, by package name"
        )
        refresh_android.connect("clicked", lambda b: self.refresh_android_apps())
        header.pack_end(refresh_android, False, False, 0)
        android_ui = Gtk.Button(label="Open Android UI")
        android_ui.set_tooltip_text("Open the full Android interface (waydroid show-full-ui)")
        android_ui.connect("clicked", lambda b: self.open_android_ui())
        header.pack_end(android_ui, False, False, 0)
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
                subtitle = f"{rec.platform} · {rec.backend} · {rec.status}"
                package = (rec.settings or {}).get("package_name")
                if rec.backend == "waydroid":
                    subtitle += f" · {package or 'package unknown'}"
                name.set_markup(
                    f"<b>{GLib.markup_escape_text(rec.name)}</b>\n"
                    f"{GLib.markup_escape_text(subtitle)}"
                )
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
            if result.error_code:
                # e.g. direct launch failed and the full Android UI opened
                # instead, or the package name is unknown: say so plainly.
                self._show_msg(
                    "Opened Android UI",
                    result.message + (f"\n\n{result.error}" if result.error else ""),
                )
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
        if record.backend == "waydroid":
            package = (record.settings or {}).get("package_name") or record.launch_command
            detail = (
                f"This removes {package or record.name} from Waydroid "
                "(waydroid app remove) and from your UAR library. "
                "Android app data for it will be deleted."
            )
        else:
            detail = (
                "This will remove the application from UAR and delete its Wine prefix (if any). "
                "User data inside the prefix may be lost."
            )
        dialog.format_secondary_text(detail)
        response = dialog.run()
        dialog.destroy()
        if response != Gtk.ResponseType.YES:
            return
        backend = self.app.backends.get(record.backend)
        result = backend.uninstall(record) if backend else None
        if result is not None and not result.success:
            # Do not silently drop the library record when the real
            # uninstall failed; let the user choose library-only removal.
            dialog = Gtk.MessageDialog(
                parent=self,
                flags=0,
                message_type=Gtk.MessageType.WARNING,
                buttons=Gtk.ButtonsType.YES_NO,
                text=f"Could not uninstall {record.name}",
            )
            dialog.format_secondary_text(
                result.message
                + (f"\n\n{result.error}" if result.error else "")
                + "\n\nRemove it from the UAR library anyway? "
                "The app itself will stay installed."
            )
            response = dialog.run()
            dialog.destroy()
            if response != Gtk.ResponseType.YES:
                return
        self.app.integrator.remove_launcher(record)
        self.app.db.remove(record.id)
        self.refresh_library()
        self.refresh_home()

    def open_android_ui(self):
        backend = self.app.backends.get("waydroid")
        if not backend or not hasattr(backend, "show_full_ui"):
            self._show_msg("Waydroid unavailable", "The Waydroid backend is not available.")
            return
        result = backend.show_full_ui()
        if not result.success:
            self._show_msg(
                "Could not open Android UI",
                result.message + (f"\n\n{result.error}" if result.error else ""),
            )

    def refresh_android_apps(self):
        """Import apps already installed in Waydroid, keyed by package name."""
        backend = self.app.backends.get("waydroid")
        if not backend or not hasattr(backend, "list_apps"):
            self._show_msg("Waydroid unavailable", "The Waydroid backend is not available.")
            return
        apps, err = backend.list_apps()
        if err is not None:
            self._show_msg(
                "Could not list Android apps",
                err.message + (f"\n\n{err.error}" if err.error else ""),
            )
            return
        existing = self.app.db.list_all()
        by_package = {}
        legacy_by_name = {}
        for rec in existing:
            if rec.backend != "waydroid":
                continue
            package = (rec.settings or {}).get("package_name") or rec.launch_command
            if package and "." in package and " " not in package:
                by_package[package] = rec
            else:
                legacy_by_name[rec.name.strip().lower()] = rec
        imported = updated = skipped = 0
        for app in apps:
            if app.package_name in by_package:
                skipped += 1
                continue
            legacy = legacy_by_name.get(app.name.strip().lower())
            if legacy is not None:
                # Repair a legacy display-name record in place.
                legacy.name = app.name
                legacy.launch_command = app.package_name
                legacy.settings = {
                    **(legacy.settings or {}),
                    "package_name": app.package_name,
                    "categories": app.categories,
                }
                legacy.notes = f"Android package {app.package_name}, installed via Waydroid."
                self.app.db.add(legacy)
                try:
                    self.app.integrator.create_launcher(legacy)
                except Exception:
                    pass
                updated += 1
                continue
            from src.database.db import ApplicationRecord
            import uuid as _uuid

            record = ApplicationRecord(
                id=str(_uuid.uuid5(_uuid.NAMESPACE_URL, f"waydroid:{app.package_name}")),
                name=app.name,
                platform="android",
                backend="waydroid",
                install_path="",
                launch_command=app.package_name,
                status="installed",
                settings={"package_name": app.package_name, "categories": app.categories},
                notes=f"Android package {app.package_name} (discovered in Waydroid).",
            )
            self.app.db.add(record)
            try:
                self.app.integrator.create_launcher(record)
            except Exception:
                pass
            imported += 1
        self.refresh_library()
        self.refresh_home()
        self._show_msg(
            "Android apps refreshed",
            f"Found {len(apps)} Android app(s) in Waydroid.\n"
            f"Imported: {imported} · Updated: {updated} · Already in library: {skipped}",
        )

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
