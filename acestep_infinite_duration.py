#!/usr/bin/env python3
"""
ACE-Step (musicVLM) infinite generator with FIXED duration.

Uses the real API: /release_task -> /query_result -> /v1/audio.
Duration is controlled via `audio_duration` (10-600 seconds).

Usage:
    python acestep_infinite_duration.py [--host 127.0.0.1] [--port 8001]
                                        [--outdir ./lofi] [--duration 300]
                                        [--min_free_gb 2.0] [--sleep-between 2]

Requires: requests  (pip install requests)
"""
import argparse
import datetime
import os
import random
import shutil
import sys
import time
import requests

# ---- edit these ----
PROMPT_POOL = [
    "dark ambient, deep sub bass, subtle pads, slow, atmospheric",
    "noir downtempo, muted rhodes, soft brushed drums, late night",
    "cyberpunk ambient, warm analog drone, gentle pulse, low-key",
    "minimalist dark synth, soft filter sweeps, calm, steady",
    "minimal techno, warm bassline, soft kick, hypnotic, uncluttered",
    "deep dub techno, echoing chords, gentle groove, underwater feel",
    "idm ambient, soft clicks, warm synth pads, thoughtful, steady",
    "downtempo electronic, light percussion, mellow keys, focused",
    "space ambient, slow evolving pads, soft shimmer, weightless",
    "psybient, warm textures, slow tempo, calm, meditative",
    "post-rock ambient, clean reverberated guitar, soft swells, quiet",
    "tape loop ambient, gentle warble, warm low-end, soothing",
    "lo-fi, chill, mellow piano, vinyl crackle, warm",
    "lo-fi, jazzy, rainy mood, soft, slow tempo",
    "lo-fi, ambient, dreamy, muted, nostalgic",
    "lo-fi, hip-hop, mellow drums, warm, relaxed",
    "lo-fi, chillhop, study beats, warm, lo-fi piano",
    "lo-fi, downtempo, mellow synth, calm, hazy",
]
MODEL = "acestep-v15-xl-sft"   # or "acestep-v15-xl-sft" if loaded acestep-v15-turbo
INFERENCE_STEPS = 8           # turbo: 1-20 (recommended 8). base: 32-64
# ---------------------


def wait_for_health(session, host, port, timeout=60):
    base = f"http://{host}:{port}"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = session.get(f"{base}/health", timeout=5)
            if r.status_code == 200:
                return base
        except requests.RequestException:
            pass
        time.sleep(1)
    raise SystemExit(f"ACE-Step API not reachable at {base} within {timeout}s")


def submit(session, base, prompt, duration, model, inference_steps):
    resp = session.post(
        f"{base}/release_task",
        json={
            "prompt": prompt,
            "audio_duration": duration,
            "model": model,
            "inference_steps": inference_steps,
            "thinking": True,
        },
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["data"]["task_id"]


def poll(session, base, task_id, interval=3, timeout=900):
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = session.post(
            f"{base}/query_result",
            json={"task_id_list": [task_id]},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()["data"][0]
        status = data["status"]
        if status == 1:
            import json
            result = json.loads(data["result"])
            return result[0]
        if status == 2:
            raise SystemExit(f"Task {task_id} failed: {data}")
        time.sleep(interval)
    raise SystemExit(f"Task {task_id} timed out after {timeout}s")


def download(session, base, file_url, out_path):
    url = file_url if file_url.startswith("http") else f"{base}{file_url}"
    resp = session.get(url, stream=True, timeout=300)
    resp.raise_for_status()
    with open(out_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=1 << 16):
            if chunk:
                f.write(chunk)
    return out_path


def free_space_gb(path):
    return shutil.disk_usage(path).free / 1e9


def cleanup_oldest(outdir, min_free_gb):
    files = sorted(
        (os.path.join(outdir, f) for f in os.listdir(outdir)
         if os.path.isfile(os.path.join(outdir, f))),
        key=os.path.getmtime,
    )
    for f in files:
        os.remove(f)
        print(f"  cleanup: removed {f}")
        if free_space_gb(outdir) >= min_free_gb:
            break


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8001)
    ap.add_argument("--outdir", default="./lofi")
    ap.add_argument("--duration", type=int, default=300,
                    help="target song length in seconds (10-600)")
    ap.add_argument("--min_free_gb", type=float, default=2.0,
                    help="stop+cleanup when free space drops below this")
    ap.add_argument("--sleep-between", type=float, default=2.0)
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    session = requests.Session()
    base = wait_for_health(session, args.host, args.port)
    print(f"Health OK at {base}")
    print(f"Infinite generation: ~{args.duration}s tracks -> {args.outdir}")
    print("Press Ctrl+C to stop.")

    count = 0
    try:
        while True:
            prompt = random.choice(PROMPT_POOL)
            count += 1
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            print(f"\n[{count}] Submitting: {prompt} (target {args.duration}s)")
            try:
                task_id = submit(session, base, prompt, args.duration,
                                 MODEL, INFERENCE_STEPS)
                result = poll(session, base, task_id)
                file_url = result.get("file", "")
                metas = result.get("metas", {})
                actual_dur = metas.get("duration", "?")

                out_path = os.path.join(args.outdir, f"lofi_{stamp}.mp3")
                download(session, base, file_url, out_path)
                size_mb = os.path.getsize(out_path) / 1e6
                print(f"  saved -> {out_path} ({size_mb:.2f} MB) "
                      f"actual_duration={actual_dur}s")

                if free_space_gb(args.outdir) < args.min_free_gb:
                    print(f"Low disk ({free_space_gb(args.outdir):.1f} GB), "
                          f"cleaning oldest files...")
                    cleanup_oldest(args.outdir, args.min_free_gb)
            except (requests.RequestException, SystemExit) as e:
                print(f"  ERROR: {e}. Retrying in 5s...")
                time.sleep(5)
            time.sleep(args.sleep_between)
    except KeyboardInterrupt:
        print(f"\nStopped after {count} tracks.")


if __name__ == "__main__":
    main()
