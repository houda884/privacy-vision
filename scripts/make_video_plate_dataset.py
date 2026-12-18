import os, random, string
import cv2, numpy as np

random.seed(7); np.random.seed(7)
W, H = 1280, 720
base = "data/plates_video"

for split in ["train", "val"]:
    os.makedirs(f"{base}/images/{split}", exist_ok=True)
    os.makedirs(f"{base}/labels/{split}", exist_ok=True)

def make_frame():
    frame = np.full((H, W, 3), 35, dtype=np.uint8)
    for y in (70, 280, 490):
        cv2.line(frame, (0, y), (W, y), (90, 90, 90), 4)

    n_cars = random.choice([1, 2, 2, 3])
    lanes = [80, 290, 500]
    random.shuffle(lanes)
    labels = []

    for i in range(n_cars):
        y = lanes[i]
        x = random.randint(-200, W - 150)
        color = (random.randint(80, 220), random.randint(80, 180), random.randint(40, 160))
        cv2.rectangle(frame, (x, y), (x+380, y+180), color, -1)

        px1, py1, px2, py2 = x+65, y+85, x+315, y+165
        cv2.rectangle(frame, (px1, py1), (px2, py2), (245, 245, 245), -1)
        cv2.rectangle(frame, (px1, py1), (px2, py2), (15, 15, 15), 3)
        txt = f"{random.randint(10000,99999)} {random.choice(string.ascii_uppercase)} {random.randint(1,99)}"
        cv2.putText(frame, txt, (px1+8, py2-22), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (10, 10, 10), 3, cv2.LINE_AA)

        # Clamp box dans l'image pour le label
        bx1, by1 = max(0, px1), max(0, py1)
        bx2, by2 = min(W-1, px2), min(H-1, py2)
        if bx2 - bx1 > 20 and by2 - by1 > 10:
            xc = ((bx1 + bx2) / 2) / W
            yc = ((by1 + by2) / 2) / H
            bw = (bx2 - bx1) / W
            bh = (by2 - by1) / H
            labels.append(f"0 {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}")

    return frame, labels

for split, n in [("train", 80), ("val", 20)]:
    for i in range(n):
        frame, labels = make_frame()
        cv2.imwrite(f"{base}/images/{split}/img_{i:03d}.jpg", frame)
        with open(f"{base}/labels/{split}/img_{i:03d}.txt", "w") as f:
            f.write("\n".join(labels) + ("\n" if labels else ""))

with open(f"{base}/data.yaml", "w") as f:
    f.write(f"""path: {base}
train: images/train
val: images/val
names:
  0: plate
""")
print("Dataset data/plates_video créé : 80 train, 20 val")
