import os, random, string, cv2, numpy as np

random.seed(1); np.random.seed(1)
os.makedirs("samples/ma_frames", exist_ok=True)
W, H, FPS, DUR = 1280, 720, 25, 12

cars = []
for i in range(3):
    cars.append({
        "x": random.randint(0, W-450),
        "y": 80 + i*210,
        "speed": random.randint(8, 14),
        "txt": f"{random.randint(10000,99999)} {random.choice(string.ascii_uppercase)} {random.randint(1,99)}"
    })

for f in range(FPS * DUR):
    frame = np.full((H, W, 3), 40, dtype=np.uint8)
    for y in (70, 280, 490):
        cv2.line(frame, (0, y), (W, y), (110, 110, 110), 3, cv2.LINE_AA)

    for c in cars:
        c["x"] = (c["x"] + c["speed"]) % (W + 420)
        x, y = c["x"], c["y"]
        cv2.rectangle(frame, (x, y), (x+380, y+180), (160, 110, 45), -1)
        cv2.rectangle(frame, (x+40, y+20), (x+340, y+80), (60, 75, 90), -1)
        px1, py1, px2, py2 = x+65, y+95, x+315, y+165
        cv2.rectangle(frame, (px1, py1), (px2, py2), (245, 245, 245), -1)
        cv2.rectangle(frame, (px1, py1), (px2, py2), (20, 20, 20), 3)
        cv2.putText(frame, c["txt"], (px1+8, py2-22),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (10, 10, 10), 2, cv2.LINE_AA)

    cv2.putText(frame, f"Demo plaques MA - {f}", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (210, 210, 210), 2, cv2.LINE_AA)
    cv2.imwrite(f"samples/ma_frames/frame_{f:04d}.png", frame)

print("Frames PNG créées :", FPS * DUR)
