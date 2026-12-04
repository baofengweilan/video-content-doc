"""本地离线语音转文字（faster-whisper large-v3 + CUDA）。

用法:
  python stt.py <媒体文件> [--out OUT] [--format txt|srt] [--language zh]
                [--chunk 30] [--beam 5] [--vad] [--prompt "名词1,名词2"]

输出: 默认写到输入文件同目录的 .txt / .srt；结束仅打印一行摘要。
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

CFG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def load_config():
    path = CFG_PATH
    if not os.path.isfile(path):
        path = os.path.join(os.path.dirname(CFG_PATH), "config.example.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def setup_env(cfg):
    hf_home = cfg.get("hf_home")
    if hf_home:
        os.environ.setdefault("HF_HOME", hf_home)
    if os.name == "nt":
        for d in cfg.get("gpu_dll_dirs", []):
            if os.path.isdir(d) and d not in os.environ.get("PATH", ""):
                os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


def patch_av():
    try:
        import av
    except ModuleNotFoundError:
        return
    if getattr(av.open, "_stt_compat", False):
        return
    orig = av.open

    def compat(*a, **k):
        k.pop("metadata_errors", None)
        return orig(*a, **k)

    compat._stt_compat = True
    av.open = compat


def fail(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(2)


def preflight(cfg, device: str | None = None):
    try:
        import ctranslate2
    except ModuleNotFoundError:
        fail("未安装 faster-whisper/ctranslate2：pip install faster-whisper")
    if (device or cfg.get("device", "cpu")).startswith("cuda"):
        if ctranslate2.get_cuda_device_count() < 1:
            fail("未检测到 CUDA 设备；请确认 N 卡驱动正常，或使用 --device cpu")
    model_dir = os.path.join(
        os.environ.get("HF_HOME", os.path.expanduser("~/.cache/huggingface")),
        "hub", "models--Systran--faster-whisper-" + cfg.get("model", "large-v3"),
    )
    if not os.path.isdir(model_dir):
        fail("本地未找到模型缓存 %s；请先下载（HF_ENDPOINT=https://hf-mirror.com）"
             % model_dir)
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    if shutil.which("ffmpeg") is None:
        fail("ffmpeg 不在 PATH 中（用于切块）")


def split_audio(src, chunk_seconds, workdir):
    pattern = os.path.join(workdir, "chunk_%03d.wav")
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-i", src,
        "-ac", "1", "-ar", "16000", "-vn",
        "-f", "segment", "-segment_time", str(chunk_seconds), pattern,
    ]
    subprocess.run(cmd, check=True)
    files = sorted(glob.glob(os.path.join(workdir, "chunk_*.wav")))
    if not files:
        fail("切块失败：没有生成任何音频块（输入可能不含音频流）")
    return files


def fmt_ts(seconds, sep=","):
    ms = max(0, int(round(seconds * 1000)))
    h, rest = divmod(ms, 3600000)
    m, rest = divmod(rest, 60000)
    s, ms = divmod(rest, 1000)
    return "%02d:%02d:%02d%s%03d" % (h, m, s, sep, ms)


def _is_cjk_text(text):
    if not text:
        return False
    cjk = sum(1 for ch in text if '\u4e00' <= ch <= '\u9fff')
    return cjk > len(text) * 0.2


def _ends_sentence(text):
    t = (text or '').rstrip()
    return bool(t) and t[-1] in '.!?。！？'


def _join_text(a, b, gap=0.0):
    """按停顿补标点；中文用。，英文用. , 并补空格。"""
    if not a:
        return b
    if not b:
        return a
    cjk = _is_cjk_text(a)
    punct = ""
    if a[-1] not in "，。！？；：、,.!?;:":
        if gap >= 0.8:
            punct = "。" if cjk else "."
        elif gap >= 0.2:
            punct = "，" if cjk else ","
    if punct:
        if punct in ".!?;:," and not b[0].isspace():
            return a + punct + " " + b
        return a + punct + b
    if a[-1] in ".!?;:,":
        return a + ("" if b[0].isspace() else " ") + b
    if (a[-1].isascii() and a[-1].isalnum()
            and b[0].isascii() and b[0].isalnum()):
        return a + " " + b
    return a + b


_MARKER_RE = re.compile(
    r'(?<=[^，。！？；：、,.!?;:\s])(?<!之)'
    r'(也就是说|换句话说|尤其是|特别是|但是|可是|不过|然而|所以|因此|因为|由于|'
    r'如果|虽然|尽管|然后|接着|后来|于是|而且|并且|同时|甚至|直到|总之|其实|'
    r'譬如|比如|另外|此外|最后|首先|其次|当然|毕竟|反正|否则|不然)'
)


def _add_commas(text):
    """在常见转折/因果/列举词前补逗号，改善长段可读性。"""
    return _MARKER_RE.sub(r'，\1', text)


def _end_punct(text):
    if not text:
        return text
    if text[-1] in "，。！？；：、,.!?;:":
        return text
    return text + ("。" if _is_cjk_text(text) else ".")


def pick_language(votes, probs):
    """从各块的检测结果里选主语言；票数优先，概率次之。"""
    if not votes:
        return None, None
    lang = max(
        votes,
        key=lambda k: (votes[k],
                       sum(probs.get(k, [0.0])) / max(1, len(probs.get(k, [])))))
    vals = probs.get(lang) or []
    prob = round(sum(vals) / len(vals), 4) if vals else None
    return lang, prob


def apply_fixes(text, fixes):
    """按 fixes.json 做专名/同音字替换（区分大小写）。"""
    for src, dst in (fixes or {}).items():
        if src:
            text = text.replace(src, dst)
    return text


def merge_segments(lines, max_chars=160, max_seconds=25.0, max_gap=1.0):
    """把细碎的 whisper 段合并成适合阅读的段落。

    - 相邻段停顿 >= max_gap 秒 → 断段
    - 当前段落超过 max_seconds 秒或 max_chars 字 → 断段
    - 段内按停顿补逗号/句号，段尾补句号
    """
    paras = []
    cur = None
    for start, end, text in lines:
        if cur is None:
            cur = [start, end, text]
            continue
        gap = start - cur[1]
        sentence_break = len(cur[2]) >= 80 and _ends_sentence(cur[2])
        if (gap >= max_gap or (end - cur[0]) > max_seconds
                or len(cur[2]) + len(text) > max_chars or sentence_break):
            cur[2] = _end_punct(_add_commas(cur[2]))
            paras.append(tuple(cur))
            cur = [start, end, text]
        else:
            cur[2] = _join_text(cur[2], text, gap)
            cur[1] = end
    if cur:
        cur[2] = _end_punct(_add_commas(cur[2]))
        paras.append(tuple(cur))
    return paras


def main():
    ap = argparse.ArgumentParser(description="本地离线语音转文字（large-v3）")
    ap.add_argument("input")
    ap.add_argument("--out")
    ap.add_argument("--format", choices=["txt", "srt"], default="txt")
    ap.add_argument("--language", help="zh / en / auto；auto=强制自动检测")
    ap.add_argument("--chunk", type=int)
    ap.add_argument("--beam", type=int)
    ap.add_argument("--vad", action="store_true")
    ap.add_argument("--prompt")
    ap.add_argument("--fixes", help="专名/同音字替换表 JSON（{\"误识别\":\"正确\"}）")
    ap.add_argument("--device", choices=["cuda", "cpu"], help="覆盖 config.device")
    ap.add_argument("--compute-type", default="", help="覆盖 config.compute_type，如 int8_float16")
    ap.add_argument("--raw", action="store_true", help="txt 输出不合并，保留逐段")
    ap.add_argument("--merge-chars", type=int, default=160, help="段落最大字数（默认 160）")
    ap.add_argument("--merge-seconds", type=float, default=25.0, help="段落最大时长秒数（默认 25）")
    ap.add_argument("--merge-gap", type=float, default=1.0, help="停顿超过该秒数则断段（默认 1.0）")
    args = ap.parse_args()

    cfg = load_config()
    setup_env(cfg)
    patch_av()
    device = args.device or cfg.get("device", "cuda")
    compute = args.compute_type or cfg.get("compute_type", "float16")
    preflight(cfg, device)

    src = os.path.abspath(args.input)
    if not os.path.isfile(src):
        fail("输入文件不存在：" + src)

    requested_lang = args.language if args.language is not None else cfg.get("language")
    if requested_lang and str(requested_lang).lower() != "auto":
        language = requested_lang
    else:
        language = None
    chunk_seconds = args.chunk or cfg.get("chunk_seconds", 30)
    beam = args.beam or cfg.get("beam_size", 5)
    use_vad = args.vad or cfg.get("vad_filter", False)
    prompt = args.prompt or cfg.get("initial_prompt") or None
    fixes = {}
    if args.fixes:
        with open(args.fixes, encoding="utf-8") as f:
            fixes = json.load(f)

    from faster_whisper import WhisperModel

    print("loading %s on %s/%s ..." % (cfg["model"], device, compute),
          file=sys.stderr)
    try:
        model = WhisperModel(cfg["model"], device=device, compute_type=compute)
    except RuntimeError as exc:
        if device.startswith("cuda") and "out of memory" in str(exc).lower():
            print("CUDA OOM，优先降级为 cuda/int8_float16 ...", file=sys.stderr)
            try:
                model = WhisperModel(cfg["model"], device="cuda", compute_type="int8_float16")
            except RuntimeError:
                print("cuda/int8_float16 仍失败，降级为 cpu/int8 ...", file=sys.stderr)
                model = WhisperModel(cfg["model"], device="cpu", compute_type="int8")
        else:
            raise

    workdir = tempfile.mkdtemp(prefix="stt-")
    try:
        chunks = split_audio(src, chunk_seconds, workdir)
        lines = []
        lang_votes = {}
        lang_probs = {}
        for i, path in enumerate(chunks):
            offset = i * chunk_seconds
            segments, info = model.transcribe(
                path, language=language, beam_size=beam,
                vad_filter=use_vad, initial_prompt=prompt,
                word_timestamps=False,
            )
            lang = getattr(info, "language", None)
            if lang:
                lang_votes[lang] = lang_votes.get(lang, 0) + 1
                prob = getattr(info, "language_probability", None)
                if prob is not None:
                    lang_probs.setdefault(lang, []).append(float(prob))
            for seg in segments:
                text = seg.text.strip()
                if text:
                    lines.append((offset + seg.start, offset + seg.end, text))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    if fixes:
        lines = [(s, e, apply_fixes(t, fixes)) for s, e, t in lines]

    out = args.out or os.path.splitext(src)[0] + ("." + args.format)
    paragraphs = []
    if args.format == "srt":
        blocks = []
        for i, (start, end, text) in enumerate(lines, 1):
            blocks.append("%d\n%s --> %s\n%s\n" % (i, fmt_ts(start), fmt_ts(end), text))
        content = "\n".join(blocks)
    else:
        paragraphs = (lines if args.raw else
                      merge_segments(lines, args.merge_chars,
                                     args.merge_seconds, args.merge_gap))
        content = "\n".join(
            "[%02d:%02d] %s" % (int(start // 60), int(start % 60), text)
            for start, _end, text in paragraphs
        )
    with open(out, "w", encoding="utf-8") as f:
        f.write(content + "\n")

    detected, detected_prob = pick_language(lang_votes, lang_probs)
    lang_info = {
        "language": detected,
        "probability": detected_prob,
        "requested": language or "auto",
        "votes": lang_votes,
    }
    lang_path = os.path.splitext(out)[0] + ".lang.json"
    with open(lang_path, "w", encoding="utf-8") as f:
        json.dump(lang_info, f, ensure_ascii=False, indent=2)

    duration = 0.0
    if lines:
        duration = lines[-1][1]
    print("OK  format=%s  lang=%s  segments=%d  paragraphs=%d  duration≈%ds  ->  %s"
          % (args.format, detected or "?", len(lines), len(paragraphs or lines),
             int(duration), out))
    print("    language -> %s" % lang_path)


if __name__ == "__main__":
    main()



