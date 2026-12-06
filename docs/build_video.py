"""Assemble the demo video: narrated slides + live browser recordings of the playground/report.

Inputs : docs/video/scenes.json  [{"id", "type": "slide"|"web", "image"|"script", "audio"}]
Output : docs/PixelProof_Demo.mp4  (1920x1080, H.264 + AAC)
Requires playwright + imageio-ffmpeg. The playground must be running (python -m pixelproof serve).
"""
import json
import os
import subprocess
import sys

import imageio_ffmpeg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VID = os.path.join(ROOT, "docs", "video")
FF = imageio_ffmpeg.get_ffmpeg_exe()
URL = os.environ.get("PIXELPROOF_URL", "http://localhost:8000")
REPORT = "file://" + os.path.join(ROOT, "bench", "report.html")


def duration(path):
    out = subprocess.run([FF, "-i", path], capture_output=True, text=True).stderr
    for line in out.splitlines():
        if "Duration:" in line:
            h, m, s = line.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    raise RuntimeError(path)


def slide_clip(image, audio, out, dur):
    # gentle Ken-Burns zoom so stills feel alive
    frames = int(dur * 30) + 30
    vf = (f"scale=2880:-1,zoompan=z='min(zoom+0.00035,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1920x1080:fps=30,"
          f"format=yuv420p")
    # two passes: silent video first, then mux audio (zoompan emits frames in a burst; muxing audio in the
    # same pass makes ffmpeg buffer them all and blows past 1 GB RAM)
    silent = out.replace(".mp4", "_v.mp4")
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", image, "-vf", vf, "-t", f"{dur + 0.6:.2f}",
                    "-threads", "2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", silent], check=True)
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", silent, "-i", audio, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                    "-af", "apad", "-shortest", out], check=True)
    os.remove(silent)


def multi_slide_clip(images, audio, out, dur):
    parts, share = [], (dur + 0.6) / len(images)
    for i, im in enumerate(images):
        part = out.replace(".mp4", f"_p{i}.mp4")
        frames = int(share * 30) + 30
        vf = (f"scale=2880:-1,zoompan=z='min(zoom+0.00035,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1920x1080:fps=30,"
              f"format=yuv420p")
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", im, "-vf", vf, "-t", f"{share:.2f}", "-threads", "2", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "20", part], check=True)
        parts.append(part)
    lst = out.replace(".mp4", "_parts.txt")
    with open(lst, "w") as fh:
        fh.writelines(f"file '{x}'\n" for x in parts)
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", audio, "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "160k", "-af", "apad", "-t", f"{dur + 0.6:.2f}", out], check=True)
    for x in parts + [lst]:
        os.remove(x)


def web_clip(script, audio, out, dur):
    from playwright.sync_api import sync_playwright
    tmp = os.path.join(VID, "rec")
    os.makedirs(tmp, exist_ok=True)
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1600, "height": 900}, record_video_dir=tmp, record_video_size={"width": 1600, "height": 900})
        pg = ctx.new_page()
        SCRIPTS[script](pg, dur)
        ctx.close()
        b.close()
    webm = [os.path.join(tmp, f) for f in os.listdir(tmp) if f.endswith(".webm")][0]
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", webm, "-i", audio,
                    "-vf", "scale=1920:1080:flags=lanczos,format=yuv420p,fps=30", "-t", f"{dur + 0.6:.2f}",
                    "-threads", "2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-af", "apad", "-shortest", out],
                   check=True)


def _wait(pg, s):
    pg.wait_for_timeout(int(s * 1000))


def play_playground(pg, dur):
    pg.goto(URL.rstrip("/") + "/playground")
    _wait(pg, 2.5)
    pg.select_option("#family", "bars"); pg.select_option("#difficulty", "2"); pg.fill("#seed", "7"); pg.click("text=Generate")
    _wait(pg, dur * 0.18)
    pg.locator("#checks").scroll_into_view_if_needed(); _wait(pg, dur * 0.12)
    pg.select_option("#family", "clock"); pg.select_option("#difficulty", "3"); pg.fill("#seed", "42"); pg.click("text=Generate")
    _wait(pg, dur * 0.18)
    pg.fill("#u0", "5:40"); _wait(pg, 0.6); pg.fill("#u1", "8"); _wait(pg, 0.6); pg.fill("#u2", "5"); _wait(pg, 0.8)
    pg.click("text=Check my answers"); _wait(pg, dur * 0.08)
    try:
        pg.select_option("#model", "sim:frontier")
    except Exception:
        pass
    pg.click("#askbtn"); _wait(pg, dur * 0.08)
    pg.click("text=🎲 Random"); _wait(pg, dur * 0.1)
    pg.select_option("#family", "receipt"); pg.select_option("#difficulty", "3"); pg.fill("#seed", "5"); pg.click("text=Generate"); _wait(pg, dur * 0.14)
    pg.select_option("#family", "shapes"); pg.select_option("#difficulty", "3"); pg.click("text=Generate"); _wait(pg, max(1.5, dur * 0.1))


def play_report(pg, dur):
    pg.goto(REPORT)
    _wait(pg, 1.5)
    h = pg.evaluate("document.body.scrollHeight")
    steps = int(dur * 10)
    target = min(h - 900, 9000)
    for i in range(steps):
        pg.evaluate(f"window.scrollTo(0, {int(target * (i / steps) ** 1.1)})")
        _wait(pg, 0.1)


SCRIPTS = {"playground": play_playground, "report": play_report}


def main():
    scenes = json.load(open(os.path.join(VID, "scenes.json")))
    clips = []
    for sc in scenes:
        audio = os.path.join(VID, sc["audio"])
        dur = duration(audio)
        out = os.path.join(VID, f"clip_{sc['id']}.mp4")
        print(f"scene {sc['id']}: {sc['type']} {dur:.1f}s", flush=True)
        if sc["type"] == "slides":
            multi_slide_clip([os.path.join(ROOT, "docs", "slides", i) for i in sc["images"]], audio, out, dur)
        elif sc["type"] == "slide":
            slide_clip(os.path.join(ROOT, "docs", "slides", sc["image"]), audio, out, dur)
        else:
            web_clip(sc["script"], audio, out, dur)
        clips.append(out)
    lst = os.path.join(VID, "concat.txt")
    with open(lst, "w") as fh:
        fh.writelines(f"file '{c}'\n" for c in clips)
    final = os.path.join(ROOT, "docs", "PixelProof_Demo.mp4")
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-threads", "2", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", final], check=True)
    print("video ->", final, f"{duration(final):.1f}s")


if __name__ == "__main__":
    sys.exit(main())
