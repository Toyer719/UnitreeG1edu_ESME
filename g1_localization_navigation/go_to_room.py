import math
import sys
import rclpy
from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator

rooms = {
    "Accueil": (18.82, 16.99, 0.00),
    "M01": (41.38, 19.43, 1.55),
    "M02": (46.58, 15.93, 1.55),
    "M03": (75.83, 5.17, -1.55),
    "M04": (53.73, 13.43, -1.54),
    "M05": (59.67, 13.43, -1.57),
    "M06": (69.92, 13.38, -1.59),
    "M07": (67.78, 15.68, 1.59),
    "M08": (47.77, 15.88, 1.57),
    "M0A": (12.68, 13.68, -1.54),
    "M0B": (19.43, 13.57, -1.60),
    "B00": (22.12, 21.62, 1.60),
    "B1": (31.32, 3.98, -3.11),
    "B2": (36.23, 5.67, -1.57),
    "B3": (37.58, 5.67, -1.55),
    "B4": (40.83, 5.62, -1.60),
    "B5": (46.08, 5.41, -1.60),
    "B6": (46.38, 5.81, -0.03),
    "B7": (42.42, 6.12, 1.57),
    "B8": (41.23, 14.68, -1.55),
    "B9": (43.98, 14.68, -1.54),
    "B10": (47.88, 14.62, -1.59),
    "B11": (83.58, 4.92, -1.57),
    "B12": (84.17, 12.62, -0.01),
    "B13": (84.28, 15.62, -0.03),
    "B14": (84.28, 16.98, -0.03),
    "B15": (84.33, 20.32, -0.01),
    "B16": (83.78, 21.70, 1.57),
    "B17": (39.17, 15.12, 1.57),
    "B18": (22.77, 21.68, 0.02),
    "SDR1": (44.42, 6.12, 1.60),
    "Atelier": (71.78, 15.62, 1.54),
    "Magasin": (79.17, 14.62, 1.54),
    "Mag.Info": (83.62, 21.25, 3.11),
    "Salle.Info": (83.92, 16.38, 3.12),
    "Repro": (28.12, 22.82, 3.14),
    "Rgt": (28.07, 26.52, 3.12),
    "Bureau": (30.27, 14.57, -1.59),
    "Gardien": (16.18, 18.48, -3.11),
    "Attente": (34.98, 12.97, -1.56),
    "WC-Ouest": (33.98, 15.93, 1.54),
    "WC-Est": (84.08, 6.88, 0.03),
    "Menage": (76.47, 7.62, -0.03),
    "Poubelles": (51.88, 13.43, -1.54),
    "TGBT": (84.78, 8.18, 0.02),
    "LT": (83.62, 7.38, -3.11),
    "Transfo": (84.03, 5.17, 0.03),
}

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

print("\nTrajet terminé !")
rclpy.shutdown()
