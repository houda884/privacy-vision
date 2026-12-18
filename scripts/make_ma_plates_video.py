import random, string, cv2, numpy as np

random.seed(1); np.random.seed(1)
W, H, FPS, DUR = 1280, 720, 15, 20
out = cv2.VideoWriter("samples/demo_ma_plates.mp4", cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))

cars = []
for i in range(3):
    cars.append({
        "x": random.randint(0, W-400),
        "y": 80 + i*210,
        "speed": random.randint(5, 10),
        "txt": f"{random.randint(10000,99999)} {random.choice(string.ascii_uppercase)} {random.randint(1,99)}"
    })

for f in range(FPS * DUR):
    frame = np.full((H, W, 3), 35, dtype=np.uint8)
    for y in (70, 280, 490):
        cv2.line(frame, (0, y), (W, y), (90, 90, 90), 4)

    for c in cars:
        c["x"] = (c["x"] + c["speed"]) % (W + 420)
        x, y = c["x"], c["y"]
        # voiture
        cv2.rectangle(frame, (x, y), (x+380, y+180), (170, 110, 40), -1)
        # plaque (grande, style marocain : 5 chiffres + lettre + 2 chiffres)
        px1, py1, px2, py2 = x+65, y+85, x+315, y+165
        cv2.rectangle(frame, (px1, py1), (px2, py2), (245, 245, 245), -1)
        cv2.rectangle(frame, (px1, py1), (px2, py2), (15, 15, 15), 3)
        cv2.putText(frame, c["txt"], (px1+8, py2-22), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (10, 10, 10), 3, cv2.LINE_AA)

    cv2.putText(frame, f"Demo plaques MA - frame {f}", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 2)
    out.write(frame)

out.release()
print("OK : samples/demo_ma_plates.mp4 (20 s)")
