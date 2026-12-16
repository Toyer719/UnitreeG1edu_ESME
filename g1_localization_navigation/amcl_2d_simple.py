import numpy as np
import matplotlib.pyplot as plt

np.random.seed(42)

N = 1000
x = np.random.uniform(0.0, 10.0, N)
y = np.random.uniform(0.0, 10.0, N)
theta = np.random.uniform(0.0, 2 * np.pi, N)

rx, ry, rtheta = 1.2, 1.2, 0.35
arucos = [(8.0, 5.0), (2.0, 8.0), (8.5, 8.5)]

for step in range(10):
    cmd_move = 0.65
    cmd_turn = 0.08

    rtheta = rtheta + cmd_turn + np.random.normal(0.0, 0.03)
    real_move = cmd_move + np.random.normal(0.0, 0.08)
    rx = rx + real_move * np.cos(rtheta)
    ry = ry + real_move * np.sin(rtheta)

    theta = theta + cmd_turn + np.random.normal(0.0, 0.10, N)
    move = cmd_move + np.random.normal(0.0, 0.15, N)
    x = x + move * np.cos(theta)
    y = y + move * np.sin(theta)

    w = np.ones(N)
    for ax, ay in arucos:
        meas_d = np.sqrt((ax - rx) ** 2 + (ay - ry) ** 2) + np.random.normal(0.0, 0.12)
        meas_a = np.arctan2(ay - ry, ax - rx) - rtheta + np.random.normal(0.0, 0.06)

        pred_d = np.sqrt((ax - x) ** 2 + (ay - y) ** 2)
        pred_a = np.arctan2(ay - y, ax - x) - theta

        err_d = pred_d - meas_d
        err_a = np.arctan2(np.sin(pred_a - meas_a), np.cos(pred_a - meas_a))

        w = w * np.exp(-(err_d ** 2) / (2 * 0.40 ** 2))
        w = w * np.exp(-(err_a ** 2) / (2 * 0.25 ** 2))

    w = w + 1e-12
    if np.mean(w) < 0.001:
        x[:100] = np.random.uniform(0.0, 10.0, 100)
        y[:100] = np.random.uniform(0.0, 10.0, 100)
        theta[:100] = np.random.uniform(0.0, 2 * np.pi, 100)

    w = w / np.sum(w)
    idx = np.random.choice(N, size=N, p=w)
    x, y, theta = x[idx], y[idx], theta[idx]

    est_x = np.mean(x)
    est_y = np.mean(y)
    est_theta = np.arctan2(np.mean(np.sin(theta)), np.mean(np.cos(theta)))
    pos_err = np.sqrt((est_x - rx) ** 2 + (est_y - ry) ** 2)
    ang_err = abs(np.degrees(np.arctan2(np.sin(est_theta - rtheta), np.cos(est_theta - rtheta))))
    print(f"Étape {step + 1:2d} | Vrai : ({rx:.2f}, {ry:.2f}) | Estimé : ({est_x:.2f}, {est_y:.2f}) | Err : {pos_err:.2f} m, {ang_err:.1f}°")

plt.scatter(x, y, s=10, alpha=0.35, label="Particules (N=1000)")
plt.scatter([a[0] for a in arucos], [a[1] for a in arucos], s=90, marker="^", c="orange", label="Marqueurs ArUco")
plt.scatter([rx], [ry], s=100, c="green", label="Vrai robot")
plt.scatter([est_x], [est_y], s=100, marker="x", c="red", label="Position estimée")
plt.xlim(0, 10)
plt.ylim(0, 10)
plt.grid(True)
plt.legend()
plt.title(f"AMCL 2D simple – Erreur finale : {pos_err:.2f} m")
plt.xlabel("X (m)")
plt.ylabel("Y (m)")
plt.show()
