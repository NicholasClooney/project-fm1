# M100: do my rebuilds equal the Duet listening files, and does anything of the original recording hide in them?
# usage: python -I compare_listen.py <duet.mp3> <my.wav> <original.wav> <tmpdir> [gain_mode: mix|drums:<mix.wav>]
import sys, subprocess, numpy as np, soundfile as sf, scipy.signal as ss
SR = 44100; BAR = 105808
duet_mp3, mine_wav, orig_wav, tmp, mode = sys.argv[1:6]


def dec(mp3, out):
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mp3, '-c:a', 'pcm_s16le', out], check=True)
    return sf.read(out)[0]


def enc(sig, name):
    sf.write(f'{tmp}/{name}.wav', np.clip(sig, -1, 1), SR, subtype='PCM_16')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{tmp}/{name}.wav', '-b:a', '192k', f'{tmp}/{name}.mp3'], check=True)
    return dec(f'{tmp}/{name}.mp3', f'{tmp}/{name}_dec.wav')


def lag(a, b, n=SR * 8):
    x = a[:n].sum(1); y = b[:n].sum(1)
    c = ss.correlate(x, y, mode='full', method='fft'); return int(np.argmax(c) - (len(y) - 1))


def align(a, b):
    k = lag(a, b)
    if k > 0: a = a[k:]
    elif k < 0: b = b[-k:]
    L = min(len(a), len(b)); return a[:L], b[:L], k


db = lambda x: 10 * np.log10(np.mean(x ** 2) + 1e-20)
orig = sf.read(orig_wav)[0]; mine = sf.read(mine_wav)[0]
if mode == 'mix':
    L = min(len(orig), len(mine)); g = np.sqrt((orig[:L] ** 2).mean() / (mine[:L] ** 2).mean()); g = min(g, 0.99 / np.abs(mine).max())
else:
    mix = sf.read(mode.split(':', 1)[1])[0]; L = min(len(orig), len(mix)); g = np.sqrt((orig[:L] ** 2).mean() / (mix[:L] ** 2).mean())
    g = min(g, 0.99 / np.abs(mix).max()); g = min(g, 0.99 / np.abs(mine).max())
print('gain by the export recipe: %.3f dB' % (20 * np.log10(g)))
duet = dec(duet_mp3, f'{tmp}/duet_dec.wav'); print('duet mp3 decoded: %d samples = %.3f s; my file %d samples' % (len(duet), len(duet) / SR, len(mine)))
mineg = mine * g
a, b, k = align(duet, mineg); gfit = float((a * b).sum() / (b * b).sum())
print('lag %d samples; least-squares gain of duet against mine*g: %.4f (%.3f dB)' % (k, gfit, 20 * np.log10(gfit)))
r = a - b; print('duet mp3 minus my wav: residual %.1f dB below the signal' % (db(a) - db(r)))
self_ = enc(mineg, 'mine'); a2, b2, k2 = align(self_, mineg); r2 = a2 - b2
print('my wav through the same mp3 step, minus my wav: residual %.1f dB below (lag %d)' % (db(a2) - db(r2), k2))
a3, b3, k3 = align(duet, self_); r3 = a3 - b3
print('duet mp3 minus my mp3 (both decoded): residual %.1f dB below (lag %d), max abs diff %.6f, identical samples %.2f%%' % (
    db(a3) - db(r3), k3, float(np.abs(r3).max()), 100 * float((r3 == 0).mean())))
# what is left over, bar by bar, against codec noise and against the original
o = orig[:len(a)] if k >= 0 else orig[-k:][:len(a)]
print('bar: duet-residual dB | own mp3 residual dB | corr(residual, original) | corr(duet, original) | corr(mine, original)')
worst = 0
for bar in range(28):
    s = slice(bar * BAR, (bar + 1) * BAR)
    if s.stop > min(len(r), len(r2), len(o)): break
    cc = lambda x, y: float((x * y).sum() / np.sqrt((x * x).sum() * (y * y).sum() + 1e-20))
    c = cc(r[s], o[s]); worst = max(worst, abs(c))
    print('%2d: %6.1f | %6.1f | %+.3f | %+.3f | %+.3f' % (bar + 1, db(r[s]), db(r2[s]), c, cc(a[s], o[s]), cc(b[s], o[s])))
print('largest |corr(residual, original)| over the bars: %.3f' % worst)
