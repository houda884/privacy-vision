import cv2
from ultralytics import YOLO

cap = cv2.VideoCapture("samples/demo_ma_plates.mp4")
for _ in range(55):  # aller vers frame 53
    ok, frame = cap.read()
    if not ok: break
cv2.imwrite("data/frame_test_plate.jpg", frame)
cap.release()

model = YOLO("models/plates.pt")
res = model.predict("data/frame_test_plate.jpg", conf=0.1, verbose=False)[0]
print("Détections:", len(res.boxes))
for b in res.boxes:
    print("conf=", float(b.conf), "cls=", int(b.cls), "xyxy=", b.xyxy.tolist())
