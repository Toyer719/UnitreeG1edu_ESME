#!/usr/bin/env python3
import csv, sys
from math import sin, cos, pi, hypot
from pathlib import Path
from xml.etree import ElementTree
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy
from nav_msgs.msg import Odometry
from sensor_msgs.msg import JointState
from visualization_msgs.msg import Marker, MarkerArray


def make_marker(idx, kind, x, y, z, size, color, frame="map"):
    m = Marker()
    m.header.frame_id = frame
    m.frame_locked = frame != "map"
    m.type, m.id = kind, idx
    m.pose.position.x, m.pose.position.y, m.pose.position.z = float(x), float(y), float(z)
    m.pose.orientation.w = 1.0
    m.scale.x = m.scale.y = float(size)
    m.scale.z = float(size) if kind == Marker.TEXT_VIEW_FACING else 0.03
    m.color.r, m.color.g, m.color.b = [v / 255.0 for v in color]
    m.color.a = 1.0
    return m


def main():
    rclpy.init()
    node = Node("g1_display")
    sim = Path(__file__).resolve().parent
    mesh_uri = Path(sys.argv[1]).as_uri() if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else (sim / "school.stl").as_uri()
    urdf = sim / "g1/g1.urdf"
    joints = [j.get("name") for j in ElementTree.parse(urdf).findall("joint[@type='revolute']")]
    pub_j = node.create_publisher(JointState, "/joint_states", 10)
    qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
    pub_r2d = node.create_publisher(MarkerArray, "/rooms", qos)
    pub_r3d = node.create_publisher(MarkerArray, "/rooms_3d", qos)
    pub_w = node.create_publisher(Marker, "/walls", qos)

    wall = make_marker(0, Marker.MESH_RESOURCE, 0, 0, 0.01, 1.0, (124, 152, 173))
    wall.scale.x = 1.0
    wall.scale.y = 1.0
    wall.scale.z = 0.45
    wall.color.a = 0.92
    wall.mesh_resource = mesh_uri
    pub_w.publish(wall)

    m2d, m3d = [], []
    short = {"WC-Ouest": "WC", "WC-Est": "WC", "Poubelles": "Poub.", "Salle.Info": "Info", "Mag.Info": "Mag.I"}
    light = {"WC-Ouest", "WC-Est", "LT", "Menage", "Poubelles", "Transfo", "TGBT"}
    with (sim / "rooms.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            name = r["room"]
            label = short.get(name, name)
            sz = 1.55 if name.startswith("M0") else (1.20 if len(name) <= 4 else 0.85)
            is_start = r["point"] == "start"
            dot_col = (0, 150, 99) if is_start else (238, 110, 24)
            dot_sz = 0.85 if is_start else 0.44

            t2 = make_marker(len(m2d), Marker.TEXT_VIEW_FACING, r["label_x"], r["label_y"], 0.12, sz, (10, 65, 101))
            t2.text = label
            if name in light:
                t2.color.r = t2.color.g = t2.color.b = 1.0
            m2d.append(t2)
            m2d.append(make_marker(len(m2d), Marker.CYLINDER, r["goal_x"], r["goal_y"], 0.02, dot_sz, dot_col))

            t3 = make_marker(len(m3d), Marker.TEXT_VIEW_FACING, r["label_x"], r["label_y"], 1.55, sz * 0.95, (255, 246, 200))
            t3.text = label
            m3d.append(t3)
            m3d.append(make_marker(len(m3d), Marker.CYLINDER, r["goal_x"], r["goal_y"], 0.05, dot_sz, dot_col))

    pub_r2d.publish(MarkerArray(markers=m2d))
    pub_r3d.publish(MarkerArray(markers=m3d))

    state = {"phase": 0.0, "prev": None}

    def on_odom(od):
        p = od.pose.pose.position
        if state["prev"]:
            state["phase"] += min(0.05, hypot(p.x - state["prev"].x, p.y - state["prev"].y)) * pi / 0.36
        state["prev"] = p
        walk = min(1.0, abs(od.twist.twist.linear.x) / 0.35)
        pos = {}
        for side, sign in [("left", 1), ("right", -1)]:
            s = sign * sin(state["phase"]) * walk
            k = walk * 0.38 * max(0.0, sign * cos(state["phase"])) ** 2
            for part, val in [("hip_pitch", -0.29 * s - 0.5 * k), ("knee", k),
                              ("ankle_pitch", 0.29 * s - 0.5 * k), ("shoulder_pitch", 0.24 * s),
                              ("shoulder_roll", sign * 0.102), ("elbow", 1.42 - 0.08 * walk)]:
                pos[f"{side}_{part}_joint"] = val
        pub_j.publish(JointState(header=od.header, name=joints, position=[pos.get(j, 0.0) for j in joints]))

    node.create_subscription(Odometry, "/odom", on_odom, 5)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if rclpy.ok():
            node.destroy_node()
            rclpy.shutdown()


if __name__ == "__main__":
    main()
