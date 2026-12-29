"""Convert the two models for "Try it live" on the website.

    python scripts/export_models.py      # needs: pip install onnx

Weights are stored as 16-bit numbers, which halves the download, and turned back into
32-bit ones when the browser loads them. Any image shape works, in multiples of 32.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ["YOLO_AUTOINSTALL"] = "false"
import numpy as np  # noqa: E402
import onnx  # noqa: E402
from onnx import TensorProto, helper, numpy_helper  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from space_retail import shelves  # noqa: E402
from space_retail.pipeline import YOLO_WEIGHTS  # noqa: E402

OUT = ROOT / "web" / "public" / "models"


def halve(model: onnx.ModelProto) -> None:
    casts, small = [], 1024  # shapes and scales stay exact
    for i, tensor in enumerate(model.graph.initializer):
        if tensor.data_type != TensorProto.FLOAT or np.prod(tensor.dims) < small:
            continue
        values = numpy_helper.to_array(tensor)
        assert np.abs(values).max() < 65000
        name = tensor.name
        tensor.CopyFrom(numpy_helper.from_array(values.astype(np.float16), name + "_half"))
        casts.append(helper.make_node("Cast", [name + "_half"], [name], to=TensorProto.FLOAT))
    nodes = casts + list(model.graph.node)
    del model.graph.node[:]
    model.graph.node.extend(nodes)


def export(weights: Path, name: str) -> None:
    from ultralytics import YOLO
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / weights.name
        shutil.copy(weights, copy)
        path = YOLO(str(copy)).export(format="onnx", dynamic=True, simplify=False, opset=17)
        model = onnx.load(path)
    halve(model)
    onnx.checker.check_model(model)
    OUT.mkdir(parents=True, exist_ok=True)
    onnx.save(model, OUT / name)
    print(name, round((OUT / name).stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    shelves.load_model()  # refuses any file but the checked one
    export(YOLO_WEIGHTS, "people.onnx")
    export(shelves.WEIGHTS, "shelves.onnx")
