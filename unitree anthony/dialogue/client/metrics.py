"""Mesures légères /proc et GPU Jetson ; mémoire globale inclut la mémoire partagée."""
from collections import deque
from pathlib import Path
import threading
import time


class Metrics:
    def __init__(self, models):
        self.models = models
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.samples = deque(maxlen=600)
        self.previous_cpu = None
        self.latest = {}
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while not self.stop.is_set():
            try:
                self.sample()
            except (OSError, ValueError, IndexError):
                pass
            self.stop.wait(1)

    def sample(self):
        memory = {}
        for line in Path('/proc/meminfo').read_text().splitlines():
            parts = line.split()
            memory[parts[0].rstrip(':')] = int(parts[1]) * 1024
        values = [int(v) for v in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
        total, idle = sum(values), values[3] + values[4]
        cpu = None
        if self.previous_cpu and total > self.previous_cpu[0]:
            cpu = round(100 * (1 - (idle - self.previous_cpu[1]) / (total - self.previous_cpu[0])), 1)
        self.previous_cpu = total, idle
        gpu = None
        try:
            gpu = round(min(100, max(0, int(Path('/sys/devices/gpu.0/load').read_text()) / 10)), 1)
        except (OSError, ValueError):
            pass
        rss = None
        pid = self.models.status().get('pid')
        if pid:
            try:
                for line in Path('/proc/%s/status' % pid).read_text().splitlines():
                    if line.startswith('VmRSS:'):
                        rss = int(line.split()[1]) * 1024
                        break
            except OSError:
                pass
        row = {'time': time.monotonic(), 'cpu_percent': cpu, 'gpu_percent': gpu,
               'ram_total_bytes': memory['MemTotal'],
               'ram_used_bytes': memory['MemTotal'] - memory['MemAvailable'],
               'ram_available_bytes': memory['MemAvailable'],
               'swap_used_bytes': memory['SwapTotal'] - memory['SwapFree'],
               'model_rss_bytes': rss}
        with self.lock:
            self.latest = row
            self.samples.append(row)

    def current(self):
        with self.lock:
            return dict(self.latest)

    def peak(self, start, end):
        with self.lock:
            rows = [r for r in self.samples if start <= r['time'] <= end]
        result = {}
        for key in ('cpu_percent', 'gpu_percent', 'ram_used_bytes', 'model_rss_bytes'):
            values = [r[key] for r in rows if r[key] is not None]
            result[key] = max(values) if values else None
        return result
