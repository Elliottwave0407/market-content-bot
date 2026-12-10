import asyncio, json, os, sys
import edge_tts
SCRIPT = sys.argv[1]
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
d = json.load(open(SCRIPT))
res = []
async def one(txt, path, voice):
    for _ in range(3):
        try:
            await asyncio.wait_for(edge_tts.Communicate(txt, voice).save(path + ".tmp"), 40)
            os.rename(path + ".tmp", path); return True
        except Exception as e:
            err = type(e).__name__
    res.append("FAIL " + path + " " + err); return False
async def main():
    for sc in d["scenes"]:
        for i, ln in enumerate(sc["lines"]):
            await one(ln, f"{OUT}/{sc['id']}_{i}.mp3", d["voice"])
asyncio.run(main())
print("\n".join(res) or "all ok")
