import os, re, asyncio, subprocess
from PIL import Image, ImageEnhance
import edge_tts

def clean_str(val):
    return re.sub(r'[\r\n\t\x00-\x1f\x7f]', '', str(val)).strip()

TITLE = clean_str(os.environ.get("SHORTS_TITLE", "소름 돋는 실화 #Shorts"))
HOOK = clean_str(os.environ.get("SHORTS_HOOK", "집 천장에서 매일 밤 발소리가 들렸던 이유"))
S1 = clean_str(os.environ.get("SHORTS_S1", "혼자 자취하던 여성은 밤마다 천장에서 발소리를 들었습니다. 처음엔 윗집 소리라 여겼죠."))
S2 = clean_str(os.environ.get("SHORTS_S2", "하지만 윗집은 몇 달째 비어 있는 공실이었습니다. 소리는 점점 거실 쪽으로 다가왔죠."))
S3 = clean_str(os.environ.get("SHORTS_S3", "수상함을 느낀 그녀는 몰래 거실에 카메라를 설치했습니다. 다음 날 영상을 확인하고 얼어붙었죠."))
TWIST = clean_str(os.environ.get("SHORTS_TWIST", "영상 속엔 천장 환기구에서 내려오는 낯선 남자가 찍혀 있었습니다. 범인은 전날 다녀간 수리공이었죠."))

VOICE_STORY = "ko-KR-SunHiNeural"

async def generate_tts(text, voice, raw_file, final_file, rate="+8%", end_pad=0.22):
    await edge_tts.Communicate(text, voice, rate=rate, volume="+12%").save(raw_file)
    af = f"silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse,apad=pad_dur={end_pad}"
    subprocess.run(["ffmpeg", "-y", "-i", raw_file, "-af", af, "-c:a", "libmp3lame", "-q:a", "2", final_file], check=True)

def get_duration(filename):
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", filename]
    return float(subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout)

def split_4lines(text, max_chars=16):
    clean = " ".join(clean_str(text).split())
    words = clean.split(" ")
    l1, l2, l3, l4 = "", "", "", ""
    step = 1
    for w in words:
        if step == 1:
            cand = (l1 + " " + w).strip()
            if len(cand) <= max_chars: l1 = cand
            else: step = 2; l2 = w
        elif step == 2:
            cand = (l2 + " " + w).strip()
            if len(cand) <= max_chars: l2 = cand
            else: step = 3; l3 = w
        elif step == 3:
            cand = (l3 + " " + w).strip()
            if len(cand) <= max_chars: l3 = cand
            else: step = 4; l4 = w
        else:
            l4 = (l4 + " " + w).strip()
    return l1, l2, l3, l4

def write_line(filename, text):
    with open(filename, "w", encoding="utf-8") as f:
        f.write(clean_str(text))

def prepare_bg(out_path="final_bg.jpg"):
    for fname in ["bg.jpg", "bg.png", "bg.jpeg"]:
        if os.path.exists(fname):
            img = Image.open(fname).convert("RGB").resize((1080, 1920), Image.LANCZOS)
            ImageEnhance.Brightness(img).enhance(0.42).save(out_path, quality=92)
            return
    Image.new("RGB", (1080, 1920), color=(10, 12, 18)).save(out_path)

async def main():
    prepare_bg("final_bg.jpg")
    await generate_tts(HOOK, VOICE_STORY, "h_raw.mp3", "h.mp3", rate="+8%", end_pad=0.25)
    await generate_tts(S1, VOICE_STORY, "s1_raw.mp3", "s1.mp3", rate="+8%", end_pad=0.20)
    await generate_tts(S2, VOICE_STORY, "s2_raw.mp3", "s2.mp3", rate="+8%", end_pad=0.20)
    await generate_tts(S3, VOICE_STORY, "s3_raw.mp3", "s3.mp3", rate="+8%", end_pad=0.25)
    await generate_tts(TWIST, VOICE_STORY, "tw_raw.mp3", "tw.mp3", rate="+7%", end_pad=0.40)

    dh, d1, d2, d3, dtw = get_duration("h.mp3"), get_duration("s1.mp3"), get_duration("s2.mp3"), get_duration("s3.mp3"), get_duration("tw.mp3")
    t1 = dh
    t2 = t1 + d1
    t3 = t2 + d2
    ttw = t3 + d3
    total_dur = ttw + dtw

    with open("concat.txt", "w") as f:
        f.write("file 'h.mp3'\nfile 's1.mp3'\nfile 's2.mp3'\nfile 's3.mp3'\nfile 'tw.mp3'\n")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt", "-c", "copy", "raw_audio.mp3"], check=True)
    subprocess.run(["ffmpeg", "-y", "-i", "raw_audio.mp3", "-filter:a", "loudnorm=I=-15:TP=-1.5:LRA=11", "full_audio.mp3"], check=True)

    font_ko = "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"

    blocks = [
        ("h", HOOK, 0, t1, "#FFD600"),
        ("s1", S1, t1, t2, "white"),
        ("s2", S2, t2, t3, "white"),
        ("s3", S3, t3, ttw, "#80D8FF"),
        ("tw", TWIST, ttw, total_dur, "#FF5252")
    ]

    vf_parts = []
    for prefix, txt, st, et, col in blocks:
        l1, l2, l3, l4 = split_4lines(txt, 16)
        write_line(f"{prefix}_1.txt", l1)
        write_line(f"{prefix}_2.txt", l2)
        write_line(f"{prefix}_3.txt", l3)
        write_line(f"{prefix}_4.txt", l4)
        vf_parts.append(f"drawtext=fontfile={font_ko}:textfile={prefix}_1.txt:fontcolor={col}:fontsize=56:borderw=7:bordercolor=black:x=(w-text_w)/2:y=720:enable='between(t,{st},{et})'")
        vf_parts.append(f"drawtext=fontfile={font_ko}:textfile={prefix}_2.txt:fontcolor={col}:fontsize=56:borderw=7:bordercolor=black:x=(w-text_w)/2:y=800:enable='between(t,{st},{et})'")
        vf_parts.append(f"drawtext=fontfile={font_ko}:textfile={prefix}_3.txt:fontcolor={col}:fontsize=56:borderw=7:bordercolor=black:x=(w-text_w)/2:y=880:enable='between(t,{st},{et})'")
        vf_parts.append(f"drawtext=fontfile={font_ko}:textfile={prefix}_4.txt:fontcolor={col}:fontsize=56:borderw=7:bordercolor=black:x=(w-text_w)/2:y=960:enable='between(t,{st},{et})'")

    vf = ",".join(vf_parts)
    subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", "final_bg.jpg", "-i", "full_audio.mp3", "-vf", vf, "-t", f"{total_dur}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "output.mp4"], check=True)
    print(f"해외 반전 실화 쇼츠 완료 ({total_dur:.1f}초): output.mp4", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
