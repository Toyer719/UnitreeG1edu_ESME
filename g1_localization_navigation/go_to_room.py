import csv
import math
import sys
from pathlib import Path
import rclpy
from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult

# Coordonnées des salles : la même source que le menu (sim_files/room_menu.py)
with (Path(__file__).resolve().parent / "sim_files" / "rooms.csv").open(encoding="utf-8") as f:
    rooms = {r["room"]: (float(r["goal_x"]), float(r["goal_y"]), float(r["yaw"])) for r in csv.DictReader(f)}

if len(sys.argv) > 1:
    name = sys.argv[1]
else:
    print("Salles disponibles :", ", ".join(rooms.keys()))
    name = input("Nom de la salle (ex. M06, Bureau, Atelier) : ").strip()

if name not in rooms:
    print("Salle inconnue :", name)
    sys.exit(1)

x, y, yaw = rooms[name]

rclpy.init()
nav = BasicNavigator()
print("Attente de Nav2...")
nav.waitUntilNav2Active(localizer="bt_navigator")

goal = PoseStamped()
goal.header.frame_id = "map"
goal.pose.position.x = x
goal.pose.position.y = y
goal.pose.orientation.z = math.sin(yaw / 2.0)
goal.pose.orientation.w = math.cos(yaw / 2.0)

print(f"Départ vers {name} (x={x}, y={y})...")
nav.goToPose(goal)

while not nav.isTaskComplete():
    fb = nav.getFeedback()
    if fb:
        print(f"En route vers {name} – reste {fb.distance_remaining:.1f} m   ", end="\r")

print("\nTrajet terminé !" if nav.getResult() == TaskResult.SUCCEEDED else "\nTrajet échoué ou annulé.")
rclpy.shutdown()
