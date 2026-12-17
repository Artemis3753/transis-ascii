"""
트란시스 A — 트란시스가 포털로 들어가고, 노래가 터질 때 연말의 TRENDPORTAL이 된다.

  python transis_a.py              # web/a/frames.js 생성
  python transis_a.py --terminal   # 터미널에서 바로 재생
  python transis_a.py --png a.png  # 완성 장면 확인용 그림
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
PHOTO = HERE / "assets" / "mascot-cutout.png"
EAR_PHOTO = HERE / "assets" / "mascot-ears-cutout.png"
OUT = HERE / "web" / "a" / "frames.js"

COLS, ROWS = 112, 64   # 화면 전체 칸 수
CELL = 0.55            # 글자 칸의 가로/세로 비율
FPS = 24

RAMP = " .:-=+*#%@"
GLITCH = "01#%&@$*+=<>/\\|"
VORTEX = ".:;+*x%#@"                 # 소용돌이 결: 옅은 곳 → 짙은 곳 (가로줄 글자는 줄무늬처럼 보여서 뺐다)
PINK = np.array([236, 150, 222])     # 혀와 같은 계열. 포털 안쪽이 이 색으로 물든다

WORD = "TRENDPORTAL"
RING_TEXT = WORD + " "               # 고리에 반복해서 두르는 글자 (12자 한 묶음)

CX, CY = 56, 29                      # 포털 중심 = 트란시스 얼굴 중심 (칸 좌표)
FACE_W = 100                         # 다 나왔을 때 트란시스의 가로 칸 수

# 고리 세 겹: (반지름[가로 칸], 글자 수, 도는 속도[바퀴/초], 밝기)
RINGS = [
    (32, 132, 0.10, 1.00),
    (22, 84, -0.16, 0.80),
    (13, 48, 0.26, 0.65),
]

# 큰 블록 글씨: 한 글자 4x5 점, 점 하나 = 가로 2칸 (칸이 세로로 길어서 2칸이어야 네모나 보인다)
FONT = {
    "T": ["####", ".##.", ".##.", ".##.", ".##."],
    "R": ["###.", "#..#", "###.", "#.#.", "#..#"],
    "E": ["####", "#...", "###.", "#...", "####"],
    "N": ["#..#", "##.#", "#.##", "#..#", "#..#"],
    "D": ["###.", "#..#", "#..#", "#..#", "###."],
    "P": ["###.", "#..#", "###.", "#...", "#..."],
    "O": [".##.", "#..#", "#..#", "#..#", ".##."],
    "A": [".##.", "#..#", "####", "#..#", "#..#"],
    "L": ["#...", "#...", "#...", "#...", "####"],
}

PAD = 70
EARS = [
    ((222, 50, 340, 185), 232, 196, 1.30, 1.45),
    ((580, 40, 750, 210), 690, 143, 0.90, 1.00),
]
EYES = [(220, 318 + PAD, 52), (705, 243 + PAD, 52)]

# 장면 시간표: 노래(Daniel Leggs - Yesterday)의 마디에 맞춘다
# 노래는 예열 8마디가 시작되는 37.55초부터 틀고, 8마디 뒤 52.41초에 하이라이트(드롭)가 터진다
BPM = 129.2
BEAT = 60 / BPM
BAR = 4 * BEAT
NOISE_END = 0.4 * BAR    # 디지털 잡음이 깔린다
SCAN_END = 2 * BAR       # 트란시스가 위에서 아래로 그려진다
HELLO_END = 3 * BAR      # 인사: 털이 일렁이고 눈을 한 번 깜빡인다
OPEN_END = 4 * BAR       # 뒤로 포털이 열린다
DIVE_END = 5.5 * BAR     # 트란시스가 작아지며 포털로 빨려 들어간다
SPIN_END = 6 * BAR       # 포털이 돈다
DROP = 8 * BAR           # 고리 글자들이 날아가 TRENDPORTAL이 되고 → 드롭! TP 로고가 터진다
DROP_END = 10 * BAR      # 드롭 직후 두 마디 (불꽃·충격파)
LOOP = 2 * BAR           # 반복 한 번 = 두 마디 = 여덟 박
AUDIO = "yesterday.m4a"  # web/a/ 안에 둔 노래 조각 (37.55초~94.3초)

# 마무리 화면 배치 (행 번호)
LOGO_CY = 16                           # 동그란 로고의 중심 행
LOGO_R = 12.5                          # 로고 원판 반지름(행 단위). 가로로는 칸이 좁아서 1/CELL 배 칸을 쓴다
WREATH_R = 14.3                        # 원판을 두르는 화환의 바깥 반지름
GARLAND_ROWS = (31, 46)                # 전구 줄 두 가닥
BANNER_TOP = 38                        # 큰 TRENDPORTAL 글씨는 로고 아래로
XMAS_RED = np.array([226, 38, 54])
LETTER = np.array([250, 250, 255])     # 큰 글씨 기본 색: 회색(200) 대신 진한 흰색이라 검은 바탕에서 또렷하다
LETTER_WARM = np.array([255, 226, 160])   # 숨을 들이쉴 때 번지는 따뜻한 색 (예전보다 진하게)
HOLLY = [XMAS_RED, np.array([70, 210, 110]), np.array([240, 246, 255])]   # 빨강·초록·하양 세 가지 크리스마스 색
# 원판 바탕: 참고 이미지처럼 가운데가 조금 밝은 짙은 녹색
# (검은 바탕에 글자로 칠하면 칸의 절반쯤만 색이 차서, 실제 이미지보다 밝게 잡아야 같은 녹색으로 보인다)
GREEN_IN, GREEN_OUT = np.array([52, 186, 102]), np.array([20, 112, 58])
LOGO = HERE / "assets" / "tp-icon-square.png"

random.seed(7)
RNG = np.random.default_rng(7)


# ── 1. 트란시스 사진 (D와 같은 귀 붙인 사진) ─────────

def with_ears():
    head = Image.open(PHOTO).convert("RGBA")
    src = Image.open(EAR_PHOTO).convert("RGBA")
    w, h = head.size
    img = Image.new("RGBA", (w, h + PAD), (0, 0, 0, 0))
    for box, x, base, scale, gain in EARS:
        ear = src.crop(box)
        ear = ear.resize((round(ear.width * scale), round(ear.height * scale)), Image.LANCZOS)
        a = np.asarray(ear).astype(float)
        a[..., 3] *= np.clip((1 - np.linspace(0, 1, ear.height)) / 0.35, 0, 1)[:, None]
        a[..., :3] = np.clip(a[..., :3] * gain, 0, 255)
        ear = Image.fromarray(a.astype(np.uint8))
        img.alpha_composite(ear, (x - ear.width // 2, base + PAD - ear.height))
    img.alpha_composite(head, (0, PAD))
    return img


IMG = with_ears()


def shrink(width):
    w, h = IMG.size
    rows = max(1, round(width * h / w * CELL))
    small = np.asarray(IMG.resize((width, rows), Image.LANCZOS)).astype(float)
    return small[..., :3], small[..., 3] / 255 > 0.5


def calibrate():
    # 밝기 기준을 다 나온 크기 하나로 고정한다. 크기마다 다시 재면 커지는 동안 얼굴이 깜빡인다
    rgb, inside = shrink(FACE_W)
    mean = rgb[inside].mean(axis=0)
    lum = (rgb * (mean.mean() / mean)) @ [0.299, 0.587, 0.114]
    return mean, np.sort(lum[inside])


CALIB = calibrate()


def face_grid(width):
    """가로 width칸 크기의 트란시스 → (글자 단계, 색, 안쪽 여부)"""
    rgb, inside = shrink(width)
    mean, ref = CALIB
    rgb = rgb * (mean.mean() / mean)
    lum = rgb @ [0.299, 0.587, 0.114]

    level = np.zeros_like(lum)
    level[inside] = np.interp(lum[inside], ref, np.linspace(0, 1, ref.size)) ** 1.25
    idx = (level * (len(RAMP) - 1)).round().astype(int)
    idx[inside & (idx == 0)] = 1

    gray = lum[..., None] + 1e-6
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    pink = np.clip(np.minimum(r - g, b - g) / 12, 0, 1)[..., None]
    tint = 1 + (rgb / gray - 1) * 4.0 * pink
    level = np.maximum(level, 0.62 * pink[..., 0])
    idx = np.maximum(idx, (0.62 * pink[..., 0] * (len(RAMP) - 1)).round().astype(int))
    color = np.clip(tint * (40 + 215 * level)[..., None], 0, 255)
    return idx, color, inside


# ── 2. 한 장면을 그리는 붓들 ──────────────────────────

class Canvas:
    def __init__(self):
        self.chars = np.full((ROWS, COLS), " ", dtype="<U1")
        self.rgb = np.zeros((ROWS, COLS, 3))
        self.hchars = None    # 로고 고해상도 층 (마무리 장면에서만 채운다)
        self.hrgb = None

    def put(self, r, c, ch, color):
        r, c = int(round(r)), int(round(c))
        if 0 <= r < ROWS and 0 <= c < COLS:
            self.chars[r, c] = ch
            self.rgb[r, c] = np.clip(color, 0, 255)   # 255를 넘기면 내보낼 때 색이 뒤집힌다


# 화면의 모든 칸을 포털 중심 기준 극좌표로 미리 계산해 둔다 (세로는 CELL로 펴서 동그랗게)
YY, XX = np.mgrid[0:ROWS, 0:COLS]
RHO = np.hypot(XX - CX, (YY - CY) / CELL) + 1e-6
PHI = np.arctan2((YY - CY) / CELL, XX - CX)


def ring_xy(radius, angle):
    return CY + radius * math.sin(angle) * CELL, CX + radius * math.cos(angle)


def slot_angle(i, count, phase=0.0):
    return phase + 2 * math.pi * i / count - math.pi / 2


def draw_noise(cv, density):
    hit = RNG.random((ROWS, COLS)) < density
    for r, c in zip(*np.nonzero(hit)):
        v = RNG.integers(50, 140)
        cv.put(r, c, random.choice(GLITCH), (v, v, v))


def draw_vortex(cv, pa, pb, strength, reach=48):
    """화면 전체에 깔리는 은하 모양 소용돌이.
    pa: 큰 나선 팔 다섯 개의 회전, pb: 반대로 도는 잔결의 회전 (둘 다 라디안)"""
    if strength <= 0.01:
        return
    arms = np.sin(5 * PHI + 6.0 * np.log(RHO) - pa)
    fine = np.sin(13 * PHI - 9.0 * np.log(RHO) + pb)
    near = np.clip(1 - RHO / reach, 0, 1)            # 중심에 가까울수록 1
    v = (0.68 * arms + 0.32 * fine) * (0.4 + 0.6 * near)
    on = (v > -0.05) & (RHO > 2.2) & (near > 0)
    level = np.clip((v + 0.05) / 0.85, 0, 1)
    idx = np.minimum((level * len(VORTEX)).astype(int), len(VORTEX) - 1)
    bright = strength * (0.35 + 0.65 * level) * (0.45 + 0.55 * near)
    # 바깥은 회색, 안쪽일수록 분홍으로 물든다
    col = (1 - near[..., None] ** 1.5) * 255 + near[..., None] ** 1.5 * PINK
    color = col * bright[..., None]
    cv.chars[on] = np.array(list(VORTEX))[idx[on]]
    cv.rgb[on] = color[on]


def draw_core(cv, t, strength):
    # 포털 한가운데의 맥박 치는 빛 덩어리
    pulse = 2.2 + 0.8 * math.sin(t * 9)
    core = RHO < pulse
    halo = (RHO >= pulse) & (RHO < pulse + 1.6)
    cv.chars[core] = "@"
    cv.rgb[core] = (255 * strength, 235 * strength, 250 * strength)
    cv.chars[halo] = "*"
    cv.rgb[halo] = PINK * strength


def draw_ring(cv, radius, count, phase, bright, landed=None):
    for i in range(count):
        if landed is not None and not landed[i]:
            continue
        ch = RING_TEXT[i % len(RING_TEXT)]
        if ch != " ":
            r, c = ring_xy(radius, slot_angle(i, count, phase))
            cv.put(r, c, ch, (255 * bright,) * 3)


def draw_shock(cv, radius, strength):
    # 트란시스가 나오는 순간 한 번 퍼지는 충격파
    band = np.abs(RHO - radius) < 1.2
    cv.chars[band] = "*"
    cv.rgb[band] = np.array([255, 240, 252]) * strength


def draw_face(cv, width, glitch=0.0, glow=0.0, shimmer=None, blink=False):
    idx, color, inside = face_grid(width)
    rows, cols = idx.shape
    top, left = round(CY - rows / 2), round(CX - cols / 2)
    if shimmer is not None:
        idx = np.clip(idx + shimmer[:rows, :cols] * inside, 1, len(RAMP) - 1)
    for r in range(rows):
        for c in range(cols):
            if not inside[r, c]:
                continue
            ch = RAMP[idx[r, c]]
            if glitch and random.random() < glitch:
                ch = random.choice(GLITCH)              # 아직 덜 건너온 칸
            col = (1 - glow) * color[r, c] + glow * 255
            cv.put(top + r, left + c, ch, col)
    if blink:
        w, h = IMG.size
        fur = color[inside].mean(axis=0)
        for ex, ey, er in EYES:
            ecx, ecy = left + ex / w * cols, top + ey / h * rows
            rx, ry = er / w * cols, er / h * rows
            for r in range(int(ecy - ry), int(ecy + ry) + 1):
                for c in range(int(ecx - rx), int(ecx + rx) + 1):
                    if ((c - ecx) / rx) ** 2 + ((r - ecy) / ry) ** 2 <= 1:
                        line = abs(r - ecy) < 0.6
                        cv.put(r, c, "-" if line else "=", fur * (0.45 if line else 1))


def ease(u):
    u = min(max(u, 0), 1)
    return u * u * (3 - 2 * u)


# ── 3. 큰 글씨와 입자 준비 ────────────────────────────

def banner_cells():
    """큰 TRENDPORTAL → (기본 칸, 굵은 칸, 왼쪽 열, 너비)
    굵은 칸 = 가로로 이어진 점마다 오른쪽 한 칸을 덧댄 것 (세로 획이 2칸 → 3칸)"""
    pitch = 10                                 # 굵어진 글자(9칸) + 사이 1칸
    width = len(WORD) * pitch - 1
    left, top = CX - width // 2, BANNER_TOP
    base = []
    for k, letter in enumerate(WORD):
        for y, line in enumerate(FONT[letter]):
            for x, dot in enumerate(line):
                if dot == "#":
                    for dx in (0, 1):
                        base.append((top + y, left + k * pitch + x * 2 + dx))
    lit = set(base)
    bold = base + [(r, c + 1) for r, c in base if (r, c + 1) not in lit]
    return base, bold, left, width


def plan_particles(cells):
    """글씨 칸 하나하나를 고리 글자 자리 하나에 짝짓는다.
    각도 순서대로 짝지어야 입자들이 엉키지 않고 한 방향으로 휘감겨 들어간다"""
    slots = [(k, i) for k, (_, count, _, _) in enumerate(RINGS) for i in range(count)]
    slots.sort(key=lambda s: slot_angle(s[1], RINGS[s[0]][1]) % (2 * math.pi))
    by_angle = sorted(cells, key=lambda rc: math.atan2((rc[0] - CY) / CELL, rc[1] - CX) % (2 * math.pi))
    plan = []
    for n, slot in enumerate(slots):
        r, c = by_angle[n % len(by_angle)]
        # 마지막 값 = 출발 지연(초): 로고가 왼쪽 글자부터 차례로 채워진다
        plan.append((r, c, slot, (c - CX + 54) / 108 * 0.5 + RNG.random() * 0.1))
    return plan


# ── 4. 장면 만들기 ────────────────────────────────────

def ring_phase(k, ts):
    # 고리마다 속도가 다르고, 조금씩 빨라졌다 느려졌다 출렁인다
    return 2 * math.pi * RINGS[k][2] * ts * (1 + 0.6 * math.sin(ts * 1.7))


def shimmer(p):
    # 털이 바람에 일렁이듯 글자가 한 칸씩 오르내린다
    wave = np.sin(XX * 0.31 + YY * 0.17 + p) * np.sin(YY * 0.23 - XX * 0.07 - 2 * p)
    return np.where(wave > 0.55, 1, np.where(wave < -0.55, -1, 0))


# ── 연말 장식 ─────────────────────────────────────────
# 모든 장식은 tau(반복 안에서의 위치, 0→1 = 두 마디)의 주기 함수로 만든다.
# 정수 배로만 돌게 해야 반복의 끝과 처음이 끊김 없이 이어진다. tau * 8 = 지금 몇 번째 박인지.

GOLD = np.array([255, 205, 110])
ICE = np.array([214, 230, 255])
BULBS = [np.array(c) for c in ((255, 84, 84), (255, 205, 110), (110, 225, 140), (236, 150, 222), (140, 190, 255))]

# 눈송이: (x, 처음 y, 한 반복에 화면을 몇 번 지나는지, 가까운 정도 0~1)
#         가까운 눈일수록 크고 빠르게 떨어져서 깊이감이 생긴다
SNOW = []
for _ in range(340):
    near = RNG.random()
    SNOW.append((RNG.random() * COLS, RNG.random() * ROWS, 1 + int(near > 0.7) + int(near > 0.93), near))
# 반짝이: (행, 열, 몇 번째 박에 반짝일지 0~3)
SPARKS = [(RNG.uniform(1, 56), RNG.uniform(3, COLS - 3), int(RNG.integers(0, 4))) for _ in range(110)]
# 드롭 불꽃: (방향, 속도, 색) — 크리스마스 세 색 + 금색
BURST = [(RNG.uniform(0, 2 * math.pi), RNG.uniform(10, 46), (HOLLY + [GOLD])[i % 4]) for i in range(280)]
# 큰 글씨 둘레의 반짝이: (행, 열, 반짝일 박 0~3, 색 번호, 흔들림 위상)
GLITTER = [(RNG.uniform(BANNER_TOP - 3.5, BANNER_TOP + 7.5), RNG.uniform(CX - 54, CX + 54),
            int(RNG.integers(0, 4)), int(RNG.integers(0, 3)), RNG.random()) for _ in range(150)]
# 로고 원판 안에서 내리는 눈: (가로 위치 -1~1, 처음 높이 0~1, 크기 0~1)
DISC_SNOW = [(RNG.uniform(-1, 1), RNG.random(), RNG.random()) for _ in range(70)]
# 포털로 빨려 드는 먼지: (처음 반지름, 각도, 한 바퀴 도는 속도)
DUST = [(RNG.uniform(4, 62), RNG.uniform(0, 2 * math.pi), RNG.uniform(0.6, 1.4)) for _ in range(320)]


def kick(tau):
    # 박마다 "쿵": 박이 시작될 때 1, 금방 잦아든다
    return math.exp(-5 * ((tau * 8) % 1))


def draw_snow(cv, tau, strength):
    for x0, y0, k, near in SNOW:
        y = (y0 + tau * k * ROWS) % ROWS
        x = x0 + 1.6 * math.sin(2 * math.pi * (tau + near))      # 좌우로 살랑
        ch = "." if near < 0.4 else ("+" if near < 0.75 else ("*" if near < 0.95 else "o"))
        cv.put(y, x, ch, ICE * (0.3 + 0.7 * near) * strength)


def draw_dust(cv, ts, strength):
    """포털로 빨려 드는 먼지: 나선 팔 모양을 따라 돌며 안쪽으로 흘러 들어간다"""
    if strength <= 0.01:
        return
    for r0, a0, speed in DUST:
        rho = 3 + (r0 - 9 * speed * ts) % 59                     # 중심에 닿으면 바깥에서 다시 나온다
        th = a0 - 1.2 * math.log(rho) + 0.5 * speed * ts          # 소용돌이 팔(5φ + 6·log ρ)과 같은 휘어짐
        near = max(0.0, 1 - rho / 48)
        col = ((1 - near) * np.array([255, 255, 255]) + near * PINK) * strength * (0.45 + 0.55 * near)
        rr, cc = ring_xy(rho, th)
        cv.put(rr, cc, "." if near < 0.3 else ("+" if near < 0.65 else "*"), col)


def draw_glitter(cv, tau):
    """큰 글씨 둘레에서 빨강·초록·하양 반짝이가 자기 박마다 터진다"""
    for r, c, on_beat, k, ph in GLITTER:
        s = math.exp(-3.5 * ((tau * 8 - on_beat) % 4))
        r = r - 0.8 * math.sin(2 * math.pi * (tau + ph))           # 살짝 떠올랐다 가라앉는다
        if s > 0.1:
            cv.put(r, c, ".+*"[min(int(s * 3), 2)], HOLLY[k] * (0.35 + 0.65 * s))
        else:
            cv.put(r, c, ".", HOLLY[k] * 0.25)                     # 꺼진 동안에도 희미하게 남는다


def draw_ground(cv):
    # 바닥에 쌓인 눈 언덕
    for c in range(COLS):
        top = int(59 + 1.6 * math.sin(c * 0.11) + 1.0 * math.sin(c * 0.29 + 1))
        for r in range(top, ROWS):
            cv.put(r, c, "~" if r == top else ".:"[(r + c) % 2], ICE * (0.6 if r == top else 0.28))


def draw_sparks(cv, tau, strength):
    for r, c, on_beat in SPARKS:
        s = math.exp(-4 * ((tau * 8 - on_beat) % 4))           # 네 박에 한 번, 자기 차례 박에 반짝
        if s * strength > 0.08:
            cv.put(r, c, ".+*"[min(int(s * 3), 2)], GOLD * s * strength)


def draw_garland(cv, tau, strength):
    beat = int(tau * 8)
    for base in GARLAND_ROWS:
        for c in range(3, COLS - 3):
            u = (c - 3) / (COLS - 7)
            r = base + 2.6 * math.sin(math.pi * ((2 * u) % 1))
            cv.put(r, c, ".", (55 * strength,) * 3)               # 전선
            if (c - 3) % 5 == 2:
                b = (c - 3) // 5
                on = 1.0 if (b + beat) % 2 == 0 else 0.22          # 박마다 짝·홀 전구가 번갈아 켜진다
                cv.put(r + 1, c, "O" if on > 0.5 else "o", BULBS[b % len(BULBS)] * on * strength)


def draw_letters(cv, cells, left, tau, breath, glint):
    """큰 TRENDPORTAL. breath=숨쉬기 세기(0~1), glint=금빛 줄기 위치"""
    lit = set(cells)
    for r, c in cells:
        if (r + 1, c + 1) not in lit:
            cv.put(r + 1, c + 1, ":", (90, 90, 90))               # 그림자 (글자 위에는 안 찍는다)
    # 숨: 한 마디에 한 번 들이쉬고 내쉰다. 글자마다 조금씩 늦게
    def b_of(c):
        return 0.5 + 0.5 * math.sin(2 * math.pi * 2 * tau - (c - left) / 10 * 0.45)
    if breath > 0:                                                # 들이쉴 때 번지는 후광: 글자마다 빨강·초록·하양 차례로
        for r, c in cells:
            b = b_of(c) * breath
            if b < 0.4:
                continue
            halo = HOLLY[((c - left) // 10) % 3]
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (0, -2), (0, 2), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                if (r + dr, c + dc) not in lit:
                    cv.put(r + dr, c + dc, ":" if b > 0.75 else ".", halo * min(1.0, (b - 0.3) * 1.1))
    for r, c in cells:
        b = b_of(c) * breath
        if 0 <= (c - left) - (r - BANNER_TOP) * 3 - glint < 6:
            cv.put(r, c, "%", np.array([255, 236, 170]))          # 금빛 줄기
        else:
            col = (1 - b) * LETTER + b * LETTER_WARM
            cv.put(r, c, "@", col)                                # 늘 가장 빽빽한 글자 → 획이 굵어 보인다
    tops = {}                                                     # 글자 윗면에 쌓인 눈
    for r, c in cells:
        tops[c] = min(r, tops.get(c, r))
    for c, r in tops.items():
        if c * 37 % 100 < 100 * breath:
            cv.put(r - 1, c, "~", np.array([240, 246, 255]))


# 로고 중심 기준 거리(행 단위). 가로는 CELL을 곱해 펴야 화면에서 동그랗다
LD = np.hypot((XX - CX) * CELL, YY - LOGO_CY)
# 원판 안쪽은 아래의 고해상도 층이 그린다 → 기본 격자에서는 비워 둔다.
# 고해상도 칸의 중심은 기본 칸 중심에서 최대 0.29행 떨어져 있어서, 0.3만큼 넉넉히 비워야 겹치지 않는다
DISC = LD <= LOGO_R + 0.3
WREATH = (LD > LOGO_R + 0.3) & (LD <= WREATH_R)
BERRIES = 20                               # 화환에 달린 빨간 열매 송이 수

# ── 로고 고해상도 층 ──
# 화면 전체 격자(112칸)로는 로고 원판이 가로 45칸뿐이라 Tp 윤곽이 계단처럼 거칠다.
# 원판 부분만 글자 크기를 절반으로 줄여 가로·세로 2배 촘촘한 격자에 따로 그린다 (아스키 느낌은 그대로).
HI = 2                                     # 기본 칸 하나 = 고해상도 칸 HI x HI
HI_TOP, HI_LEFT = LOGO_CY - 13, CX - 23    # 이 층이 덮는 사각형의 왼쪽 위 (기본 칸 좌표)
HI_ROWS, HI_COLS = 27 * HI, 47 * HI
_hr, _hc = np.mgrid[0:HI_ROWS, 0:HI_COLS]
HY = HI_TOP + (_hr + 0.5) / HI - 0.5       # 고해상도 칸 중심을 기본 칸 좌표로 (기본 칸 중심이 정수가 되게)
HX = HI_LEFT + (_hc + 0.5) / HI - 0.5
HLD = np.hypot((HX - CX) * CELL, HY - LOGO_CY)
HDISC = HLD <= LOGO_R


def grow(mask):
    # 둘레 한 칸(8방향)만큼 넓힌 모양
    out = mask.copy()
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            out |= np.roll(np.roll(mask, dr, 0), dc, 1)
    return out


def logo_cover():
    """고해상도 칸마다 흰 Tp가 얼마나 덮는지(0~1). 칸 하나에 아이콘 픽셀 여러 개를 평균 낸다
    → 경계 칸은 0.5처럼 중간값이 나와서, 그 칸을 반쯤 밝게 칠하면 윤곽이 부드러워진다(안티에일리어싱)"""
    img = Image.open(LOGO).convert("L")
    s = img.width
    m = round(s * 0.06)                     # 네모 아이콘 가운데를 조금 잘라 원판에 꽉 차게 키운다
    icon = np.asarray(img.crop((m, m, s - m, s - m))).astype(float) / 255
    n = icon.shape[0]
    # 칸의 위·아래·왼·오른 경계를 아이콘 픽셀 좌표로
    v0 = ((HY - 0.5 / HI - LOGO_CY) / LOGO_R + 1) / 2 * n
    v1 = ((HY + 0.5 / HI - LOGO_CY) / LOGO_R + 1) / 2 * n
    u0 = ((HX - 0.5 / HI - CX) * CELL / LOGO_R + 1) / 2 * n
    u1 = ((HX + 0.5 / HI - CX) * CELL / LOGO_R + 1) / 2 * n
    # 적분 영상(누적합)으로 사각형 평균을 한 번에 구한다
    integ = np.pad(icon.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    def at(v, u):
        return integ[np.clip(v, 0, n).astype(int), np.clip(u, 0, n).astype(int)]
    v0, v1, u0, u1 = (np.round(a) for a in (v0, v1, u0, u1))
    area = np.maximum((v1 - v0) * (u1 - u0), 1)
    cover = (at(v1, u1) - at(v0, u1) - at(v1, u0) + at(v0, u0)) / area
    return np.where(HDISC, cover, 0)


COVER = logo_cover()
MARK = COVER >= 0.55                        # 꽉 찬 흰 글자 칸
EDGE = (COVER >= 0.2) & ~MARK               # 반쯤 걸친 윤곽 칸 → 반만 밝게
CANDY = grow(grow(MARK | EDGE)) & ~MARK & ~EDGE & HDISC   # 글자 둘레 두 칸: 빨강·하양 지팡이 사탕 줄무늬
FROST = grow(MARK | EDGE | CANDY) & ~MARK & ~EDGE & ~CANDY & HDISC   # 그 바깥 한 칸: 초록 빛
RIM = HDISC & (HLD > LOGO_R - 0.5)          # 원판 가장자리의 하얀 서리 테


def draw_tp(cv, tau, glow=0.0):
    """동그란 TP 로고: 짙은 녹색 원판에 눈이 내리고, 흰 Tp 둘레로 빨강·하양 줄무늬와 초록 빛,
    바깥은 빨간 열매와 하얀 전구가 달린 화환. 박마다 쿵 하고 밝아진다.
    원판은 고해상도 층(cv.hchars), 화환은 기본 격자에 그린다"""
    k = kick(tau)
    beat = int(tau * 8)
    white = np.array([255.0, 255, 255])

    # ── 기본 격자: 원판 자리를 비우고 화환을 두른다
    cv.chars[DISC] = " "
    leaf = (YY * 7 + XX * 13) % 3
    greens = np.array([[60, 200, 80], [36, 150, 60], [140, 235, 120]])   # 원판보다 밝아야 테가 구분된다
    cv.chars[WREATH] = np.array(list("%#&"))[leaf[WREATH]]
    cv.rgb[WREATH] = np.clip(greens[leaf[WREATH]] * (0.85 + 0.25 * k) * (1 - glow) + glow * white, 0, 255)

    # ── 고해상도 층: 원판
    hch = np.full((HI_ROWS, HI_COLS), " ", dtype="<U1")
    hrgb = np.zeros((HI_ROWS, HI_COLS, 3))
    # (1) 바탕: 스웨터 뜨개처럼 결을 엇갈린 짙은 녹색, 가운데가 밝다
    g = np.clip(1 - (HLD / LOGO_R) ** 2, 0, 1)[..., None]
    bg = (GREEN_OUT + (GREEN_IN - GREEN_OUT) * g) * (1 + 0.25 * k)
    knit = np.where((_hr + _hc) % 2 == 0, "#", "%")
    hch[HDISC], hrgb[HDISC] = knit[HDISC], bg[HDISC]
    hch[RIM], hrgb[RIM] = ":", ICE * 0.6
    # (2) 원판 안에서 내리는 눈 (한 반복에 원판을 한 번 지나간다 → 끊김 없이 이어진다)
    for u, v0, size in DISC_SNOW:
        y = LOGO_CY - LOGO_R + ((v0 + tau) % 1) * 2 * LOGO_R
        x = CX + u * LOGO_R / CELL + 0.8 * math.sin(2 * math.pi * (tau + size))
        hr, hc = int(round((y - HI_TOP + 0.5) * HI - 0.5)), int(round((x - HI_LEFT + 0.5) * HI - 0.5))
        if 0 <= hr < HI_ROWS and 0 <= hc < HI_COLS and HDISC[hr, hc] and not RIM[hr, hc]:
            hch[hr, hc] = "." if size < 0.45 else ("+" if size < 0.8 else "*")
            hrgb[hr, hc] = ICE * (0.55 + 0.45 * size)
    # (3) 글자 둘레: 바깥 초록 빛 → 빨강·하양 사선 줄무늬(박마다 한 칸씩 흐른다) → 흰 Tp
    hch[FROST], hrgb[FROST] = ":", np.array([120, 255, 150]) * (0.65 + 0.35 * k)
    stripe = ((_hr + _hc * 2) // 5 + beat) % 2 == 0
    hch[CANDY] = "#"
    hrgb[CANDY & stripe] = XMAS_RED * (0.9 + 0.2 * k)
    hrgb[CANDY & ~stripe] = white * 0.95
    wt = white * (0.88 + 0.12 * k)
    hch[MARK], hrgb[MARK] = "@", wt
    # 윤곽 칸: 덮인 만큼 흰색과 둘레 색(줄무늬)을 섞는다
    under = np.where(stripe[..., None], XMAS_RED, white * 0.95)
    mix = (COVER[..., None] - 0.2) / 0.35
    hch[EDGE] = "%"
    hrgb[EDGE] = (mix * wt + (1 - mix) * under)[EDGE]

    if glow:
        hrgb = (1 - glow) * hrgb + glow * white
    cv.hchars, cv.hrgb = hch, np.clip(hrgb, 0, 255)

    # ── 기본 격자: 화환의 열매와 전구 (한 반복에 열매 한 칸씩 돌아서 처음과 끝이 맞물린다)
    mid = (LOGO_R + 0.3 + WREATH_R) / 2
    for i in range(BERRIES):
        a = 2 * math.pi * (i + tau) / BERRIES
        for da, ch in ((-0.035, "o"), (0.0, "@"), (0.035, "o")):  # 열매 세 알 한 송이
            r, c = LOGO_CY + mid * math.sin(a + da), CX + mid * math.cos(a + da) / CELL
            cv.put(r, c, ch, XMAS_RED * (0.9 + 0.3 * k))
        b = a + math.pi / BERRIES                                   # 열매 사이의 하얀 전구: 박마다 번갈아 켜진다
        on_ = (i + beat) % 2 == 0
        r, c = LOGO_CY + mid * math.sin(b), CX + mid * math.cos(b) / CELL
        cv.put(r, c, "*" if on_ else ".", white * (1.0 if on_ else 0.35))
    # 화환 위에 쌓인 눈
    for c in range(COLS):
        dx = (c - CX) * CELL
        if abs(dx) < WREATH_R * 0.8:
            cv.put(LOGO_CY - math.sqrt(WREATH_R ** 2 - dx * dx) - 0.6, c, "~", np.array([240, 246, 255]))


def draw_burst(cv, s):
    # 드롭 순간 로고에서 터지는 불꽃: 빠르게 퍼지다 감속하고, 중력에 살짝 떨어진다
    if s > 1.8:
        return
    fade = 1 - s / 1.8
    for ang, speed, col in BURST:
        dist = speed * (1 - math.exp(-3 * s))
        r = LOGO_CY + dist * math.sin(ang) * CELL + 5 * s * s
        c = CX + dist * math.cos(ang)
        cv.put(r, c, "*" if fade > 0.5 else ".", col * fade)


def draw_shock_at(cv, cy, radius, strength):
    band = np.abs(np.hypot(XX - CX, (YY - cy) / CELL) - radius) < 1.2
    cv.chars[band] = "*"
    cv.rgb[band] = np.array([255, 240, 252]) * strength


def draw_finale(cv, cells, left, width, tau, since_drop=None):
    """마무리 한 장면. since_drop이 있으면 드롭 직후 (불꽃·충격파·하얗게 번쩍)"""
    draw_snow(cv, tau, 1.0)
    draw_ground(cv)
    draw_sparks(cv, tau, 1.0)
    draw_garland(cv, tau, 1.0)
    draw_glitter(cv, tau)
    breath = 1.0 if since_drop is None else min(1.0, since_drop / BEAT)
    draw_letters(cv, cells, left, tau, breath, tau / 0.35 * (width + 40) - 20)
    glow = 0.0 if since_drop is None else max(0.0, 1 - since_drop / 0.6)
    draw_tp(cv, tau, glow)
    if since_drop is not None:
        draw_burst(cv, since_drop)
        if since_drop < 0.8:
            draw_shock_at(cv, LOGO_CY, 3 + 70 * since_drop, 1 - since_drop / 0.8)


def build_frames():
    frames = []
    build = round(DROP_END * FPS)

    idx, color, inside = face_grid(FACE_W)
    rows, cols = idx.shape
    top, left = round(CY - rows / 2), round(CX - cols / 2)
    # 칸마다 "그려지는 순간": 위에서 아래로 + 약간의 흔들림 (D와 같은 방식)
    reveal = (NOISE_END * 0.5 + np.arange(rows)[:, None] / rows * (SCAN_END - NOISE_END - 0.6)
              + RNG.random((rows, cols)) * 0.5)

    # 입자(264개)는 기본 칸(250개)에 하나씩 날아가고, 도착할 때 오른쪽 덧댄 칸까지 같이 칠한다
    # → 굵은 칸(326개)을 입자 수보다 많이 만들어도 빈 칸 없이 채워진다
    base, cells, b_left, b_width = banner_cells()
    extra = set(cells) - set(base)             # 덧댄 칸만 (기본 칸은 제 입자가 칠한다)
    plan = plan_particles(base)
    fly_len = DROP - SPIN_END - 0.8            # 드롭 직전에 마지막 글자가 박히도록

    for f in range(build):
        t = f / FPS
        to = t - HELLO_END                              # 포털이 열리기 시작한 뒤 흐른 시간
        cv = Canvas()

        if t < SCAN_END:                                # (1) 잡음 속에서 트란시스가 그려진다
            draw_noise(cv, 0.08 * min(t / NOISE_END, 1) * max(0.0, 1 - t / SCAN_END))
            for r in range(rows):
                for c in range(cols):
                    if not inside[r, c]:
                        continue
                    d = t - reveal[r, c]
                    if d < -0.4:
                        continue
                    if d < 0:
                        cv.put(top + r, left + c, random.choice(GLITCH), (235, 245, 255))
                    else:
                        k = min(d / 0.6, 1)             # 하얗게 번쩍였다가 제 색으로 식는다
                        cv.put(top + r, left + c, RAMP[idx[r, c]], (1 - k) * 255 + k * color[r, c])

        elif t < HELLO_END:                             # (2) 인사: 털이 일렁이고 눈을 한 번 깜빡
            p = 2 * math.pi * (t - SCAN_END) / (HELLO_END - SCAN_END)
            draw_face(cv, FACE_W, shimmer=shimmer(p), blink=abs(t - SCAN_END - 0.9) < 0.07)

        elif t < SPIN_END:                              # (3) 뒤로 포털이 열리고 → 빨려 들어간다
            opened = ease(to / (OPEN_END - HELLO_END))
            dive = ease((t - OPEN_END) / (DIVE_END - OPEN_END))
            draw_vortex(cv, 5 * to, 7 * to, 0.9 * opened)
            draw_dust(cv, to, opened)
            for k, (radius, count, speed, bright) in enumerate(RINGS):
                wobble = 1 + 0.04 * math.sin(to * 6 + radius)
                # 고리는 바깥에서 조여 들어오며 나타난다
                draw_ring(cv, radius * wobble * (1.6 - 0.6 * opened), count, ring_phase(k, to), bright * opened)
            if t < DIVE_END:
                width = max(2, round(FACE_W * (1 - 0.95 * dive)))
                draw_face(cv, width, glitch=0.6 * dive, glow=0.8 * dive)
            else:
                draw_core(cv, to, 1.0)                  # 들어간 자리가 빛 덩어리가 된다
                draw_shock(cv, 3 + 60 * (t - DIVE_END), max(0.0, 1 - (t - DIVE_END) / 0.7))

        elif t < DROP:                                  # (4) 고리 글자들이 날아가 큰 글씨가 된다
            tf = t - SPIN_END
            fade = 1 - ease(tf / (DROP - SPIN_END))
            draw_vortex(cv, 5 * to, 7 * to, 0.9 * fade)
            draw_dust(cv, to, fade)
            draw_core(cv, to, fade)
            gone = [np.zeros(count, bool) for _, count, _, _ in RINGS]
            for r0, c0, (k, i), delay in plan:
                radius, count, _, _ = RINGS[k]
                u = (tf - delay) / fly_len
                if u <= 0:
                    continue                            # 아직 고리에 남아 있다
                gone[k][i] = True
                if u >= 1:                              # 도착: 하얗게 번쩍였다가 글자 색으로 잠긴다
                    k2 = min((u - 1) * fly_len / 0.4, 1)
                    col = (1 - k2) * np.array([255, 245, 252]) + k2 * LETTER
                    cv.put(r0, c0, "@", col)
                    if (r0, c0 + 1) in extra:
                        cv.put(r0, c0 + 1, "@", col)
                    continue
                th0 = slot_angle(i, count, ring_phase(k, SPIN_END - HELLO_END + delay))
                x1, y1 = c0 - CX, (r0 - CY) / CELL
                rho1, th1 = math.hypot(x1, y1), math.atan2(y1, x1)
                turn = (th1 - th0) % (2 * math.pi) + 2 * math.pi   # 한 바퀴 더 돌며 풀려 나간다
                for back, dim in ((0.16, 0.2), (0.12, 0.3), (0.08, 0.45), (0.04, 0.65), (0.0, 1.0)):
                    e = ease(u - back)
                    rr, cc = ring_xy(radius + (rho1 - radius) * e, th0 + turn * e)
                    tail = PINK * dim if back else np.array([255, 245, 252])
                    cv.put(rr, cc, "@" if back == 0 else ".:*+"[min(int(dim * 4), 3)], tail)
            for k, (radius, count, _, bright) in enumerate(RINGS):
                draw_ring(cv, radius, count, ring_phase(k, to), bright, ~gone[k])

        else:                                           # (5) 드롭! TP 로고가 터지고 연말 장식이 한꺼번에
            since = t - DROP
            draw_finale(cv, cells, b_left, b_width, since / LOOP, since_drop=since)

        frames.append((cv.chars, cv.rgb, cv.hchars, cv.hrgb))

    # (6) 반복 두 마디: 로고가 박마다 쿵, 글자가 마디마다 숨쉬고, 전구가 박마다 깜빡
    n = round(LOOP * FPS)
    for f in range(n):
        cv = Canvas()
        draw_finale(cv, cells, b_left, b_width, f / n)
        frames.append((cv.chars, cv.rgb, cv.hchars, cv.hrgb))

    return frames, (ROWS, COLS), build


# ── 5. 내보내기 ───────────────────────────────────────

PAL = "".join(chr(i) for i in range(35, 127) if chr(i) not in "\\")


def export_web(frames, shape, build):
    rows, cols = shape
    # 기본 격자와 로고 고해상도 층의 색을 한꺼번에 모아 90색 팔레트 하나로 줄인다
    flat = [rgb.reshape(-1, 3) for _, rgb, _, _ in frames] + [h.reshape(-1, 3) for *_, h in frames if h is not None]
    stack = np.concatenate(flat).astype(np.uint8)[:, None, :]
    q = Image.fromarray(stack).quantize(colors=90, method=Image.Quantize.MEDIANCUT)
    pal = np.array(q.getpalette()[: 90 * 3]).reshape(-1, 3)
    ids = np.asarray(q).ravel()
    n_main = rows * cols
    n_hi = HI_ROWS * HI_COLS
    out, at, hi_at = [], 0, len(frames) * n_main
    for ch, _, hch, hrgb in frames:
        item = ["".join(ch.ravel()), "".join(PAL[i] for i in ids[at:at + n_main])]
        at += n_main
        if hch is not None:                     # 로고가 있는 장면만 고해상도 층을 덧붙인다
            item += ["".join(hch.ravel()), "".join(PAL[i] for i in ids[hi_at:hi_at + n_hi])]
            hi_at += n_hi
        out.append(item)

    data = {
        "rows": rows, "cols": cols, "fps": FPS, "build": build,
        # 플레이어가 노래 시계에 맞춰 반복 구간을 고르도록 (프레임 수로만 세면 박이 조금씩 밀린다)
        "build_sec": DROP_END, "loop_sec": LOOP, "audio": AUDIO,
        "palette": ["#%02x%02x%02x" % tuple(c) for c in pal],
        "frames": out,
        # 고해상도 층의 자리(기본 칸 좌표)와 배율: 플레이어가 글자를 1/HI 크기로 그 위치에 그린다
        "hi": {"top": HI_TOP, "left": HI_LEFT, "rows": HI_ROWS, "cols": HI_COLS, "scale": HI},
        "source": Path(__file__).read_text(encoding="utf-8"),
        "name": Path(__file__).name,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("window.ART = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"{OUT.relative_to(HERE)}  {len(frames)} frames  {rows}x{cols}  {OUT.stat().st_size // 1024} KB")


def play_terminal(frames):
    sys.stdout.write("\x1b[2J\x1b[?25l")
    try:
        for chars, rgb, *_ in frames:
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


def save_png(frames, path, which=-1):
    chars, rgb, hch, hrgb = frames[which]
    font = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 14)
    small = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 7)
    cw = 8.4
    ch = cw / CELL
    img = Image.new("RGB", (int(chars.shape[1] * cw), int(chars.shape[0] * ch)), "black")
    draw = ImageDraw.Draw(img)
    for r in range(chars.shape[0]):
        for c in range(chars.shape[1]):
            if chars[r, c] != " ":
                draw.text((c * cw, r * ch), chars[r, c], font=font, fill=tuple(rgb[r, c].astype(int)))
    if hch is not None:                        # 로고 고해상도 층: 절반 크기 글자
        for r in range(HI_ROWS):
            for c in range(HI_COLS):
                if hch[r, c] != " ":
                    draw.text(((HI_LEFT + c / HI) * cw, (HI_TOP + r / HI) * ch), hch[r, c], font=small,
                              fill=tuple(hrgb[r, c].astype(int)))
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
