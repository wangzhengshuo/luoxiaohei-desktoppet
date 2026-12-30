"""In-memory input gain, pre-roll and bounded low-latency utterance segmentation."""
from collections import deque
import re
import numpy as np


class AudioFrontEnd:
    def __init__(self):
        self.gain, self.dc, self.noise = 1., 0., .00012
        self.quiet = deque(maxlen=100)

    def process(self, samples):
        samples = np.asarray(samples, dtype=np.float32)
        self.dc += .04*(float(np.mean(samples))-self.dc)
        centered = samples-self.dc
        rms = float(np.sqrt(np.mean(centered*centered)))
        threshold = max(.00065, min(.004, self.noise*3.))
        voiced = rms > threshold
        if not voiced:
            self.quiet.append(rms)
            self.noise = max(.00003, float(np.percentile(self.quiet, 35)))
        else:
            desired = max(1., min(10., .035/max(rms, 1e-7)))
            self.gain += (desired-self.gain)*(.45 if desired < self.gain else .18)
        peak = float(np.max(np.abs(centered)))
        enhanced = np.clip(centered*min(self.gain, .95/max(peak, 1e-7)), -.98, .98).astype(np.float32)
        return enhanced, voiced, rms


class SpeechWindow:
    def __init__(self, rate, silence_ms=420):
        self.rate, self.silence_ms = rate, silence_ms
        self.prefix = deque(maxlen=30)
        self.reset()

    def reset(self):
        self.parts, self.length, self.voiced, self.silence = [], 0, 0., 0.
        self.partial, self.partial_stable, self.suppressed = "", 0., False
        self.prefix.clear()

    def feed(self, audio, voiced, partial="", suppressed=False):
        duration = len(audio)/self.rate
        if voiced or partial or self.parts:
            if not self.parts:
                self.parts.extend(self.prefix)
                self.length += sum(len(p) for p in self.prefix)
                self.prefix.clear()
            self.parts.append(audio)
            self.length += len(audio)
            self.suppressed = self.suppressed or suppressed
        else:
            self.prefix.append(audio)
        self.voiced += duration if voiced else 0.
        self.silence = 0. if voiced else self.silence+duration
        self.partial_stable = self.partial_stable+duration if partial == self.partial else 0.
        self.partial = partial

    def should_finish(self):
        if not self.parts or not self.partial or self.voiced < .12:
            return False
        wait = .8 if re.search(r"(?:帮我|请|打开|搜索|输入|点击|发送到|然后|或者|把|给)$", self.partial) else self.silence_ms/1000
        return self.silence >= wait and self.partial_stable >= .1

    def audio(self):
        parts = self.parts or list(self.prefix)
        return np.concatenate(parts) if parts else np.empty(0, dtype=np.float32)
