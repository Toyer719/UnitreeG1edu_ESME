#!/usr/bin/env python3
import csv, os, signal, subprocess, threading
from pathlib import Path
import rclpy
from rclpy.node import Node
from action_msgs.srv import CancelGoal
from geometry_msgs.msg import Twist
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

SIM = Path(__file__).resolve().parent
ROOT = SIM.parent

rooms = []
with (SIM / "rooms.csv").open(encoding="utf-8") as f:
    for r in csv.DictReader(f):
        rooms.append(r["room"])

rclpy.init()
ros_node = Node("room_menu_ui")
pub_stop = ros_node.create_publisher(Twist, "/cmd_vel", 10)
cli_cancel = ros_node.create_client(CancelGoal, "/navigate_to_pose/_action/cancel_goal")
threading.Thread(target=rclpy.spin, args=(ros_node,), daemon=True).start()

proc = {"p": None}

win = Gtk.Window(title="Choisir une salle – Rémi (ESME)")
win.set_default_size(300, 165)
win.set_border_width(12)
win.set_keep_above(True)
win.move(1050, 50)

box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
win.add(box)

lbl = Gtk.Label()
lbl.set_markup("<b>ESME · Rémi (G1 EDU)</b>\nChoisissez une salle :")
lbl.set_xalign(0)
box.pack_start(lbl, False, False, 0)

combo = Gtk.ComboBoxText()
for name in rooms:
    combo.append_text(name)
combo.set_active(rooms.index("M06") if "M06" in rooms else 0)
box.pack_start(combo, False, False, 0)

row = Gtk.Box(spacing=8)
btn_go = Gtk.Button(label="Démarrer")
btn_stop = Gtk.Button(label="Arrêter")
row.pack_start(btn_go, True, True, 0)
row.pack_start(btn_stop, True, True, 0)
box.pack_start(row, False, False, 0)

status = Gtk.Label(label="Prêt – sélectionnez une salle")
status.set_xalign(0)
box.pack_start(status, False, False, 0)

def stop_walk(_btn=None):
    if proc["p"] and proc["p"].poll() is None:
        try:
            os.killpg(proc["p"].pid, signal.SIGINT)
        except Exception:
            pass
    if cli_cancel.service_is_ready():
        cli_cancel.call_async(CancelGoal.Request())
    pub_stop.publish(Twist())
    GLib.idle_add(status.set_text, "Arrêté")

def start_walk(_btn):
    stop_walk()
    room = combo.get_active_text()
    status.set_text(f"Départ vers {room}…")
    p = subprocess.Popen(["python3", "-u", str(ROOT / "go_to_room.py"), room],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    proc["p"] = p
    def watch():
        for line in p.stdout:
            s = line.strip().split("\r")[-1]
            if s:
                GLib.idle_add(status.set_text, s[:44])
    threading.Thread(target=watch, daemon=True).start()

def on_close(*_):
    stop_walk()
    if rclpy.ok():
        ros_node.destroy_node()
        rclpy.shutdown()
    Gtk.main_quit()

btn_go.connect("clicked", start_walk)
btn_stop.connect("clicked", stop_walk)
win.connect("destroy", on_close)
win.show_all()
Gtk.main()
