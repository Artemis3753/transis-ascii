"""
트란시스 D — 인형 사진을 글자로 다시 그린다.

  python transis_d.py              # web/d/frames.js 생성 (웹 플레이어용)
  python transis_d.py --terminal   # 터미널에서 바로 재생
  python transis_d.py --png a.png  # 완성 장면을 그림 파일로 저장 (확인용)
"""
import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PHOTO = HERE / "assets" / "mascot-cutout.png"   # 배경을 지운 인형 사진 (정면, 귀가 안 보임)
EAR_PHOTO = HERE / "assets" / "mascot-ears-cutout.png"   # 귀가 보이는 다른 각도 사진
OUT = HERE / "web" / "d" / "frames.js"

COLS = 112
CELL = 0.55          # 글자 칸은 세로로 길쭉해서, 행 수를 이만큼 줄여야 얼굴이 안 늘어난다
FPS = 24

# 어두운 칸 → 성긴 글자, 밝은 칸 → 빽빽한 글자 (검은 배경이라 밝을수록 꽉 찬다)
RAMP = " .:-=+*#%@"
GLITCH = "01#%&@$*+=<>/\\|"   # 그려지기 직전에 잠깐 스치는 글자들

PAD = 70             # 귀가 올라설 자리: 사진 위에 투명한 여백을 덧댄다

# 귀: 다른 사진에서 오려 낼 상자, 붙일 가로 중심, 밑동이 닿을 높이, 배율, 밝기
#     (정면 사진 기준. 밑동은 머리 윤곽보다 조금 아래에 둬서 머리 뒤로 숨긴다)
EARS = [
    ((222, 50, 340, 185), 232, 196, 1.30, 1.45),   # 왼쪽 귀는 끝이 그늘져서 밝혀 준다
    ((580, 40, 750, 210), 690, 143, 0.90, 1.00),
]

# 사진 속 눈의 위치 (원본 990x840 기준 픽셀, 반지름) — 눈 깜빡임에 쓴다
EYES = [(220, 318 + PAD, 52), (705, 243 + PAD, 52)]

SCAN = 5.5           # 위에서 아래로 그려 내려가는 시간(초)
SETTLE = 1.0         # 마지막 줄이 자리 잡을 때까지의 여유
IDLE = 3.0           # 완성 뒤 반복되는 숨쉬기 구간

random.seed(7)       # 매번 같은 결과가 나오게 고정


# ── 1. 귀 붙이기 ──────────────────────────────────────

def with_ears():
    head = Image.open(PHOTO).convert("RGBA")
    src = Image.open(EAR_PHOTO).convert("RGBA")
    w, h = head.size
    img = Image.new("RGBA", (w, h + PAD), (0, 0, 0, 0))
    for box, x, base, scale, gain in EARS:
        ear = src.crop(box)
        ear = ear.resize((round(ear.width * scale), round(ear.height * scale)), Image.LANCZOS)
        # 아래쪽은 서서히 투명하게: 같이 오려진 머리 털이 윤곽 밖으로 삐져나오지 않게
        a = np.asarray(ear).astype(float)
        fade = np.clip((1 - np.linspace(0, 1, ear.height)) / 0.35, 0, 1)
        a[..., 3] *= fade[:, None]
        a[..., :3] = np.clip(a[..., :3] * gain, 0, 255)
        ear = Image.fromarray(a.astype(np.uint8))
        img.alpha_composite(ear, (x - ear.width // 2, base + PAD - ear.height))
    img.alpha_composite(head, (0, PAD))      # 머리를 귀 위에 덮어서 밑동을 감춘다
    return img


# ── 2. 사진을 글자 격자로 ─────────────────────────────

def load_grid():
    img = with_ears()
    w, h = img.size
    rows = round(COLS * h / w * CELL)
    small = np.asarray(img.resize((COLS, rows), Image.LANCZOS)).astype(float)

    rgb, alpha = small[..., :3], small[..., 3] / 255
    inside = alpha > 0.5

    # 카페 조명의 노란 기를 뺀다: 인형 평균색이 무채색이 되도록 채널마다 보정
    mean = rgb[inside].mean(axis=0)
    rgb = rgb * (mean.mean() / mean)
    lum = rgb @ [0.299, 0.587, 0.114]

    # 회색 인형이라 밝기 차이가 좁다 → 인형 안쪽 밝기를 순위로 바꿔 0~1에 고르게 편다
    order = lum[inside].argsort().argsort()
    level = np.zeros_like(lum)
    level[inside] = order / (order.size - 1)
    level = level ** 1.25                       # 눈·코 쪽을 조금 더 어둡게 눌러 윤곽을 세운다

    idx = (level * (len(RAMP) - 1)).round().astype(int)
    # 아주 어두운 곳도 점은 찍어야 인형 테두리가 끊기지 않는다
    idx[inside & (idx == 0)] = 1

    # 색: 브랜드 톤대로 무채색이 뼈대, 색은 혀의 분홍 하나만 남긴다
    #     (빨강·파랑이 초록보다 높은 칸 = 분홍~보라 계열만 색을 살린다)
    gray = lum[..., None] + 1e-6
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    pink = np.clip(np.minimum(r - g, b - g) / 12, 0, 1)[..., None]
    tint = 1 + (rgb / gray - 1) * 4.0 * pink
    level = np.maximum(level, 0.62 * pink[..., 0])   # 혀는 어두워도 분홍이 보이게 밝힌다
    idx = np.maximum(idx, (0.62 * pink[..., 0] * (len(RAMP) - 1)).round().astype(int))
    color = np.clip(tint * (40 + 215 * level)[..., None], 0, 255)
    return idx, color, inside, (w, h)


def eye_cells(shape, size):
    rows, cols = shape
    w, h = size
    cells = []
    for ex, ey, er in EYES:
        cx, cy, rx, ry = ex / w * cols, ey / h * rows, er / w * cols, er / h * rows
        for r in range(rows):
            for c in range(cols):
                if ((c - cx) / rx) ** 2 + ((r - cy) / ry) ** 2 <= 1:
                    cells.append((r, c, r - cy, ry))
    return cells


# ── 3. 장면 만들기 ────────────────────────────────────

def build_frames():
    idx, color, inside, size = load_grid()
    rows, cols = idx.shape
    fur = color[inside].mean(axis=0)            # 눈꺼풀 색 = 털 평균색
    eyes = eye_cells(idx.shape, size)

    # 칸마다 "그려지는 순간"을 정한다: 위에서 아래로 + 약간의 흔들림
    jitter = np.random.default_rng(7).random((rows, cols)) * 0.7
    reveal = np.arange(rows)[:, None] / rows * SCAN + jitter

    frames = []

    # (a) 그려 내려가기
    for f in range(int((SCAN + SETTLE) * FPS)):
        t = f / FPS
        chars = np.full((rows, cols), " ", dtype="<U1")
        rgb = np.zeros((rows, cols, 3))
        for r in range(rows):
            for c in range(cols):
                if not inside[r, c]:
                    continue
                d = t - reveal[r, c]
                if d < -0.35:
                    continue                        # 아직 차례가 아님
                if d < 0:
                    chars[r, c] = random.choice(GLITCH)   # 해독 중
                    rgb[r, c] = (235, 245, 255)
                else:
                    chars[r, c] = RAMP[idx[r, c]]
                    k = min(d / 0.5, 1)             # 하얗게 번쩍였다가 제 색으로 식는다
                    rgb[r, c] = (1 - k) * 255 + k * color[r, c]
        frames.append((chars, rgb))

    # (b) 숨쉬기 반복: 털이 바람에 일렁이듯 글자가 한 칸씩 오르내린다
    n = int(IDLE * FPS)
    for f in range(n):
        p = 2 * math.pi * f / n
        rr, cc = np.mgrid[0:rows, 0:cols]
        wave = np.sin(cc * 0.31 + rr * 0.17 + p) * np.sin(rr * 0.23 - cc * 0.07 - 2 * p)
        shift = np.where(wave > 0.55, 1, np.where(wave < -0.55, -1, 0))
        lvl = np.clip(idx + shift * inside, 1, len(RAMP) - 1)
        chars = np.where(inside, np.array(list(RAMP))[lvl], " ")
        rgb = color.copy()

        # 반복 중간쯤 눈을 한 번 감았다 뜬다
        if n // 2 <= f < n // 2 + 3:
            for r, c, dy, ry in eyes:
                if abs(dy) < 0.6:
                    chars[r, c], rgb[r, c] = "-", fur * 0.45   # 감은 눈의 선
                else:
                    chars[r, c], rgb[r, c] = "=", fur          # 눈꺼풀
        frames.append((chars, rgb))

    return frames, (rows, cols), int((SCAN + SETTLE) * FPS)


# ── 4. 내보내기 ───────────────────────────────────────

PAL = "".join(chr(i) for i in range(35, 127) if chr(i) not in "\\")  # 91가지


def export_web(frames, shape, build):
    rows, cols = shape
    # 모든 프레임의 색을 한꺼번에 90색 팔레트로 줄여서 파일을 가볍게 만든다
    stack = np.concatenate([rgb for _, rgb in frames]).astype(np.uint8)
    q = Image.fromarray(stack).quantize(colors=90, method=Image.Quantize.MEDIANCUT)
    pal = np.array(q.getpalette()[: 90 * 3]).reshape(-1, 3)
    ids = np.asarray(q).reshape(len(frames), rows, cols)

    data = {
        "rows": rows, "cols": cols, "fps": FPS, "build": build,
        "palette": ["#%02x%02x%02x" % tuple(c) for c in pal],
        "frames": [
            ["".join(ch.ravel()), "".join(PAL[i] for i in idx.ravel())]
            for (ch, _), idx in zip(frames, ids)
        ],
        "letters": int(sum(1 for ch in frames[-1][0].ravel() if ch != " ")),
        "source": Path(__file__).read_text(encoding="utf-8"),   # 코드 창에 띄울 이 파일 자체
        "name": Path(__file__).name,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("window.ART = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"{OUT.relative_to(HERE)}  {len(frames)} frames  {rows}x{cols}  {OUT.stat().st_size // 1024} KB")


def play_terminal(frames):
    sys.stdout.write("\x1b[2J\x1b[?25l")
    try:
        for chars, rgb in frames:
            out = ["\x1b[H"]
            for r in range(chars.shape[0]):
                for c in range(chars.shape[1]):
                    red, green, blue = rgb[r, c].astype(int)
                    out.append(f"\x1b[38;2;{red};{green};{blue}m{chars[r, c]}")
                out.append("\x1b[0m\n")
            sys.stdout.write("".join(out))
            sys.stdout.flush()
            time.sleep(1 / FPS)
    finally:
        sys.stdout.write("\x1b[0m\x1b[?25h")


def save_png(frames, path):
    chars, rgb = frames[-1]
    font = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 14)
    cw = 8.4
    ch = cw / CELL                     # 화면에서 칸의 가로세로 비율을 격자 계산과 맞춘다
    img = Image.new("RGB", (int(chars.shape[1] * cw), int(chars.shape[0] * ch)), "black")
    draw = ImageDraw.Draw(img)
    for r in range(chars.shape[0]):
        for c in range(chars.shape[1]):
            if chars[r, c] != " ":
                draw.text((c * cw, r * ch), chars[r, c], font=font, fill=tuple(rgb[r, c].astype(int)))
    img.save(path)
    print(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--terminal", action="store_true")
    ap.add_argument("--png")
    args = ap.parse_args()

    frames, shape, build = build_frames()
    if args.terminal:
        play_terminal(frames)
    elif args.png:
        save_png(frames, args.png)
    else:
        export_web(frames, shape, build)
