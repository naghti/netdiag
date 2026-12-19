import os
from pathlib import Path
import subprocess
import threading
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib, Gdk

ROOT = Path(__file__).resolve().parent
ACTIONS = {
    "show": ("Обзор сети", "network-wired-symbolic"),
    "full": ("Полная диагностика", "system-search-symbolic"),
    "plan": ("План отключения", "view-list-symbolic"),
    "off": ("Отключить", "system-shutdown-symbolic"),
    "restore": ("Восстановить", "edit-undo-symbolic"),
}


def label(text, style):
    widget = Gtk.Label(label=text, xalign=0)
    widget.add_css_class(style)
    return widget


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="netdiag", default_width=900, default_height=580)
        self.set_icon_name("io.github.naghti.netdiag")
        css = Gtk.CssProvider()
        css.load_from_path(str(ROOT / "style.css"))
        Gtk.StyleContext.add_provider_for_display(self.get_display(), css, 800)
        bar = Gtk.HeaderBar()
        bar.set_title_widget(Gtk.Label())
        logo = Gtk.Image.new_from_file(str(ROOT / "netdiag.svg"))
        logo.set_pixel_size(30)
        logo.set_margin_start(10)
        logo.set_margin_end(6)
        bar.pack_start(logo)
        bar.pack_start(label("netdiag", "brand"))
        self.set_titlebar(bar)
        body = Gtk.Box()
        self.set_child(body)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        side.add_css_class("sidebar")
        body.append(side)
        self.buttons = {}
        for key, (title, icon) in ACTIONS.items():
            if key in ("show", "off"):
                side.append(label("ДИАГНОСТИКА" if key == "show" else "УПРАВЛЕНИЕ", "section"))
            row = Gtk.Box(spacing=12)
            row.append(Gtk.Image.new_from_icon_name(icon))
            row.append(Gtk.Label(label=title))
            button = Gtk.Button(child=row)
            button.add_css_class("nav")
            if key == "off":
                button.add_css_class("danger")
            button.connect("clicked", lambda _, k=key: self.start(k, preview=k == "off"))
            side.append(button)
            self.buttons[key] = button
        side.append(Gtk.Box(vexpand=True))
        self.status = label("", "status")
        side.append(self.status)
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, hexpand=True)
        panel.add_css_class("main")
        body.append(panel)
        self.heading = label("", "title")
        self.command = label("", "command")
        panel.append(self.heading)
        panel.append(self.command)
        self.scroll = Gtk.ScrolledWindow(vexpand=True, min_content_width=340, min_content_height=180)
        self.scroll.add_css_class("console")
        self.view = Gtk.TextView(editable=False, cursor_visible=False, monospace=True,
                                 pixels_below_lines=4, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.buf = self.view.get_buffer()
        self.scroll.set_child(self.view)
        panel.append(self.scroll)
        footer = Gtk.Box(spacing=8)
        self.copy = Gtk.Button(label="Копировать")
        self.copy.connect("clicked", self.copy_text)
        footer.append(self.copy)
        footer.append(Gtk.Box(hexpand=True))
        self.clear = Gtk.Button(label="Очистить")
        self.clear.connect("clicked", lambda *_: self.buf.set_text(""))
        footer.append(self.clear)
        panel.append(footer)
        self.running = False
        self.connect("close-request", lambda *_: self.running)
        self.start("show")

    def copy_text(self, *_):
        self.get_clipboard().set(self.buf.get_text(*self.buf.get_bounds(), False))
        self.copy.set_label("Скопировано")
        GLib.timeout_add(1600, lambda: self.copy.set_label("Копировать"))

    def start(self, key, preview=False):
        if self.running:
            return
        self.running = True
        mode = "plan" if preview else key
        self.heading.set_text(ACTIONS[mode][0])
        self.command.set_text("$ netdiag" + ("" if mode == "show" else " " + mode))
        self.buf.set_text("")
        self.status.set_css_classes(["status", "busy"])
        self.status.set_text("●  Выполняется…")
        self.clear.set_sensitive(False)
        for k, button in self.buttons.items():
            button.set_sensitive(False)
            button.remove_css_class("selected")
            if k == mode:
                button.add_css_class("selected")
        threading.Thread(target=self.worker, args=(mode, preview), daemon=True).start()

    def worker(self, mode, preview):
        try:
            proc = subprocess.Popen([str(ROOT / "netdiag"), mode], stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, errors="replace",
                                    env=dict(os.environ, NETDIAG_GUI="1", PYTHONUNBUFFERED="1"))
            with proc.stdout:
                for data in proc.stdout:
                    GLib.idle_add(self.append, data)
            rc = proc.wait()
        except OSError as exc:
            GLib.idle_add(self.append, str(exc))
            rc = 1
        GLib.idle_add(self.finish, rc, preview)

    def append(self, text):
        self.buf.insert(self.buf.get_end_iter(), text)

    def finish(self, rc, preview):
        self.running = False
        self.status.set_css_classes(["status", "error"] if rc else ["status"])
        self.status.set_text("●  Ошибка" if rc else "●  Готово")
        for button in [*self.buttons.values(), self.clear]:
            button.set_sensitive(True)
        if preview and not rc:
            dialog = Gtk.MessageDialog(transient_for=self, modal=True, text="Отключить сетевые службы?",
                                       secondary_text=self.buf.get_text(*self.buf.get_bounds(), False)
                                       + "\nСвязь с приложениями может прерваться. VPN придётся подключить вручную.")
            dialog.add_button("Отмена", Gtk.ResponseType.CANCEL)
            dialog.add_button("Отключить", Gtk.ResponseType.OK).add_css_class("danger")
            dialog.set_default_response(Gtk.ResponseType.CANCEL)
            dialog.connect("response", self.confirm)
            dialog.present()

    def confirm(self, dialog, response):
        dialog.destroy()
        if response == Gtk.ResponseType.OK:
            self.start("off")


if __name__ == "__main__":
    app = Gtk.Application(application_id="io.github.naghti.netdiag")
    app.connect("activate", lambda a: (a.get_active_window() or Window(a)).present())
    app.run()
