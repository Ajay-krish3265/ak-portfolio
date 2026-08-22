from __future__ import annotations

import argparse
import subprocess
import sys
import time


def spawn(cmd: list[str]) -> subprocess.Popen:
    return subprocess.Popen(cmd)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="neo/data/neo.db")
    parser.add_argument("--mode", default="guardian")
    parser.add_argument("--runtime", type=int, default=20, help="demo runtime seconds")
    args = parser.parse_args()

    brain_cmd = [sys.executable, "-m", "neo.apps.brain", "--db", args.db, "--mode", args.mode]
    sensor_cmd = [sys.executable, "-m", "neo.apps.sensor_service", "--db", args.db]

    brain = spawn(brain_cmd)
    time.sleep(0.4)
    sensor = spawn(sensor_cmd)

    start = time.time()
    try:
        while time.time() - start < args.runtime:
            if brain.poll() is not None:
                brain = spawn(brain_cmd)
            if sensor.poll() is not None:
                sensor = spawn(sensor_cmd)
            time.sleep(1.0)
    finally:
        for proc in (sensor, brain):
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=5)


if __name__ == "__main__":
    main()
