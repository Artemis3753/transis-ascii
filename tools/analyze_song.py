# 노래의 박자와 세기 변화를 재서, 예열 구간과 하이라이트(드롭)를 찾는다
import sys
import numpy as np
import librosa

y, sr = librosa.load(sys.argv[1], sr=22050, mono=True)
tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
bt = librosa.frames_to_time(beats, sr=sr)
print("tempo", np.round(tempo, 2), "beats", len(bt), "first beats", np.round(bt[:8], 2))

# 1초 단위 소리 크기(RMS)와 저음 세기 → 곡의 구조가 보인다
hop = 512
rms = librosa.feature.rms(y=y, hop_length=hop)[0]
S = np.abs(librosa.stft(y, hop_length=hop))
freqs = librosa.fft_frequencies(sr=sr)
low = S[freqs < 150].mean(axis=0)
onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
t = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)
for sec in range(0, int(t[-1]) + 1):
    m = (t >= sec) & (t < sec + 1)
    r, l, o = rms[m].mean(), low[m].mean(), onset[m].mean()
    print(f"{sec:4d}s  rms {r:.3f} {'#' * int(r * 120):<40} low {l:6.2f} {'=' * int(l / 2):<30} onset {o:4.1f}")
