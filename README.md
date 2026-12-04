# video-content-doc

**本地视频转写 → 中文《视频内容整理》Word 文档生成器**

把一段视频/音频在本地离线转成文字稿，并按固定版式生成一份完整的 Word 整理文档：封面、可点击目录、分节详解、表格、完整口播稿。全程不上传音频。

支持本地音视频，以及 **B 站、YouTube、抖音** 分享链接：B 站/YouTube 用 `yt-dlp` 取音频和元数据，抖音用 `browser-use` 读取播放器里的原声音频（带 Referer 下载）。

> English: A fully local speech-to-text pipeline that turns videos/audio into a styled Chinese Word report — cover, clickable table of contents, sections, tables, and full transcript. Sources: local files, Bilibili, YouTube, and Douyin (via browser-use player extraction).

示例内容均为虚构，仅用于演示版式。

---

## 特性

- **来源覆盖**：本地文件；B 站 / YouTube（`yt-dlp` 下载音频 + 元数据）；抖音（`browser-use` 打开视频页，读取播放器 `music.playUrl` 原声，`curl` 带 Referer 下载）。
- **本地转写**：faster-whisper `large-v3`，支持 NVIDIA GPU（CUDA）与 CPU 降级。
- **口播稿不切碎**：默认按停顿 / 时长把细碎识别段合并成 20–30 秒的段落，并补句读标点；SRT 仍保留逐句。
- **参考稿版式**：深蓝封面、青绿标题、表头 `#1B6B7A`、隔行 `#EDF3F5`、页眉页脚、目录罗马页码 / 正文阿拉伯页码。
- **目录打开即用**：生成时把条目和页码写死，并插入分页符锁定分页；目录条目是内部超链接，Word / WPS 中 **Ctrl + 鼠标左键** 跳转。
- **内容与样式分离**：正文、分节、表格、口播稿由 `content.json` 驱动；版式由脚本锁定，换内容不需要改样式。
- **自检**：生成结束打印 `toc=N pagebreaks=M links=N`，正常情况下 `links == toc`。

---

## 支持的来源

| 来源 | 取音频 | 元数据 |
|---|---|---|
| 本地文件 | 直接传给 `stt.py` | 手动填写 |
| **Bilibili** | `yt-dlp -f ba -o "<workdir>/audio.%(ext)s" '<url>'` | `yt-dlp --skip-download --dump-json '<url>'` |
| **YouTube** | 同上 | 同上 |
| **抖音** | `browser-use` 打开 `https://www.douyin.com/video/<id>`，读取 `window.player.config.awemeInfo.music.playUrl.urlList[0]`，再用 `curl` 带 `Referer: https://www.douyin.com/` 下载 | 页面读取标题 / 作者 / 发布时间 / 点赞 / 评论；拿不到的字段就不写 |

抖音的完整路径（含播放器取源、下载、`ffprobe` 检查）见 `skills/speech-to-text/SKILL.md` 的「从抖音等短视频链接取音频（优先路径）」。

> 平台接口和反爬策略会变化；本项目只提供本地处理工具，请只处理你拥有版权或已获授权的内容。

---

## 目录结构

```text
video-content-doc/
├─ skills/speech-to-text/
│  ├─ SKILL.md                 # 代理技能说明（工作流 / 文档结构 / 质量规则）
│  ├─ stt.py                   # 本地转写 + 段落合并 + 标点
│  ├─ make_content_doc.py      # content.json → 版式化 docx
│  ├─ config.example.json      # 配置模板（复制为 config.json）
│  └─ templates/example_content.json
├─ examples/synthetic_content.json
├─ requirements.txt
├─ LICENSE
└─ README.md
```

---

## 环境要求

| 项 | 要求 |
|---|---|
| Python | 3.10+ |
| ffmpeg | 在 PATH 中（切块、重采样） |
| GPU | NVIDIA 显卡 + CUDA 推荐；CPU 也能跑，但 large-v3 较慢 |
| Python 包 | `faster-whisper`、`python-docx`（见 `requirements.txt`） |
| 模型 | `large-v3` 约 2.9GB（首次运行会下载） |
| yt-dlp | 可选，下载 B 站 / YouTube 音频与元数据 |
| browser-use | 可选，抖音读取播放器原声（agent skill，不在本仓库内） |

---

## 安装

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

---

## 快速开始

### 1. 取音频（链接来源，可选）

本地文件可跳过这一步，直接把文件传给 `stt.py`。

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

下载后先用 `ffprobe` 确认有 `codec_type=audio`。完整细节见 `skills/speech-to-text/SKILL.md`。

### 2. 转写

```bash
python skills/speech-to-text/stt.py <workdir>/video.mp4
```

默认输出 `<workdir>/video.txt`（按段落合并、带 `[MM:SS]` 时间戳）。
需要逐句原文：加 `--raw`。需要字幕：`--format srt`。

常用参数：

```bash
python skills/speech-to-text/stt.py in.mp4 \
  --language zh \
  --chunk 30 \
  --prompt "Cloudflare, Workers, Turnstile"   # 专名提示，慎用
```

### 3. 取视频元数据（可选）

B 站 / YouTube：

```bash
yt-dlp --skip-download --dump-json '<url>'
```

取 `title / uploader / upload_date / duration_string / view_count / like_count / comment_count / tags / description / webpage_url`。

抖音：用 `browser-use` 在视频页读取标题、作者、发布时间、点赞/评论数；拿不到的字段就删掉对应行，不要猜。

### 4. 写 `content.json`

参考：

- `skills/speech-to-text/templates/example_content.json`
- `examples/synthetic_content.json`

`content.json` 分三块：

| 块 | 内容 |
|---|---|
| `cover` | kicker、1–2 行大标题、副标题、来源 / 发布时间 / 整理时间 / 整理方式、页眉文字、页脚左右文字 |
| `blocks` | 按顺序排列的 `h1 / h2 / p / caption / table / note` |
| `transcript` | 口播稿标题、说明、`lines: [{time, text}]` |

表格列宽：2 列用 `[3.7, 11.8]`，3 列用 `[3.1, 6.5, 5.9]`（cm，合计 15.5）。

### 5. 生成 Word

```bash
python skills/speech-to-text/make_content_doc.py content.json \
  -o "<workdir>/<视频标题>_视频内容整理.docx"
```

自检输出示例：

```text
OK docx -> ...  toc=15  pagebreaks=14  links=15
```

`links == toc` 表示每条目录都带可点击链接。

---

## 目录页码与跳转原理

1. `make_content_doc.py` 先按版式估算每个块的高度（行高、行宽、表格行高按中文 Word 的文档网格校准）。
2. 在正文对应位置插入 `w:pageBreakBefore`，让实际分页与估算一致。
3. 把每个标题写入书签（`_Toc_001`…），目录条目用 `w:hyperlink` 指向书签。
4. 目录页码直接写成文本，打开即显示，不依赖“更新域”。

Word / WPS 中按住 **Ctrl** 点击目录条目跳转；macOS Word 用 **Cmd + 点击**。

如果之后手动改了正文内容，请重新生成一次文档，页码才会同步。

---

## 已知限制

- ASR 的专名/同音字仍可能出错；`stt.py` 的标点是启发式补全，正式发布前建议人工校对。
- 页码模型按中文 Word 的版式校准；不同 Word/WPS/LibreOffice 版本、字体替换可能带来 1 页以内的偏差。
- `make_content_doc.py` 会主动插入分页符，页面底部可能出现少量留白，这是为了让目录页码准确。
- Windows 上如果出现 `cublas64_12.dll is not found`，把 CUDA/cuDNN 的 DLL 目录写进 `config.json` 的 `gpu_dll_dirs`。
- `large-v3` 加载约需 3GB 空闲内存；内存不足时先把 `compute_type` 改为 `int8_float16`，或改用 CPU `int8`。

---

## 版权与免责声明

- 本项目只提供转写与排版工具，不提供任何视频/音频内容。
- 请只处理你拥有版权或已获授权的内容；**不要公开传播他人视频的全文转写**。
- 仓库内的示例均为虚构内容，与任何真实视频无关。
- 软件按 MIT 协议“按现状”提供，不附带任何担保。

---

## License

[MIT](LICENSE) © 2026 baofengweilan
