"""Synthesize the original five-second score and sync shoe sounds to the Rigby timeline."""

import json
from pathlib import Path
import wave

import numpy as np


HERE = Path(__file__).resolve().parent
RATE = 48000
SECONDS = 5
RNG = np.random.default_rng(6034)


def seconds(length):
    return np.arange(round(length * RATE)) / RATE


def hz(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def wave_at(freq, t):
    return np.sin(2 * np.pi * freq * t)


def mallet(midi, length=.31):
    t = seconds(length)
    f = hz(midi)
    strike = np.tanh(t * 1300) * np.exp(-t * 11)
    return strike * (wave_at(f, t) + .24 * wave_at(f * 2.01, t) + .12 * wave_at(f * 3.98, t))


def bass(midi):
    t = seconds(.25)
    f = hz(midi)
    return (wave_at(f, t) + .32 * wave_at(2 * f, t)) * np.tanh(t * 480) * np.exp(-12*t)


def tap(force):
    t = seconds(.093)
    knock = wave_at(96-60*t, t) * np.exp(-43*t)
    noise = np.diff(RNG.uniform(-1, 1, len(t)+1)) * np.exp(-70*t)
    return force * np.tanh(t*900) * (.7*knock+.3*noise)


def mix_track():
    audio = np.zeros((RATE*SECONDS, 2))

    def place(at, sound, gain, pan=0):
        first = round(at*RATE)
        used = min(len(sound), len(audio)-first)
        if used <= 0:
            return
        left = np.sqrt((1-pan)/2)
        right = np.sqrt((1+pan)/2)
        audio[first:first+used] += (sound[:used]*gain)[:, None] * [left, right]

    beat = .2727
    tune = [79,76,74,72, 74,76,79,83, 81,79,76,74, 76,77,79]
    for step,midi in enumerate(tune):
        place(.08+step*beat,mallet(midi),.19 if step%2==0 else .12,-.23 if step%2==0 else .24)
    for i,note in enumerate([48,55,50,55,53,60,55,55]):
        place(i*2*beat,bass(note),.21)
    for i in range(32):
        t=seconds(.055)
        tick=np.diff(RNG.normal(0,.5,len(t)+1))*np.exp(-85*t)
        place(i*beat/2+.08,tick,.018 if i%2 else .029,.31)
    for at,note in [(4.31,76),(4.58,79),(4.73,84)]:
        place(at,mallet(note,.34),.19)
    for note in (48,60,64,67):
        place(4.58,bass(note),.057)

    contacts=json.loads((HERE/'motion-check.json').read_text())['contacts']
    for entry in contacts:
        t=entry['time']
        if t<5:
            force=1.2 if 2.5<t<4 else .85
            place(t,tap(force),.26,.20 if entry['side']=='left' else -.20)

    # Belt motor climbs, holds at the gag's peak, and winds down under the last chord.
    t=seconds(5)
    spin=np.interp(t,[0,.3,1,2,3.75,4.45,4.98],[60,71,78,147,186,75,52])
    phase=np.cumsum(spin)/RATE
    motor=(np.sin(2*np.pi*phase)+.32*np.sin(2*np.pi*phase*2.5))
    place(0,motor*np.interp(t,[0,.2,1,2,3.8,4.8,5],[0,.24,.33,.68,.82,.24,0]),.065)
    for at,notes in [(1.03,(83,90)),(2.01,(91,86)),(4.05,(83,76))]:
        for i,note in enumerate(notes):
            place(at+i*.07,mallet(note,.10),.087,.28)

    envelope=np.ones(len(t))
    envelope[:480]=np.linspace(0,1,480)
    envelope[-1600:]=np.linspace(1,0,1600)
    audio=np.tanh(1.32*audio)*envelope[:,None]
    pcm=np.round(np.clip(audio,-.97,.97)*32767).astype('<i2')
    with wave.open(str(HERE/'soundtrack.wav'),'wb') as output:
        output.setnchannels(2)
        output.setsampwidth(2)
        output.setframerate(RATE)
        output.writeframes(pcm.tobytes())


if __name__=='__main__':
    mix_track()
