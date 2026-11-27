import argparse
import shutil
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]

p = argparse.ArgumentParser()
p.add_argument("--model", default="yolov8n.pt")
p.add_argument("--epochs", type=int, default=100)
p.add_argument("--imgsz", type=int, default=640)
args = p.parse_args()

model = YOLO(args.model)
model.train(data=str(ROOT / "configs/dataset.yaml"), epochs=args.epochs, imgsz=args.imgsz)
onnx = model.export(format="onnx")
(ROOT / "models").mkdir(exist_ok=True)
shutil.copy(onnx, ROOT / "models/detector.onnx")
print("Model tersimpan di ml/models/detector.onnx")
