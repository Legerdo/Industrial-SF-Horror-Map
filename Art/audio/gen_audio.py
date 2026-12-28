"""Synthesised sound set for NB-7 (original work, no samples). 48 kHz mono 16 bit; loops are seamless.
usage: python gen_audio.py [name ...]"""
import os, sys, numpy as np, soundfile as sf
from scipy import signal as sg
O = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); SR = 48000
def g(n, seed): return np.random.default_rng(seed).standard_normal(int(n*SR))
def loopnoise(sec, lo, hi, slope, seed):
    n = int(sec*SR); f = np.fft.rfftfreq(n, 1/SR); a = np.where(f > 0, np.maximum(f, 1)**(-slope/2), 0)/(1+(lo/np.maximum(f, .01))**4)/(1+(f/hi)**4); x = np.fft.irfft(np.fft.rfft(np.random.default_rng(seed).standard_normal(n))*a, n); return x/np.abs(x).max()
def lfo(sec, k, seed, depth):
    t = np.arange(int(sec*SR))/SR/sec; r = np.random.default_rng(seed); x = sum(r.normal()*np.sin(2*np.pi*(i*t+r.random())) for i in range(1, k+1)); return 1+depth*x/np.abs(x).max()
def tone(sec, f, seed=0): f = round(f*sec)/sec; return np.sin(2*np.pi*(f*np.arange(int(sec*SR))/SR+seed*.37))
def modes(sec, fs, decay, seed, spread=.4):
    t = np.arange(int(sec*SR))/SR; r = np.random.default_rng(seed); return sum(r.uniform(.3, 1)*np.sin(2*np.pi*f*t+r.uniform(0, 6))*np.exp(-t/(decay*(f/fs[0])**-spread)) for f in fs)
def verb(x, sec, seed, wet=.35, lp=4500):
    n = int(sec*SR); h = np.random.default_rng(seed).standard_normal(n)*np.exp(-np.arange(n)/SR*6.9/sec); b, a = sg.butter(2, lp/(SR/2)); h = sg.lfilter(b, a, h); h /= np.sqrt((h**2).sum()); return np.concatenate([x, np.zeros(n)])+wet*np.concatenate([sg.fftconvolve(x, h), [0]])[:len(x)+n]
def bp(x, lo, hi, o=2): return sg.sosfilt(sg.butter(o, [lo/(SR/2), hi/(SR/2)], 'band', output='sos'), x)
def env(n, a, d): t = np.arange(n)/SR; return np.minimum(t/a, 1)*np.exp(-np.maximum(t-a, 0)/d)
def w(name, x, peak=.7):
    x = np.asarray(x, np.float64); x = x-x.mean(); x = x/np.abs(x).max()*peak; sf.write(os.path.join(O, name+".wav"), x, SR, subtype="PCM_16")
S = {}
def reg(f): S[f.__name__] = f; return f
@reg
def S_Amb_Bed():      # structure-borne rumble plus distant air handling
    T = 24; x = .8*loopnoise(T, 22, 140, 1.6, 1)*lfo(T, 5, 2, .45)+.24*loopnoise(T, 120, 900, 1.4, 3)*lfo(T, 7, 4, .5); x += .10*tone(T, 49.6)*lfo(T, 3, 5, .6)+.05*tone(T, 99.2, 1)+.03*tone(T, 147.7, 2)*lfo(T, 4, 6, .9); w("S_Amb_Bed", x, .5)
@reg
def S_Amb_Hall():     # huge room: low resonances breathing at the 7 s period from the log
    T = 28; t = np.arange(T*SR)/SR; br = .5+.5*np.sin(2*np.pi*t/7)**3; x = loopnoise(T, 18, 90, 1.2, 7)*(.45+.55*br)+.3*loopnoise(T, 200, 1400, 2, 8)*lfo(T, 6, 9, .6); x += .16*(tone(T, 36.5)+.6*tone(T, 54.9, 1))*br; w("S_Amb_Hall", x, .55)
@reg
def S_Hum_Elec(): T = 6; x = sum(a*tone(T, f, i) for i, (f, a) in enumerate(((120, 1), (240, .55), (360, .32), (480, .14), (600, .10), (1200, .03))))*lfo(T, 5, 10, .12)+.10*loopnoise(T, 1800, 7000, .6, 11); w("S_Hum_Elec", x, .35)
@reg
def S_Fan(): T = 8; x = .7*loopnoise(T, 90, 1100, 1.1, 12)*(1+.16*tone(T, 11.5))+.22*tone(T, 92)+.10*tone(T, 184, 1)+.08*tone(T, 276, 2); w("S_Fan", x, .45)
@reg
def S_Steam(): T = 7; x = loopnoise(T, 900, 9000, .5, 13)*lfo(T, 20, 14, .22)+.35*loopnoise(T, 150, 700, 1, 15)*lfo(T, 9, 16, .4); w("S_Steam", x, .55)
@reg
def S_Machine():      # large pump set after power returns
    T = 10; x = sum(a*tone(T, f, i) for i, (f, a) in enumerate(((24.5, .9), (49, .8), (98, .35), (147, .26), (294, .10), (711, .05), (1422, .025)))); x = x*(1+.18*tone(T, 3.1))+.5*loopnoise(T, 60, 800, 1.2, 17)*(1+.35*tone(T, 24.5, 2)); w("S_Machine", x, .6)
@reg
def S_Water(): T = 9; r = np.random.default_rng(18); x = .30*loopnoise(T, 400, 5000, 1, 19)*lfo(T, 14, 20, .3); n = len(x); [x.__setitem__((np.arange(2400)+int(r.integers(n))) % n, x[(np.arange(2400)+0) % n]*0+0) if False else np.add.at(x, (np.arange(2400)+int(r.integers(n))) % n, r.uniform(.05, .22)*np.sin(2*np.pi*np.cumsum(np.linspace(r.uniform(350, 900), r.uniform(900, 1900), 2400))/SR)*env(2400, .003, .011)) for _ in range(260)]; w("S_Water", x, .4)
@reg
def S_Drip():
    n = int(.12*SR); x = np.sin(2*np.pi*np.cumsum(np.linspace(1150, 1750, n))/SR)*env(n, .001, .018)+.4*np.sin(2*np.pi*np.cumsum(np.linspace(620, 1000, n))/SR)*env(n, .004, .03); w("S_Drip", verb(x, 1.6, 21, .5, 6000), .4)
@reg
def S_Creak():        # plate under load: stick-slip through steel modes
    r = np.random.default_rng(22); n = int(2.6*SR); e = np.zeros(n); t = .05
    while t < 2.2: e[int(t*SR)] = r.uniform(.3, 1)*np.sin(np.pi*t/2.3); t += r.uniform(.006, .02)*(1+2*np.sin(t*2.1)**2)
    x = sg.fftconvolve(e, modes(.5, [178, 263, 391, 577, 812, 1130, 1690], .09, 23))[:n]; w("S_Creak", verb(x, 2.8, 24, .8, 2600), .5)
@reg
def S_Knock():        # three slow knocks inside a pipe
    k = modes(1.2, [96, 212, 341, 508, 877, 1310], .28, 25)*1.0; x = np.zeros(int(4.2*SR))
    for t, a in ((.02, 1), (1.15, .8), (2.24, .95)): i = int(t*SR); x[i:i+len(k)] += a*k[:len(x)-i]
    w("S_Knock", verb(x, 3.2, 26, .7, 1800), .55)
@reg
def S_Clank(): x = modes(1.6, [143, 377, 640, 1012, 1580, 2440, 3300], .22, 27)+.5*bp(g(1.6, 28), 300, 5000)*env(int(1.6*SR), .001, .02); w("S_Clank", verb(x, 3.0, 29, .6, 3000), .55)
@reg
def S_Groan():        # deep structural groan
    n = int(5*SR); t = np.arange(n)/SR; f = 47+7*np.sin(t*1.3)+4*np.sin(t*3.7+1); p = 2*np.pi*np.cumsum(f)/SR; x = (np.sin(p)+.6*np.sin(2.02*p)+.45*np.sin(3.01*p+.5)+.25*np.sin(5.03*p))*np.sin(np.pi*t/5)**1.6*(1+.4*bp(g(5, 30), 8, 40)); w("S_Groan", verb(x, 3.5, 31, .7, 900), .6)
@reg
def S_Spark(): n = int(.45*SR); r = np.random.default_rng(32); e = np.zeros(n); e[r.integers(0, int(.3*SR), 70)] = r.uniform(.2, 1, 70); x = sg.fftconvolve(e, bp(g(.01, 33), 1500, 14000)*env(480, .0002, .0016))[:n]+.12*np.sign(tone(.45, 120))[:n]*env(n, .002, .10); w("S_Spark", x, .5)
@reg
def S_Door_Slide(): n = int(1.5*SR); t = np.arange(n)/SR; mot = np.sin(2*np.pi*np.cumsum(170+130*np.minimum(t/.25, 1))/SR); x = .35*mot*np.clip(np.minimum(t/.1, (1.3-t)/.2), 0, 1)+.6*bp(g(1.5, 34), 250, 2600)*np.clip(np.minimum(t/.05, (1.25-t)/.15), 0, 1); k = modes(.5, [88, 190, 420, 760], .08, 35)*1.2; x[:len(k)] += k*.5; i = int(1.0*SR); x[i:i+len(k)] += k[:n-i]; w("S_Door_Slide", verb(x, 1.6, 36, .35, 3000), .65)
@reg
def S_Door_Swing(): n = int(1.6*SR); t = np.arange(n)/SR; x = .3*bp(g(1.6, 37), 90, 700)*np.sin(np.pi*np.clip(t/1.5, 0, 1)); q = np.sin(2*np.pi*np.cumsum(410+90*np.sin(t*5))/SR)*np.sin(np.pi*np.clip(t/1.3, 0, 1))**2*.12*(1+bp(g(1.6, 38), 20, 90)*2); k = modes(.6, [120, 260, 510, 930], .10, 39); x += q; x[:len(k)] += k*.8; w("S_Door_Swing", verb(x, 1.6, 40, .35, 2800), .55)
@reg
def S_Locked(): x = np.zeros(int(.4*SR)); [np.add.at(x, np.arange(int(.09*SR))+int(o*SR), np.sign(np.sin(2*np.pi*196*np.arange(int(.09*SR))/SR))*np.minimum(1, np.arange(int(.09*SR))[::-1]/300)) for o in (0, .15)]; w("S_Locked", bp(x, 150, 1800), .3)
@reg
def S_Lever(): a = modes(.4, [210, 480, 910, 1660], .05, 41); b = modes(.9, [82, 165, 330, 610, 1210], .14, 42); x = np.zeros(int(1.7*SR)); x[:len(a)] += a*.6; i = int(.62*SR); x[i:i+len(b)] += b*1.3; w("S_Lever", verb(x, 2.2, 43, .5, 3000), .7)
@reg
def S_Valve(): n = int(2.0*SR); t = np.arange(n)/SR; sq = np.sin(2*np.pi*np.cumsum(620+160*np.sin(t*7)+60*np.sin(t*19))/SR)*np.maximum(0, np.sin(t*7.2))**2; x = .25*sq*(1+bp(g(2, 44), 30, 200))+.35*bp(g(2, 45), 300, 2400)*np.maximum(0, np.sin(t*7.2)); x *= np.clip((1.9-t)/.2, 0, 1); w("S_Valve", verb(x, 1.5, 46, .4, 3500), .5)
@reg
def S_PowerUp(): n = int(6*SR); t = np.arange(n)/SR; f = 20+100*(1-np.exp(-t/1.5)); p = 2*np.pi*np.cumsum(f)/SR; x = (np.sin(p)+.5*np.sin(2*p)+.3*np.sin(3*p))*np.minimum(t/.3, 1)*np.exp(-np.maximum(0, t-3)/1.4); k = modes(1.5, [61, 122, 260, 540, 1100], .3, 47)*2.2; x[:len(k)] += k; [np.add.at(x, np.arange(int(.5*SR))+int(o*SR), modes(.5, [190, 390, 820], .06, 48+i)*.8) for i, o in enumerate((1.0, 1.7, 2.5, 3.1))]; w("S_PowerUp", verb(x, 3, 52, .4, 2500), .8)
@reg
def S_UI(): n = int(.10*SR); t = np.arange(n)/SR; w("S_UI", np.sin(2*np.pi*1320*t)*env(n, .002, .02)+.3*np.sin(2*np.pi*1980*t)*env(n, .002, .015), .2)
@reg
def S_LampClick(): w("S_LampClick", modes(.09, [1900, 3400, 5200], .006, 53)+.3*bp(g(.09, 54), 2000, 9000)*env(int(.09*SR), .0005, .003), .3)
@reg
def S_Breath(): n = int(4*SR); t = np.arange(n)/SR; e = np.clip(np.sin(2*np.pi*t/4), 0, 1)**1.3+.8*np.clip(-np.sin(2*np.pi*t/4), 0, 1)**1.1; f = bp(g(4, 55), 260, 1500); w("S_Breath", f*e, .16)
@reg
def S_Step():
    for i in range(1, 6):
        r = np.random.default_rng(100+i); n = int(.42*SR); q = r.uniform(.93, 1.07); th = bp(g(.42, 110+i), 60, 380)*env(n, .002, .035); sc = bp(g(.42, 120+i), 900, 5200)*env(n, .012, .05)*.35; o = int(.05*SR)+int(r.integers(1500)); toe = np.concatenate([np.zeros(o), (th*.55+sc)[:-o]]); base = th+sc*.5+toe
        w(f"S_Step_Solid_{i}", base, .42); w(f"S_Step_Metal_{i}", base+.55*modes(.42, [118*q, 246*q, 410*q, 702*q], .055, 130+i), .48)
        rat = np.concatenate([np.zeros(o), modes(.42, [1210*q, 1920*q, 2830*q, 4100*q], .03, 140+i)[:-o]]); w(f"S_Step_Grate_{i}", base*.7+.32*modes(.42, [310*q, 655*q, 1120*q, 1980*q, 3010*q], .045, 150+i)+.16*rat, .48)
for k in (sys.argv[1:] or S): S[k]()
print(len(os.listdir(O)), "files")
