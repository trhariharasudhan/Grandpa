# grandpa-native

Grandpa's fast parts in Rust, used from Python through `grandpa.core.native`.

| Function | Used by | What it does |
| --- | --- | --- |
| `find_files` | `backend/files/paths.find_matches` | Walks folders on several threads to find a file by name |
| `dot` | memory and knowledge search | Similarity of two embedding vectors |
| `top_k` | (ready for batch search) | Scores many vectors at once on all cores |

Grandpa works without this module: every function has a Python twin, and
`GRANDPA_NO_NATIVE=1` switches the Rust side off.

## Build and install (Windows laptop)

```powershell
uv pip install maturin --python .venv\Scripts\python.exe
cd native
..\.venv\Scripts\maturin.exe build --release --target x86_64-pc-windows-gnu
cd ..
uv pip install (Get-Item native\target\wheels\*.whl) --python .venv\Scripts\python.exe --reinstall
.venv\Scripts\python.exe scripts\bench_native.py
```

The `x86_64-pc-windows-gnu` target needs the GNU toolchain
(`rustup toolchain install stable-x86_64-pc-windows-gnu`), which brings its
own linker. With Visual Studio Build Tools (C++) installed, the default
target works instead and `--target` can be dropped.

CI (`.github/workflows/native.yml`) builds the wheel on Windows and Linux.

## Where Rust does not help

Replies are slow because the model runs on the CPU inside Ollama (already
C++). Rust in Grandpa cannot change that; it speeds up the work around it.
