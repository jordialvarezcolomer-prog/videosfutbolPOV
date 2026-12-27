"""Sintetiza el ambiente sonoro (numpy, sin samples de terceros). python build_audio.py"""
import wave
from pathlib import Path
import numpy as np
SR = 48000; OUT = Path(__file__).parent; rng = np.random.default_rng(28)
def save(n, x, peak=.8):
    x = x / max(np.abs(x).max(), 1e-9) * peak
    with wave.open(str(OUT / f"{n}.wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype("<i2").tobytes())
T = lambda d: np.arange(int(d * SR)) / SR
def band(x, lo, hi, s=1.0):
    F = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); F *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** (4 * s)); return np.fft.irfft(F, len(x))
def slow(n, hz):                                         # modulación periódica: el bucle no salta
    F = np.zeros(n // 2 + 1, complex); k = max(2, int(hz * n / SR)); F[1:k] = rng.normal(size=k - 1) + 1j * rng.normal(size=k - 1); y = np.fft.irfft(F, n); return y / np.abs(y).max()
def crowd(d, bright, voices):
    n = int(d * SR); x = band(rng.normal(size=n), 180, 900 * bright) * 1.0 + band(rng.normal(size=n), 700, 2600 * bright) * .45; x *= 1 + .35 * slow(n, 1.5); t = T(d)
    for _ in range(voices):                              # voces sueltas: vocales con formantes
        f0 = rng.uniform(140, 420); L = int(rng.uniform(.4, 1.4) * SR); s = rng.integers(0, n); tt = np.arange(L) / SR; ph = 2 * np.pi * np.cumsum(f0 * (1 + .06 * np.sin(2 * np.pi * rng.uniform(.5, 5) * tt))) / SR
        v = sum(np.sin(ph * h) / h ** .8 * np.exp(-(((f0 * h) - 800) / 700) ** 2) for h in range(1, 9)) * np.sin(np.pi * tt / tt[-1]) ** 2; np.add.at(x, (s + np.arange(L)) % n, v * rng.uniform(.01, .05) * x.std() * 8)
    return x
save("crowd_loop", crowd(12, 1, 160), .6)
d = 7; r = crowd(d, 1.7, 420); t = T(d); save("crowd_roar", r * (1 - np.exp(-t / .18)) * np.exp(-np.maximum(t - 3.2, 0) / 2.2), .9)
t = T(.22); save("touch", np.sin(2 * np.pi * (95 * t + 22 * (1 - np.exp(-t * 60)) / 6)) * np.exp(-t * 38) + band(rng.normal(size=len(t)), 600, 3500) * np.exp(-t * 150) * 1.2, .7)
t = T(.4); save("kick", np.sin(2 * np.pi * (62 * t + 1.6 * (1 - np.exp(-t * 45)))) * np.exp(-t * 16) + band(rng.normal(size=len(t)), 500, 5000) * np.exp(-t * 90) * 1.6, .95)
t = T(.7); save("net", band(rng.normal(size=len(t)), 1800, 8000) * np.exp(-t * 7) * (1 - np.exp(-t * 60)) * (1 + .5 * np.sin(2 * np.pi * 31 * t)), .5)
t = T(.9); x = band(rng.normal(size=len(t)), 150, 1600); save("whoosh", x * np.exp(-((t - .4) / .17) ** 2) + .8 * np.sin(2 * np.pi * (90 * t - 40 * t * t)) * np.exp(-((t - .45) / .25) ** 2) * x.std(), .7)
t = T(.18); save("cut", band(rng.normal(size=len(t)), 900, 6000) * np.exp(-((t - .06) / .03) ** 2), .6)
t = T(1.0); hb = lambda o, a: a * np.sin(2 * np.pi * 52 * (t - o)) * np.exp(-(np.maximum(t - o, 0)) * 17) * (t > o); save("heartbeat", hb(.02, 1) + hb(.27, .7), .9)
def whistle(d): t = T(d); return (np.sin(2 * np.pi * (2950 * t + 14 * np.sin(2 * np.pi * 34 * t) / 6)) + .5 * np.sin(2 * np.pi * 3090 * t)) * (1 + .5 * np.sin(2 * np.pi * 34 * t)) * np.minimum(1, t * 60) * np.minimum(1, (d - t) * 40)
save("whistle", np.concatenate([whistle(.55), np.zeros(2000)]), .5)
