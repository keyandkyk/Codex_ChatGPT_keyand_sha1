"""Synthesize a new Korobeiniki arrangement and original effects using Python.

SPDX-License-Identifier: GPL-3.0-only
Korobeiniki is a traditional 19th-century Russian folk melody in the public
domain. The electronic arrangement, synthesis code, and effects are newly
created for this project and distributed under GPL-3.0-only. No recordings,
MIDI files, game-specific arrangements, or external synthesis code are used.
Run from any directory: python tools/generate_audio.py [--output DIRECTORY]
"""

from __future__ import annotations

import argparse
from array import array
import math
from pathlib import Path
import random
import sys
import wave

SAMPLE_RATE = 22050
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "audio"
TAU = 2 * math.pi


def frequency(midi: int) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def buffer(seconds: float) -> list[float]:
    return [0.0] * round(seconds * SAMPLE_RATE)


def add_note(samples: list[float], start: float, duration: float, midi: int,
             gain: float, *, bright: bool = False) -> None:
    """A rounded, gently plucked electronic tone with click-free endpoints."""
    first = round(start * SAMPLE_RATE)
    length = round(duration * SAMPLE_RATE)
    hz = frequency(midi)
    for i in range(min(length, len(samples) - first)):
        t = i / SAMPLE_RATE
        attack = min(1.0, t / 0.008)
        release = min(1.0, (length - 1 - i) / (0.04 * SAMPLE_RATE))
        envelope = attack * release * math.exp(-2.2 * t / duration)
        phase = TAU * hz * t
        tone = math.sin(phase)
        if bright:
            tone += 0.22 * math.sin(2 * phase) + 0.10 * math.sin(3 * phase)
        samples[first + i] += tone * gain * envelope


def add_thump(samples: list[float], start: float, gain: float,
              duration: float = 0.15, seed: int = 0) -> None:
    rng = random.Random(seed)
    first = round(start * SAMPLE_RATE)
    phase = 0.0
    previous = 0.0
    for i in range(min(round(duration * SAMPLE_RATE), len(samples) - first)):
        t = i / SAMPLE_RATE
        hz = 48 + 100 * math.exp(-35 * t)
        phase += TAU * hz / SAMPLE_RATE
        previous = 0.6 * previous + 0.4 * rng.uniform(-1, 1)
        envelope = min(1.0, t / 0.002) * math.exp(-28 * t)
        release = min(1.0, (duration - t) / 0.02)
        samples[first + i] += gain * envelope * release * (math.sin(phase) + 0.28 * previous)


# Hand-entered traditional Korobeiniki melody in A minor. Each pair is
# (MIDI note, duration in quarter-note beats), grouped into 4/4 bars.
# The melody itself is public domain; the accompaniment below is newly written.
KOROBEINIKI_MELODY = (
    ((76, 1), (71, 0.5), (72, 0.5), (74, 1), (72, 0.5), (71, 0.5)),
    ((69, 1), (69, 0.5), (72, 0.5), (76, 1), (74, 0.5), (72, 0.5)),
    ((71, 1.5), (72, 0.5), (74, 1), (76, 1)),
    ((72, 1), (69, 1), (69, 2)),
    ((74, 1.5), (77, 0.5), (81, 1), (79, 0.5), (77, 0.5)),
    ((76, 1.5), (72, 0.5), (76, 1), (74, 0.5), (72, 0.5)),
    ((71, 1), (71, 0.5), (72, 0.5), (74, 1), (76, 1)),
    ((72, 1), (69, 1), (69, 2)),
)
MUSIC_BPM = 120
MUSIC_REPEATS = 2
MUSIC_DURATION = len(KOROBEINIKI_MELODY) * 4 * MUSIC_REPEATS * 60 / MUSIC_BPM


def add_chip_lead(samples: list[float], start: float, duration: float,
                  midi: int, gain: float) -> None:
    """An independently synthesized, rounded pulse lead with a sustained body."""
    first = round(start * SAMPLE_RATE)
    length = round(duration * SAMPLE_RATE)
    hz = frequency(midi)
    for i in range(min(length, len(samples) - first)):
        t = i / SAMPLE_RATE
        attack = min(1.0, t / 0.008)
        release = min(1.0, (length - 1 - i) / (0.035 * SAMPLE_RATE))
        envelope = attack * release * (0.68 + 0.32 * math.exp(-7 * t))
        phase = TAU * hz * t
        # A finite odd-harmonic pulse avoids a harsh aliased square wave.
        tone = (math.sin(phase) + 0.28 * math.sin(3 * phase)
                + 0.12 * math.sin(5 * phase) + 0.06 * math.sin(7 * phase))
        samples[first + i] += tone * gain * envelope


def background_music() -> list[float]:
    """Korobeiniki: a new 16-bar chiptune arrangement, 120 BPM, 32 seconds.

    Only the traditional public-domain tune is retained. The pulse lead,
    syncopated bass, broken chords, and understated rhythm are independently
    written here, without copying a commercial game's recording/arrangement.
    """
    beat = 60 / MUSIC_BPM
    samples = buffer(MUSIC_DURATION)
    chords = (
        (52, 56, 59), (57, 60, 64), (52, 56, 59), (57, 60, 64),
        (50, 53, 57), (57, 60, 64), (52, 56, 59), (57, 60, 64),
    )
    for bar in range(len(KOROBEINIKI_MELODY) * MUSIC_REPEATS):
        offset = bar * 4 * beat
        phrase_bar = bar % len(KOROBEINIKI_MELODY)
        variation = bar // len(KOROBEINIKI_MELODY)
        chord = chords[phrase_bar]
        position = offset
        for note, beats in KOROBEINIKI_MELODY[phrase_bar]:
            add_chip_lead(samples, position, beats * beat * 0.92,
                          note, 0.14 if variation else 0.13)
            position += beats * beat
        # A light offbeat broken-chord pattern changes on the second pass.
        for step in range(8):
            add_note(samples, offset + (step + 0.2) * beat / 2, beat * 0.32,
                     chord[(step + variation) % 3], 0.035, bright=True)
        # Newly arranged syncopated bass, not the commercial game's bass line.
        for step, pitch, length in ((0, chord[0] - 12, 0.7),
                                    (1.5, chord[0], 0.35),
                                    (2, chord[0] - 12, 0.65),
                                    (3.5, chord[2] - 12, 0.35)):
            add_note(samples, offset + step * beat, beat * length, pitch, 0.12)
        for step in (0, 2):
            add_thump(samples, offset + step * beat, 0.09,
                      seed=4096 + bar * 4 + step)
    # Every voice has attack/release ramps and ends before the loop boundary.
    return samples


def sound_effects() -> dict[str, list[float]]:
    soft = buffer(0.07)
    add_note(soft, 0, 0.055, 56, 0.12)
    hard = buffer(0.24)
    add_thump(hard, 0, 0.72, duration=0.21, seed=2026)
    add_note(hard, 0, 0.085, 43, 0.22, bright=True)
    effects = {"soft_drop": soft, "hard_drop": hard}
    sequences = {
        "clear_1": (72, 79),
        "clear_2": (72, 76, 84),
        "clear_3": (72, 76, 79, 86),
        "clear_4": (72, 76, 79, 84, 88, 91),
        "hold": (67, 74),
    }
    for name, notes in sequences.items():
        spacing = 0.075 if name == "clear_4" else 0.09
        duration = 0.3 if name == "clear_4" else 0.22
        samples = buffer((len(notes) - 1) * spacing + duration + 0.025)
        for step, note in enumerate(notes):
            add_note(samples, step * spacing, duration, note,
                     0.22 if name == "hold" else 0.32, bright=True)
        effects[name] = samples
    return effects


def write_wave(path: Path, samples: list[float]) -> None:
    # Fixed headroom protects against clipping without per-file normalization,
    # preserving the intentionally quieter soft-drop effect.
    pcm = array("h", (round(max(-0.95, min(0.95, value)) * 32767)
                      for value in samples))
    if sys.byteorder != "little":
        pcm.byteswap()
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        output.writeframes(pcm.tobytes())


def generate(output: Path = DEFAULT_OUTPUT) -> None:
    output.mkdir(parents=True, exist_ok=True)
    write_wave(output / "bgm.wav", background_music())
    for name, samples in sound_effects().items():
        write_wave(output / f"{name}.wav", samples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    generate(parser.parse_args().output)
