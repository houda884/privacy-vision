import os, random, string
import cv2, numpy as np

random.seed(42); np.random.seed(42)
base = "data/plates"
for split in ["train", "val"]:
    os.makedirs(f"{base}/images/{split}", exist_ok=True)
    os.makedirs(f"{base}/labels/{split}", exist_ok=True)

def make_plate():
    img = np.full((120, 360, 3), 245, dtype=np.uint8)
    cv2.rectangle(img, (5, 5), (355, 115), (20, 20, 20), 4)
    txt = f"{random.randint(10000,99999)} {random.choice(string.ascii_uppercase)} {random.randint(1,99)}"
    cv2.putText(img, txt, (25, 80), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (15, 15, 15), 3, cv2.LINE_AA)
    noise = np.random.randint(0, 12, img.shape, dtype=np.uint8)
    return cv2.add(img, noise)

for split, n in [("train", 60), ("val", 15)]:
    for i in range(n):
        canvas = np.full((480, 640, 3), 40, dtype=np.uint8)
        plate = make_plate()
        x1 = random.randint(50, 640-360-50)
        y1 = random.randint(50, 480-120-50)
        canvas[y1:y1+120, x1:x1+360] = plate
        cv2.imwrite(f"{base}/images/{split}/plate_{i:03d}.jpg", canvas)
        xc = (x1 + 360/2) / 640
        yc = (y1 + 120/2) / 480
        w  = 360 / 640
        h  = 120 / 480
        with open(f"{base}/labels/{split}/plate_{i:03d}.txt", "w") as f:
            f.write(f"0 {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}\n")

with open(f"{base}/data.yaml", "w") as f:
    f.write("""path: data/plates
train: images/train
val: images/val
names:
  0: plate
""")
print("Dataset synthétique créé dans data/plates")
