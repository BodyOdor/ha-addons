#!/usr/bin/env python3
"""Wyoming TTS server -> Ollama /v1/audio/speech (Phonon). Falls back to Piper on error.
Keeps Phonon resident with a tiny periodic synth (Ollama ignores keep_alive on /v1/audio/speech)."""
import argparse, asyncio, io, json, logging, os, time, wave, urllib.request
from functools import partial
from wyoming.server import AsyncServer, AsyncEventHandler
from wyoming.event import Event
from wyoming.info import Describe, Info, TtsProgram, TtsVoice, Attribution
from wyoming.tts import Synthesize
from wyoming.audio import AudioStart, AudioChunk, AudioStop
from wyoming.client import AsyncClient

log = logging.getLogger("phonon")
A = None
VOICES = []

def ollama_speech(text, voice):
    body = json.dumps({"model": A.model, "voice": voice, "input": text, "response_format": "wav"}).encode()
    r = urllib.request.Request(A.ollama.rstrip("/") + "/v1/audio/speech", data=body,
                               headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=A.timeout) as f:
        return f.read()

def info():
    vs = [TtsVoice(name=v["name"], description=f'{v["name"]} ({v["gender"]}, {v["accent"]})',
                   attribution=Attribution(name="Gradium Phonon via Ollama", url="https://ollama.com/library/phonon"),
                   installed=True, version=None, languages=[v["lang"]]) for v in VOICES]
    return Info(tts=[TtsProgram(name="phonon", description="Phonon 40m multilingual (Ollama on Studio)",
                                attribution=Attribution(name="Gradium", url="https://ollama.com/library/phonon"),
                                installed=True, version="1.0", voices=vs)])

class Handler(AsyncEventHandler):
    async def handle_event(self, event: Event) -> bool:
        if Describe.is_type(event.type):
            await self.write_event(info().event()); return True
        if not Synthesize.is_type(event.type):
            return True
        syn = Synthesize.from_event(event)
        voice = (syn.voice.name if syn.voice and syn.voice.name else None) or A.voice
        text = (syn.text or "").strip()
        t0 = time.perf_counter()
        try:
            data = await asyncio.get_running_loop().run_in_executor(None, ollama_speech, text, voice)
            with wave.open(io.BytesIO(data)) as w:
                rate, width, ch = w.getframerate(), w.getsampwidth(), w.getnchannels()
                pcm = w.readframes(w.getnframes())
            dt = time.perf_counter() - t0
            log.info("phonon voice=%s chars=%d audio=%.2fs gen=%.3fs", voice, len(text), len(pcm)/(rate*width*ch), dt)
            await self.write_event(AudioStart(rate=rate, width=width, channels=ch).event())
            step = 2048 * width * ch
            for i in range(0, len(pcm), step):
                await self.write_event(AudioChunk(audio=pcm[i:i+step], rate=rate, width=width, channels=ch).event())
            await self.write_event(AudioStop().event())
        except Exception as e:
            log.warning("phonon failed (%s: %s) after %.2fs -> Piper fallback", type(e).__name__, e, time.perf_counter()-t0)
            await self.piper_fallback(text)
        return True

    async def piper_fallback(self, text):
        async with AsyncClient.from_uri(A.fallback) as c:
            await c.write_event(Synthesize(text=text).event())
            while True:
                ev = await c.read_event()
                if ev is None: break
                await self.write_event(ev)
                if AudioStop.is_type(ev.type): break

async def keepwarm():
    while True:
        try:
            await asyncio.get_running_loop().run_in_executor(None, ollama_speech, "Hi.", A.voice)
            log.debug("keepwarm ok")
        except Exception as e:
            log.warning("keepwarm failed: %s", e)
        await asyncio.sleep(A.keepwarm)

async def main():
    global A, VOICES
    p = argparse.ArgumentParser()
    p.add_argument("--uri", default="tcp://0.0.0.0:10210")
    p.add_argument("--ollama", default="http://ollama.local:11434")
    p.add_argument("--model", default="phonon:40m-multilingual")
    p.add_argument("--voice", default="Bryony")
    p.add_argument("--voices", default="/app/voices.json")
    p.add_argument("--fallback", default="tcp://core-piper:10200")
    p.add_argument("--timeout", type=float, default=15)
    p.add_argument("--keepwarm", type=float, default=240, help="seconds; 0 disables")
    p.add_argument("--debug", action="store_true")
    A = p.parse_args()
    logging.basicConfig(level=logging.DEBUG if A.debug else logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    VOICES = json.load(open(A.voices))
    log.info("listening %s -> %s %s default=%s (%d voices) fallback=%s", A.uri, A.ollama, A.model, A.voice, len(VOICES), A.fallback)
    if A.keepwarm > 0: asyncio.create_task(keepwarm())
    await AsyncServer.from_uri(A.uri).run(partial(Handler))

if __name__ == "__main__":
    asyncio.run(main())
