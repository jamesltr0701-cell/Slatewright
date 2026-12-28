"""Local, deterministic measurements. Never infer artistic approval from a meter."""
from fractions import Fraction
import array
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from closeout import checksum, require


def tool(name):
    shared = Path.home()/"Documents/Codex/_shared-tools/ffmpeg/7.0/bin"/name
    where = shared if shared.is_file() else shutil.which(name)
    require(where and os.access(where, os.X_OK), "missing " + name)
    return str(where)


def run(name, args, **kwargs):
    cmd = [tool(name), "-v", "error", *map(str, args)]
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE,
                       timeout=3600, **kwargs)
    require(p.returncode == 0 and not p.stderr.strip(), name + ": " + p.stderr.decode(errors="replace")[-600:])
    return p


def probe(path):
    data = json.loads(run("ffprobe",["-protocol_whitelist","file","-count_frames",
        "-show_streams","-of","json",path],stdout=subprocess.PIPE).stdout)
    video, = [s for s in data["streams"] if s["codec_type"] == "video"]
    audio, = [s for s in data["streams"] if s["codec_type"] == "audio"]
    frames = int(video["nb_read_frames"])
    fps = Fraction(video["avg_frame_rate"])
    require(frames > 0 and fps > 0, "invalid frame count or rate")
    duration = Fraction(int(video["duration_ts"])) * Fraction(video["time_base"])
    require(abs(duration - frames/fps) <= 1/fps, "inconsistent video duration")
    return dict(width=video["width"], height=video["height"], fps=str(fps), frames=frames,
                seconds=float(duration), video_codec=video["codec_name"], pixel_format=video["pix_fmt"],
                audio_codec=audio["codec_name"], channels=audio["channels"],
                sample_rate=int(audio["sample_rate"]), layout=audio.get("channel_layout","unknown"),
                video_start=video["start_time"], audio_start=audio["start_time"])


def subtitles(path, seconds):
    text = path.read_text(encoding="utf-8-sig").strip()
    cues = re.split(r"\n[ \t]*\n+",text)
    end = 0
    def ms(value):
        require(re.fullmatch(r"\d{2,}:[0-5]\d:[0-5]\d,\d{3}",value), "invalid SRT timestamp")
        h,m,s,f = map(int,re.split("[:,]",value))
        return h*3600000 + m*60000 + s*1000 + f
    for i, cue in enumerate(cues,1):
        lines = cue.splitlines()
        require(len(lines)>=3 and lines[0]==str(i) and "".join(lines[2:]).strip(), f"SRT cue {i}")
        start, stop = map(ms, lines[1].split(" --> "))
        require(end <= start < stop <= round(seconds*1000), f"SRT overlap or range at {i}")
        end = stop
    return dict(cues=len(cues),end_ms=end)


def meter(path):
    args = [tool("ffmpeg"),"-nostdin","-hide_banner","-nostats","-xerror","-protocol_whitelist","file",
            "-i",str(path),"-map","0:a:0","-af","loudnorm=print_format=json","-f","null","-"]
    p = subprocess.run(args, capture_output=True,timeout=3600)
    text = p.stderr.decode(errors="replace")
    require(p.returncode == 0, "audio measurement failed")
    values = json.loads(text[text.rfind("{"):text.rfind("}")+1])
    result = dict(lufs=float(values["input_i"]),true_peak=float(values["input_tp"]))
    require(all(math.isfinite(v) for v in result.values()),"nonfinite loudness, review silence")
    return result


def measure(path, spec):
    info = probe(path)
    required = {"width","height","frames","fps","video_codec","audio_codec","channels","sample_rate"}
    require(required <= spec.keys() <= info.keys() | {"peak_max","lufs_min","lufs_max"}, "missing or unknown delivery spec")
    for field in info.keys() & spec.keys():
        value = str(Fraction(spec[field])) if field=="fps" else spec[field]
        require(value == info[field], f"{path.name} {field}: {info[field]} vs {value}")
    info.update(meter(path))
    info["exceptions"] = {}
    for key, actual, sign in (("peak_max","true_peak",1),("lufs_min","lufs",-1),("lufs_max","lufs",1)):
        if key in spec:
            limit = spec[key]
            require(type(limit) in (float,int) and math.isfinite(limit), "invalid limit")
            if sign*(info[actual]-limit)>0:
                info["exceptions"][key] = f"{info[actual]} vs {limit}"
    return info


def frames(path):
    p = run("ffmpeg",["-xerror","-protocol_whitelist","file","-i",path,"-map","0:v:0",
                        "-fps_mode","passthrough","-f","framehash","-hash","sha256","-"],stdout=subprocess.PIPE)
    return [line for line in p.stdout.decode().splitlines() if line and not line.startswith("#")]


def audio_diff(left,right):
    # Decode one channel layout at native rate, use bounded memory and private scratch files.
    total = count = 0
    with tempfile.TemporaryFile() as a, tempfile.TemporaryFile() as b:
        for path, handle in ((left,a),(right,b)):
            run("ffmpeg",["-xerror","-protocol_whitelist","file","-i",path,"-map","0:a:0",
                          "-c:a","pcm_f32le","-f","f32le","-"],stdout=handle)
            handle.seek(0)
        while True:
            x,y = a.read(262144),b.read(262144)
            require(len(x)==len(y),"audio sample count differs")
            if not x:
                break
            count += len(x)//4
            if x != y:
                total += sum((l-r)**2 for l,r in zip(array.array("f",x),array.array("f",y)))
    require(count and math.isfinite(total), "invalid audio samples")
    return "identical" if total == 0 else 10*math.log10(total/count)


def compare(master, render, info):
    require(not master.samefile(render),"cannot compare master with itself")
    other = probe(render)
    for k in other:
        require(info[k] == other[k], f"render {k} differs")
    left, right = frames(master), frames(render)
    require(len(left) == len(right) == info["frames"], "incomplete decoded coverage")
    mismatches = [i for i,pair in enumerate(zip(left,right)) if pair[0]!=pair[1]]
    rms = audio_diff(master, render)
    return dict(master_sha256=checksum(master),render_sha256=checksum(render),
                frame_digest=hashlib.sha256("\n".join(left).encode()).hexdigest(),
                frames=len(left),different_frames=mismatches,audio_rms_dbfs=rms,
                master_meter={k:info[k] for k in ("lufs","true_peak")},render_meter=meter(render))
