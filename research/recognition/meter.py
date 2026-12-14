"""Per-operation CPU and duration, process memory, and optional system GPU samples."""

import json
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import psutil


class Meter:
    def __init__(self, name):
        self.log = []
        self.proc = psutil.Process()
        self.name = name

    def __enter__(self):
        self.gpu = None
        if shutil.which("nvidia-smi"):
            self.handle = Path(self.name + "-gpu.csv").open("w")
            self.gpu = subprocess.Popen(
                [
                    "nvidia-smi",
                    "--query-gpu=timestamp,utilization.gpu,memory.used",
                    "--format=csv,noheader,nounits",
                    "--loop-ms=250",
                ],
                stdout=self.handle,
            )
        return self

    def __exit__(self, *args):
        if self.gpu:
            self.gpu.terminate()
            self.gpu.wait()
            self.handle.close()
        Path(self.name + "-perf.json").write_text(json.dumps(self.log))

    @contextmanager
    def sample(self, key):
        s = time.perf_counter()
        c = time.process_time()
        yield
        cpu = time.process_time() - c
        d = time.perf_counter() - s
        mem = self.proc.memory_info()
        self.log.append(
            [key, d * 1000, cpu * 1000, mem.rss, getattr(mem, "peak_wset", None)]
        )
