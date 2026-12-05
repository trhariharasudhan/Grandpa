# grandpa-native

Grandpa's fast parts in Rust, used from Python through `grandpa.core.native`.

| Function | Used by | What it does |
| --- | --- | --- |
| `find_files` | `backend/files/paths.find_matches` | Walks folders on several threads to find a file by name |
| `dot` | memory and knowledge search | Similarity of two embedding vectors |
| `top_k` | (ready for batch search) | Scores many vectors at once on all cores |

Grandpa works without this module: every function has a Python twin, and
`GRANDPA_NO_NATIVE=1` switches the Rust side off.

## Install (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_native.ps1
.venv\Scripts\python.exe scripts\bench_native.py
```

This installs the wheel GitHub builds (`.github/workflows/native.yml`).
On a PC with Smart App Control on, building here fails even with Visual
Studio Build Tools: cargo compiles a small build program for each crate and
Windows blocks running it. The finished module loads fine.

Measured on Captain's laptop (Ryzen 5 7520U), 2026-12-05: finding a file in
45,000 files 73 ms vs 321 ms in Python (4.4x); scoring 3,000 memories 29 ms
vs 168 ms (5.9x).

## Build it yourself (no Smart App Control, or Linux)

```powershell
uv pip install maturin --python .venv\Scripts\python.exe
cd native
..\.venv\Scripts\maturin.exe build --release
uv pip install (Get-Item target\wheels\*.whl) --python ..\.venv\Scripts\python.exe --reinstall
```

## Where Rust does not help

Replies are slow because the model runs on the CPU inside Ollama (already
C++). Rust in Grandpa cannot change that; it speeds up the work around it.
