"""Integration test with isolated HOME and mocked networking commands."""
import os
from pathlib import Path
import tempfile
import time
from gui import Gtk, GLib, Window


def wait(check):
    end = time.monotonic() + 8
    while not check():
        GLib.MainContext.default().iteration(False)
        time.sleep(.005)
        assert time.monotonic() < end, "Timeout"


def click(key):
    window.buttons[key].emit("clicked")
    wait(lambda: not window.running)


def respond(response):
    dialog = next(w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.MessageDialog))
    dialog.response(response)
    wait(lambda: not window.running)


with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    config = home / ".config/netdiag"
    config.mkdir(parents=True)
    (config / "config.toml").write_text('system=["demo.service"]\nuser=["test.service"]\n')
    for cmd in "sudo systemctl ip nmcli resolvectl gsettings ps ss".split():
        script = home / cmd
        script.write_text("""#!/bin/sh
echo "$@" >> "$HOME/events"
echo "demo $*"
if [ "$1" = "-A" ] && [ -f "$HOME/deny" ]; then exit 1; fi
exit 0
""")
        script.chmod(0o700)
    app = Gtk.Application()
    app.register()
    os.environ.update(HOME=tmp, PATH=tmp, XDG_RUNTIME_DIR=tmp)
    window = Window(app)
    window.present()
    wait(lambda: not window.running)
    assert window.buf.get_char_count()
    window.copy.emit("clicked")
    assert window.copy.get_label() == "Скопировано"
    window.clear.emit("clicked")
    assert not window.buf.get_char_count()
    click("full")
    assert "nft list ruleset" in (home / "events").read_text()
    click("plan")
    click("off")
    respond(Gtk.ResponseType.CANCEL)
    assert "stop " not in (home / "events").read_text()
    (home / "deny").touch()
    click("off")
    respond(Gtk.ResponseType.OK)
    assert window.status.has_css_class("error")
    assert not (home / "netdiag.paused").exists()
    (home / "deny").unlink()
    click("off")
    respond(Gtk.ResponseType.OK)
    assert (home / "netdiag.paused").exists()
    click("restore")
    assert not (home / "netdiag.paused").exists()
    events = (home / "events").read_text()
    for unit in ["demo.service", "test.service"]:
        assert "stop " + unit in events and "start " + unit in events
    window.destroy()
    print("OK")
