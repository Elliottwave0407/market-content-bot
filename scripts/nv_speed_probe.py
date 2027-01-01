"""Probe (1 Jan 2027): why is the annual report reader ten times slower than in December? Times the free NVIDIA models on the same two parts of one annual report, counts answers and how many of the numbers in the answer stand in the text. Stores nothing."""
import os, sys, json, re, time, requests, threading, collections
from concurrent.futures import ThreadPoolExecutor
os.environ.setdefault("ISINS", "INE467B01029"); os.environ.setdefault("BUDGET_MIN", "0"); os.environ["OUT_DIR"] = "annual_report_deep_dry"; sys.path.insert(0, "scripts")
src = open("scripts/ar_deep.py").read().split("with ThreadPoolExecutor(OUTER) as pool:")[0]; exec(src)
H_ = {"Authorization": "Bearer " + NV}
ids = sorted(m["id"] for m in requests.get("https://integrate.api.nvidia.com/v1/models", headers=H_, timeout=60).json()["data"]); print(len(ids), "models:", " ".join(x for x in ids if re.search(r"nemotron|gpt-oss|qwen3|deepseek|kimi|mistral-(large|medium|small)|llama-(3.3|4)|glm|minimax|gemma-[34]", x)))
t = text_of(fetch(recs["INE467B01029"])[0]); cs, tot = chunks(t); print("parts", len(cs)); use = [cs[9], cs[18], cs[3], cs[14], cs[22], cs[25]]
def call(m, x, extra):
    a = time.time()
    try: r = requests.post("https://integrate.api.nvidia.com/v1/chat/completions", headers=H_, timeout=240, json={"model": m, "messages": [{"role": "user", "content": PROMPT + "\n\nPART:\n" + x}], "max_tokens": 3500, "temperature": 0, **extra})
    except Exception as e: return m, type(e).__name__, time.time() - a, 0, 0, 0
    if r.status_code != 200: return m, str(r.status_code) + " " + r.text[:90].replace("\n", " "), time.time() - a, 0, 0, 0
    j = r.json(); s = j["choices"][0]["message"].get("content") or ""; s = re.sub(r"<think>.*?</think>", "", s, flags=re.S); k = re.search(r"\{.*\}", s, re.S)
    try: o = json.loads(k.group(0))
    except Exception: return m, "bad json " + str(j["choices"][0].get("finish_reason")), time.time() - a, j["usage"]["completion_tokens"], 0, 0
    n = [z for z in re.findall(r"\d[\d,]*\.?\d*", json.dumps(o)) if len(z.replace(",", "")) > 2]; tx = x.replace(",", ""); good = sum(1 for z in n if z.replace(",", "") in tx)
    return m, "ok", time.time() - a, j["usage"]["completion_tokens"], len(n), good
W = [m for m in (os.environ.get("TRY") or "").split(",") if m] or [MODEL] + [m for m in ("nvidia/nemotron-3-super-120b-a12b", "openai/gpt-oss-120b", "qwen/qwen3-next-80b-a3b-instruct", "deepseek-ai/deepseek-v3.2", "deepseek-ai/deepseek-v3.1", "mistralai/mistral-large-3-675b-instruct-2512", "mistralai/mistral-medium-3-instruct", "meta/llama-4-maverick-17b-128e-instruct", "meta/llama-3.3-70b-instruct", "moonshotai/kimi-k2-instruct", "qwen/qwen3-coder-480b-a35b-instruct", "z-ai/glm-5", "minimaxai/minimax-m2") if m in ids]
for m in W:
    ex = {"chat_template_kwargs": {"enable_thinking": False}} if "nemotron" in m or "qwen3" in m or "glm" in m or "minimax" in m else ({"reasoning_effort": "low"} if "gpt-oss" in m else {})
    with ThreadPoolExecutor(6) as p:
        for q in p.map(lambda x: call(m, x, ex), use): print("%-50s %-60s %5.0fs tokens %5d numbers %3d in text %3d" % q, flush=True)
