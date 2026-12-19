import os
from pathlib import Path
import subprocess
import threading
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib, Gdk

ROOT = Path(__file__).resolve().parent
ACTIONS = {"off": "Отключить", "restore": "Восстановить"}


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="netdiag", decorated=False, resizable=False)
        self.running = False
        css = Gtk.CssProvider()
        css.load_from_path(str(ROOT / "style.css"))
        Gtk.StyleContext.add_provider_for_display(self.get_display(), css, 800)
        layout = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_child(layout)
        header = Gtk.Box(spacing=9)
        header.add_css_class("header")
        logo = Gtk.Image.new_from_file(str(ROOT / "netdiag.svg"))
        logo.set_pixel_size(24)
        header.append(logo)
        header.append(Gtk.Label(label="netdiag", hexpand=True, xalign=0))
        self.close_button = Gtk.Button(icon_name="window-close-symbolic", tooltip_text="Закрыть")
        self.close_button.add_css_class("close")
        self.close_button.connect("clicked", lambda *_: self.close())
        header.append(self.close_button)
        layout.append(Gtk.WindowHandle(child=header))

        row = Gtk.Box(spacing=10, homogeneous=True)
        row.add_css_class("controls")
        layout.append(row)
        self.buttons = {}
        for key, title in ACTIONS.items():
            button = Gtk.Button(label=title)
            button.add_css_class(key)
            button.connect("clicked", lambda _, k=key: self.start("plan" if k == "off" else k))
            row.append(button)
            self.buttons[key] = button
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.key_pressed)
        self.add_controller(keys)
        self.connect("close-request", lambda *_: self.running)

    def key_pressed(self, controller, key, code, mods):
        if key == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    def start(self, mode):
        if self.running:
            return
        self.running = True
        self.close_button.set_sensitive(False)
        for button in self.buttons.values():
            button.set_sensitive(False)
        threading.Thread(target=self.worker, args=(mode,), daemon=True).start()

    def worker(self, mode):
        try:
            result = subprocess.run([str(ROOT / "netdiag"), mode], stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, errors="replace",
                                    env=dict(os.environ, NETDIAG_GUI="1"))
            rc, output = result.returncode, result.stdout.strip()
        except OSError as exc:
            rc, output = 1, str(exc)
        GLib.idle_add(self.finish, mode, rc, output)

    def finish(self, mode, rc, output):
        self.running = False
        self.close_button.set_sensitive(True)
        for button in self.buttons.values():
            button.set_sensitive(True)
        if rc or mode == "plan":
            dialog = Gtk.MessageDialog(transient_for=self, modal=True,
                                       text="Ошибка" if rc else "Отключить сетевые службы?",
                                       secondary_text=output if rc else output +
                                       "\nСвязь может прерваться. VPN подключается вручную.")
            dialog.add_button("Закрыть" if rc else "Отмена", Gtk.ResponseType.CANCEL)
            if not rc:
                dialog.add_button("Отключить", Gtk.ResponseType.OK).add_css_class("off")
            dialog.set_default_response(Gtk.ResponseType.CANCEL)
            dialog.connect("response", self.confirm)
            dialog.present()
        else:
            button = self.buttons[mode]
            button.add_css_class("done")
            GLib.timeout_add(1300, lambda: button.remove_css_class("done"))

    def confirm(self, dialog, response):
        dialog.destroy()
        if response == Gtk.ResponseType.OK:
            self.start("off")


if __name__ == "__main__":
    app = Gtk.Application(application_id="io.github.naghti.netdiag")
    app.connect("activate", lambda a: (a.get_active_window() or Window(a)).present())
    app.run()
