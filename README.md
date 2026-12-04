# video-content-doc

**Link or local file → auto-download → transcribe → styled Chinese/English DOCX report.**

Give it a Bilibili / YouTube / Douyin / TikTok link, or a local audio/video file. For links, `yt-dlp` downloads the audio (Douyin uses `browser-use` to read the player's original audio); for local files it reads them directly. Transcription runs **locally** with faster-whisper — nothing is uploaded. Output: a Word report with cover, clickable TOC, sections, tables, and the full transcript.

The spoken language is **auto-detected**: the transcript stays in that language, and the document chrome follows the matching locale pack (`zh / en / ja / ko / es / fr / de / ru / pt / it`), falling back to English. `locale` can force a specific pack when needed.

Supported sources: local files, **Bilibili**, **YouTube**, **Douyin**, and **TikTok** — Bilibili/YouTube/TikTok via `yt-dlp` (TikTok is best-effort and may need network access + cookies), Douyin via `browser-use` reading the player's original audio.

> 中文版在下方 · Chinese version below.

---

## English

### Features

- **Source coverage**: local files; Bilibili/YouTube/TikTok (`yt-dlp` for audio + metadata; TikTok is best-effort and may need cookies); Douyin (`browser-use` opens the video page, reads `music.playUrl`, downloads with a `Referer` header).
- **Local ASR**: faster-whisper `large-v3`, CUDA on NVIDIA GPUs, CPU fallback.
- **Multilingual ASR, locale packs**: `large-v3` supports 99 languages. Document chrome ships packs for `en / zh / ja / ko / es / fr / de / ru / pt / it`; missing languages fall back to English. Add a pack in `locales.json` to extend, no code change.
- **One-command pipeline**: `make_report.py '<url-or-path>'` downloads/reads the media, transcribes, and renders a baseline DOCX in one run; pass `--content` for the richer analysis report.
- **Readable transcript**: tiny ASR segments are merged into 20–30 s paragraphs with punctuation; English breaks at sentence ends once a paragraph is long enough. SRT keeps sentence-level timing.
- **Fixes map**: `--fixes fixes.json` normalizes product names the ASR misheard (for example `Nvidia Ace` → `NVIDIA ACE`); `fixes.example.json` is a template.
- **Styled DOCX**: dark cover, teal headings, table header `#1B6B7A`, alternating rows `#EDF3F5`, headers/footers, Roman page numbers for the TOC and Arabic for the body.
- **TOC ready on open**: entries and page numbers are written at build time, page breaks are inserted to lock pagination, and each entry is an internal hyperlink. Ctrl+Click (Cmd+Click on macOS) in Word/WPS jumps to the section.
- **Content/style separation**: sections, tables, and transcript come from `content.json`; styling is locked in the generator.
- **Self-check**: the generator prints `toc=N pagebreaks=M links=N`; `links == toc` means every TOC entry is clickable.

### Supported sources

| Source | Audio | Metadata |
|---|---|---|
| Local file | Pass it directly to `stt.py` | Fill manually |
| **Bilibili** | `yt-dlp -f ba -o "<workdir>/audio.%(ext)s" '<url>'` | `yt-dlp --skip-download --dump-json '<url>'` |
| **YouTube** | Same as above | Same as above |
| **TikTok** | `yt-dlp -f "bestaudio/best" -x --audio-format m4a --cookies-from-browser chrome '<url>'` | `yt-dlp --skip-download --dump-json '<url>'` (cookies may be required) |
| **Douyin** | `browser-use` opens `https://www.douyin.com/video/<id>`, read `window.player.config.awemeInfo.music.playUrl.urlList[0]`, then `curl` with `Referer: https://www.douyin.com/` | Read title/author/date/likes/comments from the page; omit fields you cannot get |

The full Douyin path (player extraction, download, `ffprobe` check) is in `skills/speech-to-text/SKILL.md` under "从抖音等短视频链接取音频（优先路径）".

TikTok goes through the generic `yt-dlp` extractor. This repo does **not** include a TikTok-specific `browser-use` fallback; if the extractor is blocked, capture the media URL manually or add a TikTok branch.

> Platform APIs and anti-bot rules change. This project only provides local processing tools; only process content you own or are authorized to use.

### One-command pipeline

Give it a URL or a local path; it does download → ASR → DOCX in one run:

```bash
python skills/speech-to-text/make_report.py '<url-or-local-path>' -o report.docx
```

- **Defaults**: `--language auto` detects the spoken language; `--locale auto` uses Chinese labels for a Chinese video and English labels otherwise. No flags needed.
- URL: `yt-dlp` downloads the best audio and metadata (Bilibili / YouTube / TikTok; Douyin best-effort).
- Local path: used directly; duration via `ffprobe`.
- Output: cover + metadata table + full transcript, with the same static/clickable TOC.
- This baseline does **not** invent analysis sections. For the fuller “core arguments / section-by-section” report, pass a prepared `content.json` with `--content`, or let the agent workflow in `SKILL.md` build it.
- Force a language only when needed: `--language en --locale en`.

```bash
python skills/speech-to-text/make_report.py '<url>' --content report.json -o report.docx
```

Normalize product names the ASR misheard:

```bash
python skills/speech-to-text/make_report.py '<url-or-path>' \
  --fixes fixes.example.json -o report.docx
```

### Repo layout

```text
video-content-doc/
├─ skills/speech-to-text/
│  ├─ SKILL.md                 # agent workflow / report structure / quality rules
│  ├─ stt.py                   # local ASR + paragraph merge + punctuation
│  ├─ make_content_doc.py      # content.json → styled docx
│  ├─ make_report.py           # one command: URL/local file → docx
│  ├─ config.example.json      # copy to config.json
│  ├─ locales.json             # document chrome packs (en/zh/ja/ko/es/fr/de/ru/pt/it)
│  ├─ fixes.example.json       # proper-noun / homophone replacement map
│  └─ templates/
│     ├─ example_content.json
│     └─ example_content_en.json
├─ examples/synthetic_content.json
├─ tests/test_core.py
├─ .github/workflows/ci.yml
├─ requirements.txt
├─ LICENSE
└─ README.md
```

### Requirements

| Item | Requirement |
|---|---|
| Python | 3.10+ |
| ffmpeg | On PATH (chunking, resampling) |
| GPU | NVIDIA + CUDA recommended; CPU works but `large-v3` is slow |
| Python packages | `faster-whisper`, `python-docx` (see `requirements.txt`) |
| Model | `large-v3`, ~2.9 GB (downloaded on first run) |
| yt-dlp | Optional; Bilibili/YouTube audio + metadata |
| browser-use | Optional; Douyin player extraction (an external agent skill, not vendored here) |

### Install

```bash
git clone https://github.com/baofengweilan/video-content-doc.git
cd video-content-doc
pip install -r requirements.txt
```

Copy the config:

```bash
cd skills/speech-to-text
cp config.example.json config.json
```

Edit `config.json`:

- `device`: `cuda` or `cpu`
- `compute_type`: `float16` (GPU), `int8_float16` (tight VRAM), `int8` (CPU)
- `language`: `zh`, `en`, or empty for auto-detect
- `hf_home`: model cache directory; empty = `~/.cache/huggingface`
- `gpu_dll_dirs`: CUDA/cuDNN DLL directory on Windows (empty on Linux/macOS)

Download the model (or just run `stt.py`, which downloads it automatically):

```bash
python -c "from faster_whisper import WhisperModel; WhisperModel('large-v3')"
```

China mirror:

```bash
# Linux/macOS
export HF_ENDPOINT=https://hf-mirror.com
# Windows PowerShell
$env:HF_ENDPOINT = 'https://hf-mirror.com'
```

### Quick start

#### 1. Get the audio (optional, for URLs)

Skip this for local files.

**Bilibili / YouTube:**

```bash
yt-dlp -f ba -o "<workdir>/audio.%(ext)s" '<url>'
```

**Douyin:**

Use `browser-use` to open `https://www.douyin.com/video/<id>`, then read from the page:

- video stream: `window.player.config.url[0].src` (may have no audio track)
- original audio: `window.player.config.awemeInfo.music.playUrl.urlList[0]`

Download with a Referer:

```bash
curl.exe -L --fail -A "<browser UA>" \
  -e "https://www.douyin.com/" \
  -o "<workdir>/audio.mp3" "<audio_url>"
```

Run `ffprobe` and confirm a `codec_type=audio` stream before transcribing.

#### 2. Transcribe

```bash
python skills/speech-to-text/stt.py <workdir>/audio.m4a --language en
```

Defaults to `<workdir>/audio.txt` with `[MM:SS]` timestamps, merged into paragraphs.
Use `--raw` for unmerged segments; `--format srt` for subtitles.

```bash
python skills/speech-to-text/stt.py in.mp4 \
  --language zh \
  --chunk 30 \
  --prompt "Cloudflare, Workers, Turnstile"   # proper-noun hint; use sparingly
```

#### 3. Metadata (optional)

Bilibili / YouTube:

```bash
yt-dlp --skip-download --dump-json '<url>'
```

Use `title / uploader / upload_date / duration_string / view_count / like_count / comment_count / tags / description / webpage_url`.

Douyin: read title, author, publish time, likes and comments from the page with `browser-use`; drop fields you cannot get.

#### 4. Write `content.json`

See:

- `skills/speech-to-text/templates/example_content.json`
- `skills/speech-to-text/templates/example_content_en.json`
- `examples/synthetic_content.json`

Three top-level keys:

| Key | Content |
|---|---|
| `locale` | Document chrome language: `zh` (default) or `en` (TOC title, cover footer) |
| `cover` | kicker, 1–2 title lines, subtitle, source / published / organized / method, header, footer |
| `blocks` | ordered `h1 / h2 / p / caption / table / note` blocks |
| `transcript` | heading, note, `lines: [{time, text}]` |

Table widths: 2 columns `[3.7, 11.8]`; 3 columns `[3.1, 6.5, 5.9]` (cm, total 15.5).

#### 5. Generate the DOCX

```bash
python skills/speech-to-text/make_content_doc.py content.json \
  -o "<workdir>/<title>_视频内容整理.docx"
```

Example output:

```text
OK docx -> ...  toc=15  pagebreaks=14  links=15
```

### Languages

`faster-whisper` uses OpenAI Whisper `large-v3`, a multilingual model trained on 99 languages. English is fully supported, as are Chinese and mixed Chinese/English speech.

**Default: auto-detect.** `language` is empty in `config.example.json`; `stt.py` detects the spoken language and writes it (with probability) to `<output>.lang.json`.

- Chinese video → Chinese transcript, `locale` auto → `zh` pack (`目 录`).
- English video → English transcript, `locale` auto → `en` pack (`Contents`).
- Japanese / Korean / Spanish / French / German / Russian / Portuguese / Italian → matching pack.
- Any other language → transcript stays in that language; document chrome falls back to English (add a pack in `locales.json` to localize it).

Override only when needed:

- `--language <code>` forces the ASR language; `--locale <code>` forces the document pack.
- `large-v3` is not the English-only `.en` checkpoint. Explicit `--language en` can help on very short or noisy clips.

The agent workflow reads `<output>.lang.json` and writes the analysis in the same language, so no manual flag is needed end to end.

### TOC and page numbers

1. `make_content_doc.py` estimates block heights using Chinese Word layout metrics (line height, line width, table row height).
2. It inserts `w:pageBreakBefore` at the computed boundaries so the actual pagination matches.
3. Each heading gets a bookmark (`_Toc_001`…); each TOC entry is a `w:hyperlink` to that bookmark.
4. Page numbers are plain text written at build time — no "update field" step.

Ctrl+Click (Cmd+Click on macOS) a TOC entry in Word/WPS. The in-app document panel usually supports a plain click.

If you edit the body manually, regenerate the document so page numbers stay in sync.

### Tests

```bash
python -m unittest discover -s tests -v
```

Covers language voting, the fixes map, English punctuation/spacing, sentence-aware breaks, locale packs, and a full English template build.

### Limitations

- ASR can still mishear names and homophones; punctuation is heuristic. Proofread before publishing.
- Page numbers are calibrated for Chinese Word layout; font substitution or a different Word/WPS/LibreOffice version can shift them by up to a page.
- The generator inserts page breaks, so the bottom of a page may have some whitespace. That is intentional: it keeps the TOC page numbers accurate.
- Windows `cublas64_12.dll is not found`: add the CUDA/cuDNN DLL directory to `gpu_dll_dirs`.
- `large-v3` needs ~3 GB free RAM to load. If memory is tight, use `int8_float16` or CPU `int8`.

### Copyright

- This project provides transcription and typesetting tools only; it ships no video/audio content.
- Only process content you own or are authorized to use. **Do not republish full transcripts of other people's videos.**
- All examples in this repo are fictional and unrelated to any real video.
- Provided "as is", without warranty.

---

## 中文

### 简介

给一段 **B 站 / YouTube / 抖音 / TikTok 链接**，或直接给**本地音视频文件**：链接由 `yt-dlp` 下载音频（抖音走 `browser-use` 读取播放器原声），本地文件直接读取；随后在本机用 faster-whisper 转写，最后生成一份带封面、可点击目录、分节详解、表格、完整口播稿的 Word 整理文档。音频不上传；文档界面自动跟随检测语言（内置中/英/日/韩/西/法/德/俄/葡/意，缺包回退英文）。

### 特性

- **来源覆盖**：本地文件；B 站 / YouTube / TikTok（`yt-dlp` 下载音频 + 元数据；TikTok 为 best-effort，常需 cookies）；抖音（`browser-use` 打开视频页，读取播放器 `music.playUrl` 原声，`curl` 带 Referer 下载）。
- **本地转写**：faster-whisper `large-v3`，支持 NVIDIA GPU（CUDA）与 CPU 降级。
- **多语种 ASR，locale 语言包**：`large-v3` 支持 99 种语言；文档界面内置 `en / zh / ja / ko / es / fr / de / ru / pt / it` 语言包，缺失语言回退英文。往 `locales.json` 加一组词即可扩展，不用改代码。
- **一键生成**：`make_report.py '<url-or-path>'` 下载/读取媒体 → 转写 → 直接生成基线 docx；需要完整分析版时传 `--content`。
- **口播稿不切碎**：默认按停顿 / 时长把细碎识别段合并成 20–30 秒的段落，并补句读标点；SRT 仍保留逐句。
- **参考稿版式**：深蓝封面、青绿标题、表头 `#1B6B7A`、隔行 `#EDF3F5`、页眉页脚、目录罗马页码 / 正文阿拉伯页码。
- **目录打开即用**：生成时把条目和页码写死，并插入分页符锁定分页；目录条目是内部超链接，Word / WPS 中 **Ctrl + 鼠标左键** 跳转（macOS 用 Cmd + 点击）。
- **内容与样式分离**：正文、分节、表格、口播稿由 `content.json` 驱动；版式由脚本锁定，换内容不需要改样式。
- **自检**：生成结束打印 `toc=N pagebreaks=M links=N`，正常情况下 `links == toc`。

### 支持的来源

| 来源 | 取音频 | 元数据 |
|---|---|---|
| 本地文件 | 直接传给 `stt.py` | 手动填写 |
| **Bilibili** | `yt-dlp -f ba -o "<workdir>/audio.%(ext)s" '<url>'` | `yt-dlp --skip-download --dump-json '<url>'` |
| **YouTube** | 同上 | 同上 |
| **TikTok** | `yt-dlp -f "bestaudio/best" -x --audio-format m4a --cookies-from-browser chrome '<url>'` | `yt-dlp --skip-download --dump-json '<url>'`（常需 cookies） |
| **抖音** | `browser-use` 打开 `https://www.douyin.com/video/<id>`，读取 `window.player.config.awemeInfo.music.playUrl.urlList[0]`，再用 `curl` 带 `Referer: https://www.douyin.com/` 下载 | 页面读取标题 / 作者 / 发布时间 / 点赞 / 评论；拿不到的字段就不写 |

抖音的完整路径（含播放器取源、下载、`ffprobe` 检查）见 `skills/speech-to-text/SKILL.md` 的「从抖音等短视频链接取音频（优先路径）」。

TikTok 走 `yt-dlp` 的通用 extractor。本仓库**没有** TikTok 专用的 `browser-use` 取源分支；如果 extractor 被反爬拦截，需要手动抓媒体地址，或补一个 TikTok 分支。

> 平台接口和反爬策略会变化；本项目只提供本地处理工具，请只处理你拥有版权或已获授权的内容。

### 一键生成（URL 或本地路径）

```bash
python skills/speech-to-text/make_report.py '<url-or-local-path>' -o report.docx
```

- **默认自动**：`--language auto` 检测口播语言；`--locale auto` 匹配对应语言包，缺包回退英文。不需要手动传参数。
- URL：`yt-dlp` 下载最佳音频 + 元数据（B 站 / YouTube / TikTok；抖音 best-effort）。
- 本地路径：直接使用；时长用 `ffprobe` 读取。
- 输出：封面 + 基本信息表 + 完整口播稿，目录仍为静态可点击。
- 这是**基线稿**，不会编造“核心论点 / 逐节详解”等分析章节；需要完整版时，传入准备好的 `content.json`，或让 `SKILL.md` 里的代理工作流补充。
- 只有需要强制语言时才加 `--language en --locale en` 这类参数。

```bash
python skills/speech-to-text/make_report.py '<url>' --content report.json -o report.docx
```

ASR 专名听错时用修正表：

```bash
python skills/speech-to-text/make_report.py '<url-or-local-path>' \
  --fixes fixes.example.json -o report.docx
```

### 目录结构

```text
video-content-doc/
├─ skills/speech-to-text/
│  ├─ SKILL.md                 # 代理技能说明（工作流 / 文档结构 / 质量规则）
│  ├─ stt.py                   # 本地转写 + 段落合并 + 标点
│  ├─ make_content_doc.py      # content.json → 版式化 docx
│  ├─ make_report.py           # 一条命令：URL/本地文件 → docx
│  ├─ config.example.json      # 配置模板（复制为 config.json）
│  ├─ locales.json             # 界面语言包（en/zh/ja/ko/es/fr/de/ru/pt/it）
│  ├─ fixes.example.json       # 专名/同音字替换表
│  └─ templates/
│     ├─ example_content.json
│     └─ example_content_en.json
├─ examples/synthetic_content.json
├─ tests/test_core.py
├─ .github/workflows/ci.yml
├─ requirements.txt
├─ LICENSE
└─ README.md
```

### 环境要求

| 项 | 要求 |
|---|---|
| Python | 3.10+ |
| ffmpeg | 在 PATH 中（切块、重采样） |
| GPU | NVIDIA 显卡 + CUDA 推荐；CPU 也能跑，但 large-v3 较慢 |
| Python 包 | `faster-whisper`、`python-docx`（见 `requirements.txt`） |
| 模型 | `large-v3` 约 2.9GB（首次运行会下载） |
| yt-dlp | 可选，下载 B 站 / YouTube 音频与元数据 |
| browser-use | 可选，抖音读取播放器原声（agent skill，不在本仓库内） |

### 安装

```bash
git clone https://github.com/baofengweilan/video-content-doc.git
cd video-content-doc
pip install -r requirements.txt
```

复制配置：

```bash
cd skills/speech-to-text
cp config.example.json config.json
```

按机器情况修改 `config.json`：

- `device`: `cuda` 或 `cpu`
- `compute_type`: `float16`（GPU）、`int8_float16`（显存紧张）、`int8`（CPU）
- `language`: `zh`、`en`，留空则自动检测
- `hf_home`: 模型缓存目录，留空则用 `~/.cache/huggingface`
- `gpu_dll_dirs`: Windows 下 CUDA/cuDNN DLL 所在目录（Linux/macOS 留空）

首次下载模型（也可以直接跑 `stt.py`，它会自动下载）：

```bash
python -c "from faster_whisper import WhisperModel; WhisperModel('large-v3')"
```

国内网络可设置镜像：

```bash
# Linux/macOS
export HF_ENDPOINT=https://hf-mirror.com
# Windows PowerShell
$env:HF_ENDPOINT = 'https://hf-mirror.com'
```

### 快速开始

#### 1. 取音频（链接来源，可选）

本地文件可跳过这一步。

**B 站 / YouTube：**

```bash
yt-dlp -f ba -o "<workdir>/audio.%(ext)s" '<url>'
```

**抖音：**

用 `browser-use` 打开 `https://www.douyin.com/video/<id>`，在页面上下文读取：

- 视频流：`window.player.config.url[0].src`（可能没有音频轨）
- 原声音频：`window.player.config.awemeInfo.music.playUrl.urlList[0]`

然后带 Referer 下载：

```bash
curl.exe -L --fail -A "<浏览器 UA>" \
  -e "https://www.douyin.com/" \
  -o "<workdir>/audio.mp3" "<audio_url>"
```

下载后先用 `ffprobe` 确认有 `codec_type=audio`。

#### 2. 转写

```bash
python skills/speech-to-text/stt.py <workdir>/audio.m4a --language zh
```

默认输出 `<workdir>/audio.txt`（按段落合并、带 `[MM:SS]` 时间戳）。
需要逐句原文：加 `--raw`。需要字幕：`--format srt`。

```bash
python skills/speech-to-text/stt.py in.mp4 \
  --language zh \
  --chunk 30 \
  --prompt "Cloudflare, Workers, Turnstile"   # 专名提示，慎用
```

#### 3. 取视频元数据（可选）

B 站 / YouTube：

```bash
yt-dlp --skip-download --dump-json '<url>'
```

取 `title / uploader / upload_date / duration_string / view_count / like_count / comment_count / tags / description / webpage_url`。

抖音：用 `browser-use` 在视频页读取标题、作者、发布时间、点赞/评论数；拿不到的字段就删掉对应行，不要猜。

#### 4. 写 `content.json`

参考：

- `skills/speech-to-text/templates/example_content.json`
- `skills/speech-to-text/templates/example_content_en.json`
- `examples/synthetic_content.json`

`content.json` 分三块：

| 块 | 内容 |
|---|---|
| `locale` | 文档界面语言：`zh`（默认）或 `en`（目录标题、封面页脚） |
| `cover` | kicker、1–2 行大标题、副标题、来源 / 发布时间 / 整理时间 / 整理方式、页眉文字、页脚左右文字 |
| `blocks` | 按顺序排列的 `h1 / h2 / p / caption / table / note` |
| `transcript` | 口播稿标题、说明、`lines: [{time, text}]` |

表格列宽：2 列用 `[3.7, 11.8]`，3 列用 `[3.1, 6.5, 5.9]`（cm，合计 15.5）。

#### 5. 生成 Word

```bash
python skills/speech-to-text/make_content_doc.py content.json \
  -o "<workdir>/<视频标题>_视频内容整理.docx"
```

自检输出示例：

```text
OK docx -> ...  toc=15  pagebreaks=14  links=15
```

`links == toc` 表示每条目录都带可点击链接。

### 语言支持

`faster-whisper` 使用 OpenAI Whisper `large-v3`，这是一个多语种模型（99 种语言）。英文完全支持，中文和中英混说也支持。

**默认自动检测**：`config.example.json` 的 `language` 为空；`stt.py` 会把检测到的语言和概率写到 `<输出>.lang.json`。

- 中文 / 英文 / 日文 / 韩文 / 西语 / 法语 / 德语 / 俄语 / 葡语 / 意语 → 匹配对应语言包。
- 其他语言 → 转写和正文保持该语言；文档界面回退英文（在 `locales.json` 加一组词即可本地化）。

只有需要强制时才传：

- `--language <code>` 强制转写语言；`--locale <code>` 强制文档语言包。
- `large-v3` 不是英文专用的 `.en` 模型；短音频/噪声大时，显式 `--language en` 可以减少误检测。

代理工作流会读 `<输出>.lang.json`，用同一种语言写分析正文，所以端到端不需要手动传语言参数。

### 目录页码与跳转原理

1. `make_content_doc.py` 先按版式估算每个块的高度（行高、行宽、表格行高按中文 Word 的文档网格校准）。
2. 在正文对应位置插入 `w:pageBreakBefore`，让实际分页与估算一致。
3. 把每个标题写入书签（`_Toc_001`…），目录条目用 `w:hyperlink` 指向书签。
4. 目录页码直接写成文本，打开即显示，不依赖“更新域”。

Word / WPS 中按住 **Ctrl** 点击目录条目跳转；macOS Word 用 **Cmd + 点击**。文档面板中通常直接点击即可。

如果之后手动改了正文内容，请重新生成一次文档，页码才会同步。

### 测试

```bash
python -m unittest discover -s tests -v
```

覆盖语言投票、`fixes` 替换、英文标点/空格、句末断段、locale 语言包、英文模板生成。

### 已知限制

- ASR 的专名/同音字仍可能出错；`stt.py` 的标点是启发式补全，正式发布前建议人工校对。
- 页码模型按中文 Word 的版式校准；不同 Word/WPS/LibreOffice 版本、字体替换可能带来 1 页以内的偏差。
- `make_content_doc.py` 会主动插入分页符，页面底部可能出现少量留白，这是为了让目录页码准确。
- Windows 上如果出现 `cublas64_12.dll is not found`，把 CUDA/cuDNN 的 DLL 目录写进 `config.json` 的 `gpu_dll_dirs`。
- `large-v3` 加载约需 3GB 空闲内存；内存不足时先把 `compute_type` 改为 `int8_float16`，或改用 CPU `int8`。

### 版权与免责声明

- 本项目只提供转写与排版工具，不提供任何视频/音频内容。
- 请只处理你拥有版权或已获授权的内容；**不要公开传播他人视频的全文转写**。
- 仓库内的示例均为虚构内容，与任何真实视频无关。
- 软件按 MIT 协议“按现状”提供，不附带任何担保。

---

## License

[MIT](LICENSE) © 2026 baofengweilan