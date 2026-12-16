import numpy as np

x = np.random.uniform(0, 10, 500)
robot = 1.0
aruco = 10.0

for step in range(5):
    robot = robot + 1.0 + np.random.normal(0, 0.05)
    x = x + 1.0 + np.random.normal(0, 0.1, 500)

    measured = (aruco - robot) + np.random.normal(0, 0.2)
    error = (aruco - x) - measured
    w = np.exp(-(error ** 2) / (2 * 0.5 ** 2)) + 1e-12

    w_norm = w / np.sum(w)
    idx = np.random.choice(500, size=500, p=w_norm)
    x = x[idx]

    if np.mean(w) < 0.01:
        x[:50] = np.random.uniform(0, 10, 50)

    print(f"Étape {step + 1} | Vrai : {robot:.2f} m | Estimé : {np.mean(x):.2f} m | Err : {abs(np.mean(x) - robot):.2f} m")
