"""Controlled memory and CPU load generator for testing and demos."""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import threading
import time

import psutil

PAGE_SIZE = 4096
CHUNK_MB = 4


def _allocate_resident_mb(mb: int) -> list[bytearray]:
    """Allocate `mb` megabytes in chunks and touch every 4 KB page."""
    chunks: list[bytearray] = []
    remaining = mb
    while remaining > 0:
        step = min(CHUNK_MB, remaining)
        buf = bytearray(step * 1024 * 1024)
        for offset in range(0, len(buf), PAGE_SIZE):
            buf[offset] = 1
        chunks.append(buf)
        remaining -= step
    return chunks


def _cpu_burn(stop_event: threading.Event) -> None:
    """Keep one CPU core busy until stop_event is set."""
    x = 1.0001
    while not stop_event.is_set():
        for _ in range(10000):
            x = (x * 1.000001) % 1000.0 + 1.0


def _run_worker(mem_mb: int, burn_cpu: bool, seconds: float, name: str) -> int:
    """Hold memory and optionally burn CPU for `seconds`."""
    _held = _allocate_resident_mb(mem_mb) if mem_mb > 0 else []
    stop_event = threading.Event()

    def _handle_signal(_sig: int, _frame: object) -> None:
        stop_event.set()

    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)

    if burn_cpu:
        t = threading.Thread(target=_cpu_burn, args=(stop_event,), daemon=True)
        t.start()

    deadline = time.monotonic() + seconds
    try:
        while not stop_event.is_set() and time.monotonic() < deadline:
            time.sleep(0.25)
    except KeyboardInterrupt:
        stop_event.set()
    finally:
        stop_event.set()
        _held.clear()
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line options for hog.py."""
    parser = argparse.ArgumentParser(description="Revive controlled workload generator")
    parser.add_argument("--mem-mb", type=int, default=0, help="Total active RAM to allocate (MB)")
    parser.add_argument("--idle-mem-mb", type=int, default=0, help="Idle RAM to allocate at ~0%% CPU (MB)")
    parser.add_argument("--cpu", type=int, default=0, help="Number of CPU-burning worker processes")
    parser.add_argument("--seconds", type=float, default=300.0, help="Duration to run before stopping")
    parser.add_argument("--name", type=str, default=None, help="Display name recorded in command line")
    parser.add_argument("--force", action="store_true", help="Allow allocating above 70%% of total RAM")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entrypoint for spawning memory/CPU hog processes."""
    args = parse_args(argv)

    if args.worker:
        return _run_worker(args.mem_mb, args.cpu > 0, args.seconds, args.name or "hog_sim")

    total_requested = max(0, args.mem_mb) + max(0, args.idle_mem_mb)
    total_mb = psutil.virtual_memory().total / (1024 * 1024)
    if total_requested > 0.70 * total_mb and not args.force:
        print(
            f"Refusing to allocate {total_requested} MB (>70% of {total_mb:.0f} MB total RAM). Use --force to override.",
            file=sys.stderr,
        )
        return 1

    display_name = args.name or ("idle_hog_sim" if args.idle_mem_mb > 0 and args.cpu == 0 else "hog_sim")
    workers: list[subprocess.Popen[bytes]] = []
    pids: list[int] = []

    try:
        if args.cpu > 0:
            per_worker_mem = args.mem_mb // args.cpu if args.mem_mb > 0 else 0
            remainder = args.mem_mb % args.cpu if args.mem_mb > 0 else 0
            for idx in range(args.cpu):
                w_mem = per_worker_mem + (remainder if idx == 0 else 0)
                cmd = [
                    sys.executable,
                    os.path.abspath(__file__),
                    "--worker",
                    "--mem-mb",
                    str(w_mem),
                    "--cpu",
                    "1",
                    "--seconds",
                    str(args.seconds),
                    "--name",
                    display_name,
                ]
                proc = subprocess.Popen(cmd)
                workers.append(proc)
                pids.append(proc.pid)
        elif args.mem_mb > 0:
            cmd = [
                sys.executable,
                os.path.abspath(__file__),
                "--worker",
                "--mem-mb",
                str(args.mem_mb),
                "--cpu",
                "0",
                "--seconds",
                str(args.seconds),
                "--name",
                display_name,
            ]
            proc = subprocess.Popen(cmd)
            workers.append(proc)
            pids.append(proc.pid)

        if args.idle_mem_mb > 0:
            idle_name = args.name or "idle_hog_sim"
            cmd = [
                sys.executable,
                os.path.abspath(__file__),
                "--worker",
                "--mem-mb",
                str(args.idle_mem_mb),
                "--cpu",
                "0",
                "--seconds",
                str(args.seconds),
                "--name",
                idle_name,
            ]
            proc = subprocess.Popen(cmd)
            workers.append(proc)
            pids.append(proc.pid)

        if not workers:
            print("Nothing to do: pass --mem-mb, --idle-mem-mb, or --cpu.", file=sys.stderr)
            return 1

        print(f"Started {display_name} PIDs: {', '.join(str(p) for p in pids)}", flush=True)
        exit_code = 0
        for w in workers:
            rc = w.wait()
            if rc != 0:
                exit_code = rc
        return exit_code
    except KeyboardInterrupt:
        for w in workers:
            if w.poll() is None:
                w.terminate()
        for w in workers:
            try:
                w.wait(timeout=3)
            except subprocess.TimeoutExpired:
                w.kill()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
