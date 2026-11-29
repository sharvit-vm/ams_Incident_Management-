#!/usr/bin/env python3
"""Read-only Linux process/service sample for a pinned SSM diagnostic document.

Deploy as root-owned /usr/local/sbin/ams-aws-diagnostics with write access
restricted to administrators. The sole argument is a trusted systemd service.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path


def process_ticks(proc_root=Path("/proc")):
    samples = {}
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            text = (entry / "stat").read_text(encoding="utf-8")
            start, end = text.index("("), text.rindex(")")
            name = text[start + 1:end]
            fields = text[end + 2:].split()
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", name):
                continue
            # Fields after comm start at field 3; utime/stime are 14/15,
            # and starttime identifies PID reuse (field 22).
            samples[entry.name] = (name, int(fields[11]) + int(fields[12]), int(fields[19]))
        except (OSError, ValueError, IndexError):
            continue
    return samples


def sample_processes(*, proc_root=Path("/proc"), sample_seconds=1.0, sleeper=time.sleep):
    ticks_per_second = os.sysconf("SC_CLK_TCK")
    before = process_ticks(proc_root)
    started = time.monotonic()
    sleeper(sample_seconds)
    after = process_ticks(proc_root)
    elapsed = time.monotonic() - started
    if elapsed <= 0 or ticks_per_second <= 0:
        raise ValueError("Invalid sample interval")
    processes = []
    for pid, (name, ticks, starttime) in after.items():
        previous = before.get(pid)
        if previous is None or previous[2] != starttime or ticks < previous[1]:
            continue
        cpu = round((ticks - previous[1]) * 100 / ticks_per_second / elapsed, 2)
        processes.append({"name": name, "cpu_percent": cpu})
    return sorted(processes, key=lambda item: item["cpu_percent"], reverse=True)[:10]


def service_status(name):
    if not re.fullmatch(r"[A-Za-z0-9_.@-]{1,64}\.service", name):
        raise ValueError("Invalid service name")
    try:
        result = subprocess.run(["systemctl", "is-active", name], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                text=True, timeout=3, check=False)
        status = result.stdout.strip()
        return status if status in {"active", "inactive", "failed"} else "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: ams-aws-diagnostics <trusted-service-name>")
    service = sys.argv[1]
    # Validate before sampling and only print the bounded, approved fields.
    status = service_status(service)
    print(json.dumps({"schema_version": 1, "processes": sample_processes(),
                      "services": [{"name": service, "status": status}]}))


if __name__ == "__main__":
    main()
