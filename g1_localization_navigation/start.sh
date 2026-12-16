#!/usr/bin/env bash
set -e
DIR="$(cd -- "$(dirname "$(readlink -f "$0")")" && pwd)"
SIM="$DIR/sim_files"
TMP="$(mktemp -d /tmp/g1_esme_XXXXXX)"
# Fermer uniquement les processus lancés par cette démo.
cleanup() {
    local pid file
    while read -r pid; do
        kill -TERM "$pid" 2>/dev/null || true
    done < <(jobs -pr)
    for file in "$TMP"/*; do
        if [[ -f "$file" || -L "$file" ]]; then unlink "$file"; fi
    done
    rmdir "$TMP"
}
trap cleanup EXIT

MODE="2d"
ROOM=""
for arg in "$@"; do
    case "$arg" in
        2d|3d|all) MODE="$arg" ;;
        *) ROOM="$arg" ;;
    esac
done

source /opt/ros/humble/setup.bash
[[ -f "$HOME/.local/opt/ros-humble-rviz2/setup.bash" ]] && source "$HOME/.local/opt/ros-humble-rviz2/setup.bash"
[[ -x "$HOME/.local/bin/ign" ]] && IGN="$HOME/.local/bin/ign" || IGN="ign"
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=92 IGN_PARTITION=esme_g1_demo IGN_IP=127.0.0.1

ln -s "$SIM" "$TMP/sim"
cp "$DIR/esme_r0.pgm" "$DIR/esme_r0.yaml" "$DIR/nav2_params.yaml" "$TMP/"
sed -e "s|ROOT|$TMP/sim|g" -e "s|START|18.82 16.99 0 0 0 0.0|g" -e "s|SCALE|1 1 1|g" \
    -e "s|HEIGHT|1.28|g" -e "s|CENTER|0.66|g" -e "s|RADIUS|0.30|g" -e "s|LASER|1.36|g" \
    "$SIM/school.sdf" > "$TMP/school.sdf"
sed "s|MESH_ROOT|$TMP/sim/g1|g" "$SIM/g1/g1.urdf" > "$TMP/g1.urdf"

# Le pont fourni utilise la même bibliothèque que la démo, décompressée pour cette session.
xz -dc "$SIM/bridge/lib/libros_gz_bridge.so.xz" > "$TMP/libros_gz_bridge.so"
"$IGN" gazebo -s -r "$TMP/school.sdf" &
LD_LIBRARY_PATH="$TMP:${LD_LIBRARY_PATH:-}" "$SIM/bridge.sh" &
ros2 run tf2_ros static_transform_publisher --z 1.36 --frame-id base_link --child-frame-id g1/base_link/laser --ros-args -p use_sim_time:=true &
ros2 run robot_state_publisher robot_state_publisher "$TMP/g1.urdf" --ros-args -p use_sim_time:=true &

sleep 3
ros2 launch nav2_bringup bringup_launch.py map:="$TMP/esme_r0.yaml" params_file:="$TMP/nav2_params.yaml" use_sim_time:=True use_composition:=False autostart:=True slam:=False &

sleep 6
python3 "$SIM/g1_posture.py" "$TMP/sim/school.stl" --ros-args -p use_sim_time:=true &
(sleep 3 && exec python3 "$SIM/room_menu.py") &

if [[ -n "$ROOM" ]]; then
    (sleep 8 && exec python3 "$DIR/go_to_room.py" "$ROOM") &
fi

if [[ "$MODE" == "3d" ]]; then
    rviz2 -d "$SIM/rviz_3d.rviz" --ros-args -p use_sim_time:=true
elif [[ "$MODE" == "all" ]]; then
    rviz2 -d "$SIM/rviz_3d.rviz" --ros-args -p use_sim_time:=true &
    rviz2 -d "$SIM/rviz_simple.rviz" --ros-args -p use_sim_time:=true
else
    rviz2 -d "$SIM/rviz_simple.rviz" --ros-args -p use_sim_time:=true
fi
