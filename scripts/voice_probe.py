import asyncio, os, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
OUT = "store/voice_probe"
os.makedirs(OUT, exist_ok=True)
TXT = ("FY2026 mein is segment se lagbhag 212 crore ka revenue aaya, "
       "jo total operating revenue ka kareeb 58 percent hai. "
       "Yeh numbers company ke filings se liye gaye hain, aur yeh investment advice nahi hai.")
VOICES = ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural", "en-IN-NeerjaNeural", "en-IN-PrabhatNeural"]
res = []
async def run():
    import edge_tts
    for v in VOICES:
        try:
            await asyncio.wait_for(edge_tts.Communicate(TXT, v).save(f"{OUT}/{v}.mp3"), 25)
            res.append(f"{v}: ok {os.path.getsize(f'{OUT}/{v}.mp3')} bytes")
        except Exception as e:
            res.append(f"{v}: FAIL {type(e).__name__} {str(e)[:100]}")
asyncio.run(run())
try:
    from gtts import gTTS
    gTTS(TXT, lang="hi").save(f"{OUT}/gtts-hi.mp3"); res.append("gtts-hi: ok")
except Exception as e:
    res.append(f"gtts-hi: FAIL {str(e)[:100]}")
try:
    from ci_out import p, publish
    [p(x) for x in res]; publish()
except Exception as e:
    print("\n".join(res), e)
