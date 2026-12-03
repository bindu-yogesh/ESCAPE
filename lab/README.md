# Revive Demo Lab

Reproducible local workloads for demonstrating and testing Revive without risking real applications or OS settings.

## Safety Rules
- `hog.py` refuses to allocate more than 70% of physical RAM unless `--force` is passed.
- `fake_startup.py` only touches `HKCU\...\Run\ReviveDemo*` on Windows or `~/.config/autostart/revivedemo*.desktop` on Linux.
- Always run `python lab/reset.py` after a demo to restore everything cleanly.

## Recipe (a): Memory-bound
Simulates heavy RAM pressure from an active browser-like process plus an idle memory hog:
```bash
python lab/hog.py --mem-mb 1500 --cpu 1 --seconds 300 --name chrome_sim
# In a second terminal (or background):
python lab/hog.py --idle-mem-mb 600 --seconds 300 --name Teams_sim
```

## Recipe (b): Startup-bloat
Adds 8 harmless `ReviveDemo1..8` startup items:
```bash
python lab/fake_startup.py add --count 8
python lab/fake_startup.py list
```

## Recipe (c): CPU-bound
Simulates 2 CPU cores saturated by a noisy background process:
```bash
python lab/hog.py --mem-mb 400 --cpu 2 --seconds 300 --name encoder_sim
```

## Reset Everything
Stops all `hog.py` processes, resumes anything suspended by Revive, removes `ReviveDemo*` startup items, and clears `data/`:
```bash
python lab/reset.py
```
