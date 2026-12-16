#!/usr/bin/env python3
"""G1 只读标定录包。用法：python3 record_calib.py 0.80m 或 aruco_0.50m --cam"""
import argparse
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime

ROOT = Path(__file__).resolve().parent
IMAGE = "/camera_tete/image/compressed"
CLOUD = "/utlidar/cloud_livox_mid360"
TF = ("/tf", "/tf_static")
LIDAR = (CLOUD, "/scan", "/points", "/utlidar/imu_livox_mid360", "/lowstate", *TF)
CAMERA = (IMAGE, *TF)
STOP = False


def prepare():
    # 复用本机 Humble 和 Unitree 消息库，只设置本进程环境，不改变网络配置。
    if not os.environ.pop("_G1_CALIB_READY", None):
        overlay = ROOT / ".g1_ros2_humble/local_setup.bash"
        if not overlay.is_file():
            overlay = Path.home() / "g1_paper_bags/.g1_ros2_humble/local_setup.bash"
        os.environ["_G1_CALIB_READY"] = "1"
        os.execv("/bin/bash", ["bash", "-ec", '''
            source /opt/ros/humble/setup.bash
            if [[ -r "$1" ]]; then source "$1"; fi
            shift
            exec /usr/bin/python3 -Bu "$@"
        ''', "calib", str(overlay), str(Path(__file__).resolve()), *sys.argv[1:]])
    env = os.environ
    env.setdefault("RMW_IMPLEMENTATION", "rmw_cyclonedds_cpp")
    link = Path("/sys/class/net/enp130s0/operstate")
    if (env["RMW_IMPLEMENTATION"] == "rmw_cyclonedds_cpp"
            and env.get("ROS_LOCALHOST_ONLY") != "1" and "CYCLONEDDS_URI" not in env
            and link.exists() and link.read_text().strip() == "up"):
        env["CYCLONEDDS_URI"] = ('<CycloneDDS><Domain><General><Interfaces>'
                                '<NetworkInterface name="enp130s0"/>'
                                '</Interfaces></General></Domain></CycloneDDS>')


def wanted(name, kind, cam):
    if name in TF:
        return kind == "tf2_msgs/msg/TFMessage"
    if cam:
        return name == IMAGE and kind == "sensor_msgs/msg/CompressedImage"
    if name not in LIDAR and "scan" not in name.lower():
        return False
    # 例如 /depthimage_to_laserscan/scan 是扫描数据，/scanner/image 是图像。
    if kind in ("sensor_msgs/msg/LaserScan", "sensor_msgs/msg/MultiEchoLaserScan",
                "sensor_msgs/msg/PointCloud2"):
        return True
    return not any(x in (name + "/" + kind).lower()
                   for x in ("image", "compressed", "video", "theora", "h264", "h265"))


def compress_lidar(bag):
    """Humble 单文件 FILE/Zstd 包。校验通过才切换元数据、移除本次临时原件。"""
    import yaml
    meta = bag / "metadata.yaml"
    doc = yaml.safe_load(meta.read_text())
    info = doc["rosbag2_bagfile_information"]
    (filename,) = info["relative_file_paths"]
    db = bag / filename
    packed = db.with_suffix(".db3.zstd")
    for level in ("-1", "-5"):
        subprocess.run(["zstd", "-q", "--single-thread", level, "-f", "-o",
                        str(packed), str(db)], check=True)
        if packed.stat().st_size <= 160_000_000:
            break
    subprocess.run(["zstd", "-qt", str(packed)], check=True)
    info.update(compression_format="zstd", compression_mode="FILE",
                relative_file_paths=[packed.name])
    info["files"][0]["path"] = packed.name
    tmp = bag / "metadata.yaml.tmp"
    tmp.write_text(yaml.safe_dump(doc, sort_keys=False))
    tmp.replace(meta)
    db.unlink()


def record(node, writer, bag, cam, counts):
    import rclpy
    import rosbag2_py
    from rclpy.qos import DurabilityPolicy as D, QoSProfile, ReliabilityPolicy as R
    from rclpy.serialization import deserialize_message
    from rosidl_runtime_py.utilities import get_message

    duration = 20 if cam else 30
    registered = set()
    skipped = empty = 0
    db = next(bag.glob("*.db3")) if cam else None

    def callback(name, cls):
        def receive(data):
            nonlocal skipped, empty
            now = time.monotonic()
            stamp = time.time_ns()
            if STOP or now >= end:
                return
            if name == IMAGE:
                # 按已落盘的总字节数分配 20 秒预算，包含 TF 和 SQLite 开销。
                # 小码率全收，超预算时均匀取帧，保留原始压缩数据，不重编码。
                allowance = max(160_000, len(data) + 65_536) + (now - start) * 940_000
                if db.stat().st_size + len(data) + 4096 > min(allowance, 19_700_000):
                    skipped += 1
                    return
                if not deserialize_message(data, cls).data:
                    empty += 1
                    return
            writer.write(name, data, stamp)
            counts[name] += 1
        return receive

    def discover():
        for name, types in node.get_topic_names_and_types():
            if name in registered or len(types) != 1 or not wanted(name, types[0], cam):
                continue
            kind = types[0]
            pubs = node.get_publishers_info_by_topic(name)
            if not pubs or any(p.topic_type != kind for p in pubs):
                continue
            registered.add(name)
            sticky = all(p.qos_profile.durability == D.TRANSIENT_LOCAL for p in pubs)
            reliable = all(p.qos_profile.reliability == R.RELIABLE for p in pubs)
            qos = QoSProfile(depth=5 if name == IMAGE or "PointCloud" in kind else 64,
                             reliability=R.RELIABLE if reliable else R.BEST_EFFORT,
                             durability=D.TRANSIENT_LOCAL if sticky else D.VOLATILE)
            try:
                cls = get_message(kind)
                node.create_subscription(cls, name, callback(name, cls), qos, raw=True)
            except (ImportError, AttributeError, ValueError, RuntimeError) as exc:
                print(f"跳过无法订阅的话题 {name} ({kind})，{exc}")
                continue
            # 保留静态变换的锁存语义，以便后续读取。
            offered = ""
            if sticky:
                inf = "{sec: 9223372036, nsec: 854775807}"
                offered = (f"- history: 1\n  depth: 64\n  reliability: {int(qos.reliability)}\n"
                           f"  durability: 1\n  deadline: {inf}\n  lifespan: {inf}\n"
                           f"  liveliness: 1\n  liveliness_lease_duration: {inf}\n"
                           "  avoid_ros_namespace_conventions: false\n")
            writer.create_topic(rosbag2_py.TopicMetadata(
                name=name, type=kind, serialization_format="cdr", offered_qos_profiles=offered))
            counts[name] = 0
            print("  已订阅", name)

    discover()
    absent = [name for name in (CAMERA if cam else LIDAR) if name not in counts]
    if absent:
        print("暂未订阅，录制中继续检测", *absent)
    start = time.monotonic()
    end = start + duration
    check = start + 1
    print(f"开始录制 {duration} 秒，可按 Ctrl+C 提前结束并验包。")
    while not STOP and (remaining := end - time.monotonic()) > 0:
        rclpy.spin_once(node, timeout_sec=min(0.1, remaining))
        if time.monotonic() >= check:
            if shutil.disk_usage(ROOT).free < 256 * 1024**2:
                raise RuntimeError("可用空间不足 256 MiB，已提前停止。")
            if check < end:
                discover()  # 接收稍晚上线的传感器和新 scan 话题。
            check += 1
    if cam:
        print(f"图像保留 {counts[IMAGE]} 帧，按容量间隔跳过 {skipped} 帧，空帧 {empty}。")


def verify(bag, counts, cam):
    import yaml
    ok = True
    if not cam and sum(counts.values()):
        try:
            compress_lidar(bag)
        except Exception as exc:
            print("无损压缩未完成，已保留数据。", exc, file=sys.stderr)
            ok = False
    result = subprocess.run(["ros2", "bag", "info", str(bag)])
    if result.returncode:
        print("ros2 bag info 失败，写入时的计数如下。", dict(counts))
        return False
    info = yaml.safe_load((bag / "metadata.yaml").read_text())["rosbag2_bagfile_information"]
    actual = {t["topic_metadata"]["name"]: t["message_count"]
              for t in info["topics_with_message_count"]}
    size = sum(f.stat().st_size for f in bag.iterdir() if f.is_file()) / 1e6
    print(f"本档共 {size:.2f} MB，保存位置 {bag}")
    if size > (20 if cam else 160):
        print("注意：本档超过预计体积，请检查各话题的码率。")
    missing = [n for n in (CAMERA if cam else LIDAR) if n not in actual]
    zero = [n for n in actual if not actual[n]]
    if missing:
        print("未录到的话题", *missing)
    if zero:
        print("零消息话题", *zero)
    if actual != dict(counts) or info["message_count"] != sum(counts.values()):
        print("警告：写入计数与包内元数据不符。")
        return False
    if not any(n > 0 and (t == IMAGE if cam else t in (CLOUD, "/points") or "scan" in t.lower())
               for t, n in actual.items()):
        print("警告：未录到有效的标定图像！" if cam else "警告：没有雷达点云或扫描数据！")
        return False
    return ok


def request_stop(signum, frame):
    global STOP
    STOP = True


def main():
    parser = argparse.ArgumentParser(description="G1 只读录制雷达 30 秒，或压缩相机 20 秒。", allow_abbrev=False)
    parser.add_argument("label", metavar="标签", help="例如 0.80m、1.00m、aruco_0.50m")
    parser.add_argument("--cam", action="store_true", help="只录头部压缩图和 TF")
    args = parser.parse_args()
    label = args.label
    if (not label.strip() or label in (".", "..") or "/" in label or "\\" in label
            or not label.isprintable() or len(label.encode()) > 90):
        parser.error("标签不能为空或包含路径、控制字符，最长 90 字节。")
    prepare()
    import rclpy
    import rosbag2_py
    from rclpy.signals import SignalHandlerOptions

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, request_stop)
    mode = "cam" if args.cam else "lidar"
    bag = ROOT / f"calib_{label}_{mode}_{datetime.now():%Y%m%d_%H%M%S_%f}"
    counts = Counter()
    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node("g1_calib_reader", enable_rosout=False, start_parameter_services=False)
    try:
        print("正在检测 ROS 2 话题…")
        until = time.monotonic() + 2.0
        while not STOP and time.monotonic() < until:
            rclpy.spin_once(node, timeout_sec=0.1)
        if STOP:
            return 130
        if not any(len(k) == 1 and wanted(n, k[0], args.cam) and node.count_publishers(n)
                   for n, k in node.get_topic_names_and_types()):
            sys.exit("没有检测到目标话题的发布端，未创建空包。请检查传感器和 ROS_DOMAIN_ID。")
        writer = rosbag2_py.SequentialWriter()
        writer.open(rosbag2_py.StorageOptions(uri=str(bag), storage_id="sqlite3", max_cache_size=0),
                    rosbag2_py.ConverterOptions("cdr", "cdr"))
        try:
            record(node, writer, bag, args.cam, counts)
        finally:
            writer.close()
    finally:
        node.destroy_node()
        rclpy.shutdown()
        if bag.is_dir():
            ok = verify(bag, counts, args.cam)
    return 130 if STOP else (0 if ok else 1)


if __name__ == "__main__":
    sys.exit(main())
