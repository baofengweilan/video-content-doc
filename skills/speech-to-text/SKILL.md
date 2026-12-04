---
name: speech-to-text
description: 本地离线语音转文字（faster-whisper large-v3，RTX GPU 加速）。用于音视频转写：中文/英文/中英混说、视频口播、会议录音、课程音频，输出带时间戳文字稿或 SRT 字幕，并按固定模板同时生成《视频内容整理》docx（封面、目录、分节详解、表格、完整口播稿；locales.json 多语言界面包）。make_report.py 支持从 URL/本地路径 + 完整 content.json 生成完整整理版 docx，并自动检测口播语言。支持抖音分享链接/视频 ID 直接取原声音频（优先浏览器播放器，不先搜索）；自动处理 GPU 前置检查、CUDA OOM 降级与已知坑（cuBLAS DLL、mkl_malloc、PyAV 兼容）。不用于实时录音。
---

# 语音转文字（speech-to-text）

## 何时用

- 用户要把音频/视频转成文字稿、字幕（SRT）、逐字转录
- 转写完成后，按固定模板同时产出《视频内容整理.docx》（封面/目录/分节详解/表格/全文稿）
- 用户给抖音/短视频分享链接、`modal_id` 或 video_id，需要先取原声音频再转写
- 需要中英混说的识别（产品名、技术术语较多的内容）
- 纯本地离线，不上传音频

## 前置条件（脚本会自动检查）

| 项 | 要求 |
|---|---|
| 模型 | `faster-whisper-large-v3` 已在缓存（`$HF_HOME` 或 `~/.cache/huggingface`） |
| GPU | NVIDIA 显卡 + `ctranslate2.get_cuda_device_count() > 0`；CUDA/cuDNN DLL 由 `gpu_dll_dirs` 提供 |
| ffmpeg | 在 PATH 中（用于切块，16k 单声道） |
| Python 包 | `faster_whisper`、`av`、`numpy`（用户 site-packages）；`python-docx`（生成整理文档） |

## 用法

```powershell
# 文字稿（默认，带 [MM:SS] 时间戳）
python skills/speech-to-text/stt.py "<workdir>/video.mp4"

# 输出 SRT 字幕
python skills/speech-to-text/stt.py "<workdir>/audio.wav" --format srt --out "<workdir>/a.srt"

# 指定语言 / 分块 / 提示词
python ...\stt.py in.mp4 --language zh --chunk 30 --prompt "Cloudflare, Workers, Turnstile"
```

参数：`--out`（默认与输入同名的 .txt/.srt）、`--format txt|srt`、`--language`（默认取 config）、`--chunk`（秒）、`--beam`、`--vad`（默认关闭，开启后可能吞掉短句/音乐段）、`--prompt`（专有名词提示，慎用：放在无语音段可能被回显成幻觉）。txt 默认按停顿合并成段落：`--merge-gap`（默认 1.0 秒）、`--merge-seconds`（默认 25 秒）、`--merge-chars`（默认 160 字）；需要逐段原文加 `--raw`。SRT 始终逐句。

```powershell
# 转写完成后生成「视频内容整理」docx（必做步骤，content.json 结构见下）
python skills/speech-to-text/make_content_doc.py content.json -o "<workdir>/<视频标题>_视频内容整理.docx"

# 打印一份可直接改的 content.json 示例
python skills/speech-to-text/make_content_doc.py --example
```

## 完整整理版生成（URL 或本地路径 + content.json）

```powershell
python skills/speech-to-text/make_report.py "<url-or-file>" --content content.json -o "<out>.docx"
```

流程：yt-dlp 下载（或本地文件）→ stt.py 转写 → 代理写完整 content.json → 一份 docx。
**只交付完整整理版**（概况 / 核心论点 / 逐节详解 / 表格 / 全文稿），不要额外生成基线稿或简版。

## 语言自动检测（默认）

`stt.py` 默认自动检测口播语言，并把结果写到 `<输出>.lang.json`：

```json
{"language": "en", "probability": 0.98, "requested": "auto", "votes": {"en": 3}}
```

生成文档时按检测结果决定正文语言：

- 中文 / 英文 / 日文 / 韩文 / 西语 / 法语 / 德语 / 俄语 / 葡语 / 意语 → 匹配 `locales.json` 里的对应语言包。
- 其他语言 → 正文保持该语言；文档界面回退英文（往 `locales.json` 加一组词即可扩展，不用改代码）。

`make_report.py` 默认 `--language auto --locale auto`，不需要手动传参；只有强制语言时才用 `--language` / `--locale`。

## 从抖音等短视频链接取音频（优先路径）

**用户给了分享链接、`modal_id` 或 video_id 时，不要先用搜索引擎搜视频，也不要先折腾 yt-dlp cookie。** 直接按以下路径取源：

1. `modal_id` / 链接里的 `video/<id>` 就是视频 ID（例如 `modal_id=7713531127265766257`）。
2. 用 **browser-use** 打开 `https://www.douyin.com/video/<id>`，等待播放器加载；普通 `web_fetch` 常只返回登录页，不能作为失败依据。
3. 在页面上下文（browser_exec 的 `js()`）读取播放器对象：
   - 视频流：`window.player.config.url[0].src`（通常只有视频轨，**可能没有音频轨**）
   - 备用视频：`window.player.config.videoUrl[0].src`
   - 原声音频：`window.player.config.awemeInfo.music.playUrl.urlList[0]`（通常是 mp3，长度与视频一致）
4. 下载音频（带 Referer，避免 CDN 403）：

```powershell
curl.exe -L --fail -A "Mozilla/5.0 ... Chrome/158.0.0.0 Safari/537.36" `
  -e "https://www.douyin.com/" -o "<workdir>\video.mp3" "<audio_url>"
```

5. 下载后先 `ffprobe` 看 `codec_type=audio`。如果下载的视频只有 `codec_type=video`，改用 `music.playUrl` 单独下载音频，不要因为视频无音轨就判定视频没声音。
6. 页面播放器拿不到源时，才退回「请用户提供 mp4 文件/分享链接」；**不要把搜索网页作为默认路径**。只有完全没有链接/ID 时才考虑搜索，而且搜索到相似视频不等于同一个源。

### 国际版 TikTok（best-effort）

优先用 `yt-dlp` 的通用 extractor（已内置 TikTok 支持）：

```powershell
yt-dlp -f "bestaudio/best" -x --audio-format m4a --cookies-from-browser chrome -o "audio.%(ext)s" "<url>"
```

TikTok 常需要网络可达 + 登录 cookies；`yt-dlp --skip-download --dump-json "<url>"` 可取元数据。当前技能**没有** TikTok 专用的 browser 取源分支，extractor 被反爬拦截时需手动抓媒体地址或另补分支。

### GPU 显存不足的降级

`large-v3` 在 6GB 显存上可能 `CUDA out of memory`。优先改为 `device="cuda", compute_type="int8_float16"`；仍不行再用 `device="cpu", compute_type="int8"`（慢但可跑）。不要反复以同一 `float16` 配置重试。

## 配置（config.json，同目录）

- `model`: large-v3（多语种，支持中/英）
- `device` / `compute_type`: cuda / float16
- `language`: 留空自动检测（默认）；需要强制时填 zh / en
- `chunk_seconds`: 30（分块转写，避免一次性算整段频谱占大块内存）
- `vad_filter`: false（VAD 在音乐/静音段易误判，导致漏字）
- `initial_prompt`: 默认空；需要时再填产品名词表
- `gpu_dll_dirs`: CUDA/cuDNN DLL 目录（Windows 需要时填写，Linux/macOS 留空）
- `hf_home`: 模型缓存目录（可留空，默认 `~/.cache/huggingface`）

## 已知坑（脚本已内置处理）

| 现象 | 原因 | 处理 |
|---|---|---|
| `Library cublas64_12.dll is not found` | 缺 CUDA 运行库 | 把含 cublas/cudnn 的目录加进 PATH（脚本用 config.gpu_dll_dirs） |
| `mkl_malloc: failed to allocate memory` | 系统内存不足 | 释放内存（关掉不用的应用）后重试 |
| `av.open() got an unexpected keyword argument 'metadata_errors'` | PyAV 新版本移除参数 | 脚本内已打兼容补丁 |
| 输出出现"请不吝点赞订阅"之类 | 无语音段的幻觉 | 保持 `vad_filter=false`、`initial_prompt` 留空 |
| 中文专名识别错 | 声学近似 | 配合 `--prompt` 或人工校对常见产品名 |

## 视频内容整理文档（每次转写必做）

转写成功后，**同时**生成 `<视频标题>_视频内容整理.docx`，与音频放在同一目录。除非用户明确说「只要文字稿 / 不要文档」，否则不要跳过。

### 步骤

1. **取元数据**（用于封面和表 1）：
   - B 站 / YouTube：`yt-dlp --skip-download --dump-json '<url>'`，取 `title / uploader / upload_date / duration_string / view_count / like_count / comment_count / tags / description / webpage_url`。
   - 抖音：用 browser-use 在页面读取标题、作者、发布时间、点赞/评论数；拿不到的字段就删掉该行，不要猜。
2. **写 content.json**：读 `transcript.txt` 和 `<输出>.lang.json`（检测到的 language/probability），**用同一种语言写正文**；`locale` 用检测语言对应的语言包代码（`en / zh / ja / ko / es / fr / de / ru / pt / it`，缺包回退 `en`）。按固定结构填写（模板 `templates/example_content.json`；英文结构见 `templates/example_content_en.json`）。正文是「基于转写稿重新组织」，不是把逐字稿原样贴一遍。`transcript.lines` 要用润色后的版本：按语义合并成 20–30 秒的段落、补全句读标点、校正专名，不要把 stt.py 的原始逐段结果直接贴进去。
3. **生成 docx**：`python make_content_doc.py content.json -o "<视频标题>_视频内容整理.docx"`；**只生成这一份完整整理版**，不要再生成基线/简版。
4. **报告产物**：音频、txt/srt、docx 三个路径一并给出。

### 文档结构（固定）

1. **封面**：kicker（主题英文，脚本自动加字间距）、1–2 行 40pt 大标题、副标题「B站视频《…》内容完整整理」、来源 / 发布时间 / 整理时间 / 整理方式、页脚「视频内容整理文档 + 年月」。
2. **目录页**：生成时直接写入全部条目与页码（静态目录），打开即显示，**不需要右键更新域**。目录条目带超链接：Word/WPS 中 **Ctrl + 鼠标左键点击**跳转（文档面板中直接点击）。页码由生成器按版面估算，并在正文对应位置插入分页符，保证目录页码与实际分页一致。
3. **一、视频概况**：表 1 基本信息（视频标题、UP 主、发布平台 / 时间、播放数据、视频链接、视频标签）+「视频官方简介原文」+「1.1 整理说明（请先读）」。
4. **二、核心论点**：3–5 段，先给主论点，再给限定条件 / 反方信息。
5. **三、内容逐节详解**：每节一个 `h2`，标题带起始时间（如 `3.1 域名解析与安全防护（00:30 起）`）；信息密度高的主题加一张「要点 / 额度总览」表。
6. **四、评论区风向（热评与弹幕）**：只有真的抓到评论 / 弹幕时才写，用表 3 / 表 4；**抓不到就整节省略，绝不编造**。
7. **五、补充提醒（整理者核对）**：只写能从元数据、官方文档或公开资料核实的内容，并注明「整理者补充，实际以官方为准」。
8. **六、完整口播文字稿（全文收录）**：逐段 `[MM:SS] 文本`，保留口语语气；同音错字与专名做最小校正。

### 文档结构（英文版，locale=en）

1. **1. Video Overview**：Table 1 metadata + `1.1 About this document`。
2. **2. Core Takeaways**：3 段左右，先主论点，再限定条件。
3. **3. Section-by-Section**：每个 `h2` 带时间（`3.1 ... (00:00)`）；必要时加 Table 2（demo flow / comparison）。
4. **4. What the Video Does Not Say**：视频没给的发布日期、硬件、准确率、地区等；如果有真实评论/弹幕，可改成 `4. Audience Reaction`，其余顺延。
5. **5. Full Transcript**：逐段 `[MM:SS]` 全文稿。

### 生成后检查（实战清单）

- 读 `<输出>.lang.json`，确认检测语言与 `locale` 语言包一致（缺包应为英文回退）。
- 生成器输出 `toc=N pagebreaks=M links=N`，确认 `links == toc`。
- 英文稿检查 `word.word` 这种缺空格问题；标点后应有空格。
- 专名用 `--fixes fixes.json` 统一（如 `Nvidia Ace → NVIDIA ACE`）；正文和全文稿都要一致。
- 只交付完整整理版；不要额外生成基线/简版。完整版必须由代理写 content.json（含核心论点/逐节详解）后构建。
- 在 Word/WPS 里打开，确认目录可点击、页码与正文一致。

### 专名 / 同音字修正

```powershell
python skills/speech-to-text/stt.py audio.mp3 --fixes fixes.json
python skills/speech-to-text/make_report.py "<url-or-file>" --fixes fixes.json -o report.docx
```

`fixes.json` 是 `{"误识别": "正确"}`，参考 `fixes.example.json`。替换区分大小写，按顺序执行。

### content.json 要点

```json
{
  "locale": "zh",
  "cover": {"kicker": "...", "title_lines": ["...", "..."], "subtitle": "...",
            "source": "...", "published": "...", "organized": "...",
            "method": "...", "header": "...", "footer_left": "...", "footer_right": "..."},
  "blocks": [
    {"type": "h1", "text": "一、视频概况"},
    {"type": "caption", "text": "表 1  视频基本信息"},
    {"type": "table", "widths_cm": [3.7, 11.8], "header": ["项目", "内容"],
     "rows": [["视频标题", "..."]]},
    {"type": "p", "text": "..."},
    {"type": "h2", "text": "1.1 整理说明（请先读）"},
    {"type": "note", "text": "..."}
  ],
  "transcript": {"heading": "六、完整口播文字稿（全文收录）", "note": "...",
                 "lines": [{"time": "00:00", "text": "..."}]}
}
```

- `blocks` 支持 `h1 / h2 / p / caption / table / note`，按顺序渲染。
- `locale`：语言包代码（`en / zh / ja / ko / es / fr / de / ru / pt / it`，缺包回退 `en`），只影响目录标题、封面页脚等界面文案，不影响转写语言。
- 表格列宽：2 列用 `[3.7, 11.8]`，3 列用 `[3.1, 6.5, 5.9]`（单位 cm，合计 15.5）。
- `note` 是灰色斜体小字（整理说明、口播稿提示用）。
- 样式、封面、目录、页眉页脚、页码全部由脚本锁定（深蓝封面 `#162235`、标题 `#175470`、表头 `#1B6B7A`、隔行 `#EDF3F5`、目录罗马页码、正文阿拉伯页码），**不要手改样式**。

### 质量规则

- 所有分节内容必须来自转写稿、元数据或可核实的公开资料；不确定的专名保留原样或用 `[?]` 标注，不臆造。
- 数字、额度、日期以视频口径为准；视频未说的补充信息必须单独放进「五、补充提醒」并注明来源。
- 正文用完整中文标点；口播稿保留口语（嗯、那个、脏话等）不改写，但应补全句读标点、按 20–30 秒合并成段，不要切成逐句短行。
- 英文口播稿：当前段 ≥80 字符且以 `.`/`!`/`?` 结尾时优先断段；英文标点后补空格，避免 `word.word`。
- 专名用 `--fixes fixes.json` 统一（如 `Nvidia Ace → NVIDIA ACE`），正文与全文稿保持一致。
- 标题过长时拆成 1–2 行放 `title_lines`，不要缩小字号。

## 输出约定

- txt：默认每段 `[MM:SS] 段落文本`（按停顿合并），`--raw` 时恢复逐段短句
- srt：标准 SRT 块（逐句），可直接导入剪映/播放器
- docx：`<视频标题>_视频内容整理.docx`（封面 + 目录 + 分节详解 + 表格 + 完整口播稿）
- make_content_doc.py 结束时打印 `toc=N pagebreaks=M links=N`；正常情况下 `links` 应等于 `toc`（目录条目全部可点击）
- 脚本结束时打印一行摘要（时长/块数/句数/输出路径），不要把全文打印到终端