# Explainer video prototype (Netweb, 10 Dec 2026)
Vertical 1080x1920, 24 fps. Illustrations are drawn in code (SVG), captions = voice-over lines.
Voice: edge-tts en-IN-NeerjaNeural (free, runs in GitHub Actions: scripts/voice_gen.py, workflow voice-gen.yml).
Script + lines: store/voice_probe/netweb_script.json. Voice lines: store/voice_probe/netweb/*.mp3.
Prototype build (run in a shell with Playwright + ffmpeg): voice -> timing.json -> mk.py -> render.py -> concat scenes + wav.
Paths inside the .py files point to /tmp/vid; adjust before reuse. Next: make it a workflow (company id + language in, mp4 out).
