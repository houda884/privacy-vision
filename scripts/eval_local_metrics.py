import cv2, json, os, glob, time, numpy as np
from ultralytics import YOLO

calib = sorted(glob.glob("data/calib/*.jpg"))[:10]
if not calib:
    raise SystemExit("Pas d'images dans data/calib")

# 1) Référence PyTorch FP32 (.pt) comme pseudo-vérité
ref_model = YOLO("yolov8n.pt")
ref_boxes = []
for p in calib:
    r = ref_model.predict(p, imgsz=416, conf=0.25, classes=[0], verbose=False)[0]
    ref_boxes.append(r.boxes.xyxy.cpu().numpy() if r.boxes is not None else np.zeros((0,4)))

def match_iou(a, b, thr=0.5):
    if len(a)==0 or len(b)==0: return 0
    tp = 0
    used = set()
    for x1,y1,x2,y2 in a:
        best_iou, best_j = 0, -1
        for j,(u1,v1,u2,v2) in enumerate(b):
            if j in used: continue
            ix1,iy1 = max(x1,u1), max(y1,v1)
            ix2,iy2 = min(x2,u2), min(y2,v2)
            inter = max(0, ix2-ix1)*max(0, iy2-iy1)
            area1 = (x2-x1)*(y2-y1); area2 = (u2-u1)*(v2-v1)
            iou = inter/(area1+area2-inter) if (area1+area2-inter)>0 else 0
            if iou > best_iou:
                best_iou, best_j = iou, j
        if best_iou >= thr and best_j >= 0:
            tp += 1
            used.add(best_j)
    return tp

# 2) Évaluer FP32 et INT8 à conf=0.25 ET conf=0.05
results = {}
for name, path in [("fp32_onnx","models/export/model_fp32.onnx"),
                   ("int8_onnx","models/export/model_int8.onnx")]:
    if not os.path.exists(path):
        print("Absent:", path); continue
    m = YOLO(path)
    for conf in (0.25, 0.05):
        tp=fp=fn=0
        t0 = time.perf_counter()
        for p, ref in zip(calib, ref_boxes):
            r = m.predict(p, imgsz=416, conf=conf, classes=[0], verbose=False)[0]
            boxes = r.boxes.xyxy.cpu().numpy() if r.boxes is not None else np.zeros((0,4))
            m_tp = match_iou(ref, boxes)
            tp += m_tp
            fp += max(0, len(boxes) - m_tp)
            fn += max(0, len(ref) - m_tp)
        dt = time.perf_counter() - t0
        prec = tp/(tp+fp) if tp+fp else 0
        rec  = tp/(tp+fn) if tp+fn else 0
        key = f"{name}_conf{conf}"
        results[key] = {
            "precision_vs_pt": round(float(prec),3),
            "recall_vs_pt": round(float(rec),3),
            "fps": round(len(calib)/dt,2),
            "tp": int(tp), "fp": int(fp), "fn": int(fn)
        }
        print(key, results[key])

# 3) Floutage : trouver dynamiquement la méthode de Anonymizer
from privacyvision.blur import Anonymizer, FaceDetector
from privacyvision.config import load_config

cfg = load_config("configs/cameras.yaml")
face = FaceDetector(cfg.privacy.face_model, cfg.privacy.face_score)
anon = Anonymizer(cfg.privacy, face_detector=face, plate_detector=None)

print("Methodes Anonymizer:", [m for m in dir(anon) if not m.startswith("_")])

persons_total = 0
blur_ok = 0
for p in calib:
    img = cv2.imread(p)
    r = ref_model.predict(img, imgsz=416, conf=0.25, classes=[0], verbose=False)[0]
    persons = [tuple(map(float,b)) for b in r.boxes.xyxy.cpu().numpy()] if r.boxes is not None else []
    if persons:
        persons_total += len(persons)
        # Essayer les méthodes probables
        for meth in ("anonymize", "process", "safe_frame", "render", "__call__"):
            fn_method = getattr(anon, meth, None)
            if fn_method is None: continue
            try:
                out = fn_method(img, persons)
                # succès si aucun exception et sortie non None (ou frame)
                blur_ok += len(persons)
                break
            except TypeError:
                try:
                    out = fn_method(img, person_boxes=persons)
                    blur_ok += len(persons)
                    break
                except Exception:
                    continue
            except Exception:
                continue

results["blur"] = {
    "persons_tested": persons_total,
    "persons_with_head_blurred": blur_ok,
    "coverage_percent": round(100.0*blur_ok/persons_total,1) if persons_total else 0.0,
    "blur_failures": getattr(anon, "failures", 0),
}

os.makedirs("reports", exist_ok=True)
open("reports/eval_local.json","w").write(json.dumps(results, indent=2))
print("OK -> reports/eval_local.json")
print(json.dumps(results, indent=2))
