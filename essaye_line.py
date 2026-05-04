import cv2
import numpy as np
import time
import collections
import os

# --- CONFIG ---
LINE_COLOR = 'blue'
SHOW_MASK  = True
LINE_MIN_AREA = 500
ERROR_OK_PX = 30
QUALITY_WINDOW = 90  # number of frames for rolling quality score

# Black line detection (recommended for black-on-white):
BLACK_USE_OTSU = True
BLACK_THRESH = 80  # used only if BLACK_USE_OTSU=False

COLOR_RANGES = {
    'black': (np.array([0, 0, 0]), np.array([180, 255, 80])),
    'blue': (np.array([100, 100, 50]), np.array([130, 255, 255])),
}

# --- UTILS ---
def distance(p1, p2):
    return np.linalg.norm(p1 - p2)

def is_right_angle(p1, p2, p3):
    v1 = p1 - p2
    v2 = p3 - p2
    return abs(np.dot(v1, v2)) < 0.1


def draw_error_graph(
    img: np.ndarray,
    *,
    errors: collections.deque,
    detected_flags: collections.deque,
    ok_threshold_px: int,
    box_size: tuple[int, int] = (320, 120),
    margin: int = 10,
) -> None:
    """Draw a small rolling error graph onto img (in-place)."""
    if img is None or img.size == 0:
        return

    h, w = img.shape[:2]
    gw, gh = int(box_size[0]), int(box_size[1])
    x2 = w - int(margin)
    y2 = h - int(margin)
    x1 = max(0, x2 - gw)
    y1 = max(0, y2 - gh)
q
    # Background box
    cv2.rectangle(img, (x1, y1), (x2, y2), (30, 30, 30), -1)
    cv2.rectangle(img, (x1, y1), (x2, y2), (200, 200, 200), 1)

    # Midline (0 error)
    mid_y = (y1 + y2) // 2
    cv2.line(img, (x1, mid_y), (x2, mid_y), (120, 120, 120), 1)

    # Threshold lines
    if ok_threshold_px > 0:
        thr = float(ok_threshold_px)
        # Map +/-thr to y coordinates
        def y_from_err(e: float, max_abs: float) -> int:
            e = max(-max_abs, min(max_abs, float(e)))
            t = (e / (2.0 * max_abs)) + 0.5  # [-max,+max] -> [0,1]
            return int(y2 - t * (y2 - y1))

        max_abs = max(thr * 3.0, 1.0)
        y_pos = y_from_err(+thr, max_abs)
        y_neg = y_from_err(-thr, max_abs)
        cv2.line(img, (x1, y_pos), (x2, y_pos), (0, 165, 255), 1)
        cv2.line(img, (x1, y_neg), (x2, y_neg), (0, 165, 255), 1)

    n = min(len(errors), len(detected_flags))
    if n < 2:
        cv2.putText(img, "error graph", (x1 + 8, y1 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
        return

    max_abs = max(50.0, float(img.shape[1]) / 6.0)  # scale heuristic

    pts = []
    for i in range(n):
        e = float(errors[-n + i])
        d = int(detected_flags[-n + i])
        x = int(x1 + (i / max(1, n - 1)) * (x2 - x1))
        e = max(-max_abs, min(max_abs, e))
        t = (e / (2.0 * max_abs)) + 0.5
        y = int(y2 - t * (y2 - y1))
        pts.append((x, y, d))

    # Draw segments: green when detected, yellow when lost
    for i in range(1, len(pts)):
        x_prev, y_prev, d_prev = pts[i - 1]
        x_cur, y_cur, d_cur = pts[i]
        color = (0, 255, 0) if (d_prev and d_cur) else (0, 255, 255)
        cv2.line(img, (x_prev, y_prev), (x_cur, y_cur), color, 2)

    cv2.putText(img, "error(px)", (x1 + 8, y1 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

# --- INIT ---
def open_capture(camera_index: int) -> cv2.VideoCapture:
    backends: list[int]
    if os.name == "nt":
        backends = [
            getattr(cv2, "CAP_DSHOW", cv2.CAP_ANY),
            getattr(cv2, "CAP_MSMF", cv2.CAP_ANY),
            cv2.CAP_ANY,
        ]
    else:
        backends = [cv2.CAP_ANY]

    last_cap: cv2.VideoCapture | None = None
    for backend in backends:
        cap = cv2.VideoCapture(int(camera_index), int(backend))
        last_cap = cap
        if cap.isOpened():
            return cap

    return last_cap if last_cap is not None else cv2.VideoCapture(int(camera_index))


cap = open_capture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
try:
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
except Exception:
    pass

if not cap.isOpened():
    raise RuntimeError(
        "Could not open camera 0. Try closing apps using the camera (Teams/Zoom/WhatsApp Web) "
        "or change the index in the code to 1/2."
    )

low, high = COLOR_RANGES.get(LINE_COLOR, (None, None))

mode = "FOLLOW"
path = []

err_hist = collections.deque(maxlen=int(QUALITY_WINDOW))
det_hist = collections.deque(maxlen=int(QUALITY_WINDOW))

last_time = time.time()
fps = 0.0

print("Q to quit")

consecutive_read_failures = 0

while True:
    ret, frame = cap.read()
    if not ret:
        consecutive_read_failures += 1
        if consecutive_read_failures >= 60:
            raise RuntimeError(
                "Camera opened but no frames were received. "
                "Close other camera apps and try again (or try camera index 1/2)."
            )
        continue

    consecutive_read_failures = 0

    h, w = frame.shape[:2]
    roi = frame[h//2:, :]

    if LINE_COLOR == 'black':
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        if bool(BLACK_USE_OTSU):
            _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        else:
            _, mask = cv2.threshold(gray, int(BLACK_THRESH), 255, cv2.THRESH_BINARY_INV)
    else:
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, low, high)

    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    display = roi.copy()
    cx = w // 2
    shape = "NONE"
    action = ""
    error = 0
    detected = False
    area = 0.0

    if contours:
        valid_contours = [c for c in contours if cv2.contourArea(c) > float(LINE_MIN_AREA)]
        valid_contours.sort(key=cv2.contourArea, reverse=True)
        
        if valid_contours:
            detected = True
            
            for idx, c in enumerate(valid_contours):
                c_area = float(cv2.contourArea(c))
                peri = cv2.arcLength(c, True)
                approx = cv2.approxPolyDP(c, 0.04 * peri, True)
                
                # default shape
                loc_shape = "OTHER"
                
                # 🔺 TRIANGLE
                if len(approx) == 3:
                    pts = approx.reshape(3, 2)
                    d1, d2, d3 = distance(pts[0],pts[1]), distance(pts[1],pts[2]), distance(pts[2],pts[0])
                    if (abs(d1-d2)<15 or abs(d2-d3)<15 or abs(d1-d3)<15) and (
                        is_right_angle(pts[0],pts[1],pts[2]) or is_right_angle(pts[1],pts[2],pts[0]) or is_right_angle(pts[2],pts[0],pts[1])
                    ):
                        loc_shape = "TRIANGLE"
                
                # 🔷 RECTANGLE
                elif len(approx) == 4:
                    pts = approx.reshape(4, 2)
                    d1, d2, d3, d4 = distance(pts[0],pts[1]), distance(pts[1],pts[2]), distance(pts[2],pts[3]), distance(pts[3],pts[0])
                    if (abs(d1-d3)<15 and abs(d2-d4)<15) and (
                        is_right_angle(pts[0],pts[1],pts[2]) and is_right_angle(pts[1],pts[2],pts[3]) and
                        is_right_angle(pts[2],pts[3],pts[0]) and is_right_angle(pts[3],pts[0],pts[1])
                    ):
                        loc_shape = "RECTANGLE"
                
                # Compute centroid
                M = cv2.moments(c)
                if M['m00'] > 0:
                    c_cx = int(M['m10'] / M['m00'])
                    c_cy = int(M['m01'] / M['m00'])
                else:
                    c_cx = w // 2
                    c_cy = h // 4  # middle of ROI
                center_x = w // 2
                center_y = h // 4  # middle of ROI
                
                # Draw the shape for EVERY valid blue contour
                cv2.drawContours(display, [c], -1, (0, 255, 0), 2)
                cv2.circle(display, (c_cx, c_cy), 5, (0, 0, 255), -1)
                
                # Distance to center
                dist_to_center = distance(np.array([c_cx, c_cy]), np.array([center_x, center_y]))
                
                text_y = min(max(30, c_cy), display.shape[0]-10)
                cv2.putText(display, f"{loc_shape} D:{int(dist_to_center)}px", (c_cx - 40, text_y - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 100, 100), 2)
                
                # Use ONLY the largest blue object (idx == 0) for the line-following action
                if idx == 0:
                    area = c_area
                    shape = loc_shape
                    cx = c_cx
                    error = cx - center_x
                    path.append(error)
                    
                    if shape == "TRIANGLE": mode = "RETURN"
                    elif shape == "RECTANGLE": mode = "PLACE"
                    elif shape == "OTHER": mode = "STOP"
                    else: mode = "FOLLOW"
                    
                    if mode == "FOLLOW":
                        if error < -int(ERROR_OK_PX): action = "GO LEFT"
                        elif error > int(ERROR_OK_PX): action = "GO RIGHT"
                        else: action = "STRAIGHT"
                    elif mode == "RETURN": action = "RETURN PATH"
                    elif mode == "PLACE": action = "AUTO PLACE"
                    elif mode == "STOP": action = "STOP"
                    
                    # Target center references
                    cv2.line(display, (center_x, 0), (center_x, display.shape[0] - 1), (255, 255, 0), 1)
                    cv2.line(display, (0, center_y), (w, center_y), (255, 255, 0), 1)
                    cv2.circle(display, (center_x, center_y), 5, (255, 255, 0), -1)
                    
                    cv2.arrowedLine(display, (center_x, center_y), (c_cx, c_cy), (0, 0, 255), 2, tipLength=0.1)
                    cv2.putText(display, f"ACTION: {action}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

    # --- QUALITY METRICS (works even if no contour found) ---
    det_hist.append(1 if detected else 0)
    err_hist.append(int(error))

    now = time.time()
    dt = now - last_time
    if dt > 0:
        fps = 0.9 * fps + 0.1 * (1.0 / dt)
    last_time = now

    ok_count = 0
    det_count = int(sum(det_hist))
    if det_count > 0:
        for e, d in zip(err_hist, det_hist):
            if d and abs(int(e)) <= int(ERROR_OK_PX):
                ok_count += 1
    ok_rate = (ok_count / max(1, len(det_hist))) * 100.0

    if not detected:
        status = "LOST"
        status_color = (0, 255, 255)
    else:
        status = "OK" if abs(int(error)) <= int(ERROR_OK_PX) else "WARN"
        status_color = (0, 255, 0) if status == "OK" else (0, 165, 255)

    cv2.putText(
        display,
        f"STATUS: {status}",
        (10, display.shape[0] - 70),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        status_color,
        2,
    )
    cv2.putText(
        display,
        f"error(px)={int(error)}  area={int(area)}  fps={fps:.1f}",
        (10, display.shape[0] - 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 255, 255),
        2,
    )
    cv2.putText(
        display,
        f"quality(last {len(det_hist)} frames): OK%={ok_rate:.0f}",
        (10, display.shape[0] - 12),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 255, 255),
        2,
    )

    draw_error_graph(
        display,
        errors=err_hist,
        detected_flags=det_hist,
        ok_threshold_px=int(ERROR_OK_PX),
    )

    output = frame.copy()
    output[h//2:] = display

    cv2.imshow("Robot Vision", output)
    if SHOW_MASK:
        cv2.imshow("Mask", mask)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()