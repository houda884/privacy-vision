import json, mlflow
from pathlib import Path

data = json.loads(Path("reports/eval_local.json").read_text())
mlflow.set_tracking_uri("sqlite:///mlflow.db")
mlflow.set_experiment("privacyvision-evaluation")

with mlflow.start_run(run_name="onnx-benchmark-and-eval"):
    mlflow.log_params({
        "model": "yolov8n",
        "imgsz": 416,
        "calib_images": 10,
        "persons_reference": 57,
        "quantization": "INT8 (16 images calib)",
    })
    fp32 = data["fp32_onnx_conf0.25"]
    mlflow.log_metrics({
        "fp32_precision": float(fp32["precision_vs_pt"]),
        "fp32_recall": float(fp32["recall_vs_pt"]),
        "fp32_fps": float(fp32["fps"]),
        "int8_fps": float(data["int8_onnx_conf0.25"]["fps"]),
        "blur_coverage_percent": float(data["blur"]["coverage_percent"]),
        "blur_failures": float(data["blur"]["blur_failures"]),
    })
    mlflow.log_artifact("reports/eval_local.json", "reports")
    if Path("MODEL_CARD.md").exists():
        mlflow.log_artifact("MODEL_CARD.md")

print("OK : run logué dans l'expérience privacyvision-evaluation")
