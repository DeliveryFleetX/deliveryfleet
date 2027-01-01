# GeNIE on MLX

The GeNIE ground model (SAM-TP Tiny) for the Apple GPU, used by `../gps_to_commands.py`.
It was only tested on an M6 with MLX 0.32.5. It takes 1280x720 or 1920x1080 RGB images.

Set up, from the `rover` folder:

```sh
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r autonomy/genie_mlx/requirements.txt
```

`tiny.safetensors` (80 MB) is ignored by git, so copy it here by hand on another computer.
SHA-256: `2b52c8480f48b97b918b8c9716dd6f703b12ff666915ac34f4f53f4ca80b4e2c`

The code and weights come from the `genie-demo` project. The tool that converts the original
GeNIE checkpoint, the benchmarks and the demo videos are still there.
