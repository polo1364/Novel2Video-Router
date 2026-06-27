# Novel2Video Studio

完全本地執行、由開源工具組成的小說轉影片系統。上傳小說 TXT / Markdown 後，自動拆章、拆場景、建立角色與世界觀、生成分鏡、生圖、配音，最後用 FFmpeg 合成 MP4。

> 全程本地、零雲端 API。已接上真實 Ollama（LLM）與 ComfyUI（生圖），並可隨時切回 mock；GPT-SoVITS / CosyVoice 仍為預留 adapter 介面。

## 架構

```
Novel2Video Router/
├── apps/
│   ├── api/        # Python FastAPI 後端 (SQLite + adapters + pipeline)
│   └── web/        # Next.js + TypeScript + Tailwind 前端
├── README.md
└── TODO.md
```

技術選型：

- 前端：Next.js (App Router) + TypeScript + Tailwind CSS
- 後端：Python FastAPI + SQLAlchemy
- 資料庫：SQLite
- 本地 LLM：Ollama（已接上，支援 Qwen / DeepSeek，可切 mock）
- 生圖：ComfyUI（已接上，可切 mock 佔位圖）
- 配音：本地 TTS adapter（mock + CosyVoice 已實作；GPT-SoVITS / ChatTTS 預留 stub）
- 影片合成：FFmpeg（預設）/ MoviePy（可選）

## 設計原則

1. 一切本地、零雲端 API。
2. 所有外部能力（LLM、生圖、TTS、影片）都走抽象 adapter，靠設定切換 mock / 真實實作。
3. pipeline 階段化、可單獨重跑、進度可在 Web UI 觀察。

## 系統需求

- Python 3.11+（已在 3.14 測試）
- Node.js 18+
- FFmpeg（需在 PATH 中，影片合成必需）

> 一鍵環境檢查（於 `apps/api`）：
> ```powershell
> .\.venv\Scripts\python.exe scripts\check_environment.py
> ```
> 檢查 Node / npm / Python / FFmpeg / Ollama（+ 模型）與選用的 ComfyUI / CosyVoice，輸出 PASS / WARN / FAIL 與修正建議。只要 Node、Python、FFmpeg、Ollama 正常即視為核心環境可用；ComfyUI / CosyVoice 未啟動只會 WARN。

## 快速開始

### 後端 (apps/api)

```bash
cd apps/api
python -m venv .venv
.venv\Scripts\activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

API 文件：http://localhost:8000/docs

### 前端 (apps/web)

```bash
cd apps/web
npm install
npm run dev
```

開啟 http://localhost:3000

### 快速試跑

1. 後端（port 8000）與前端（port 3000）都啟動後，開啟 http://localhost:3000
2. 建立專案 → 進入專案 → 上傳 `samples/sample_novel.txt`
3. 按「開始生成」，等待 8 階段進度跑完
4. 在「分鏡 / 影片」分頁查看佔位圖、旁白與合成的 MP4

> 範例小說：[samples/sample_novel.txt](samples/sample_novel.txt)（約 500 字、3 章）

## API 端點

啟動後可於 http://localhost:8000/docs 互動測試。

- `GET /api/health` - 健康檢查（含目前 adapter 設定）
- `POST /api/projects` / `GET /api/projects` / `GET /api/projects/{id}` / `DELETE /api/projects/{id}`
- `POST /api/projects/{id}/novel` - 上傳 TXT / Markdown（multipart）
- `GET /api/projects/{id}/chapters`、`GET /api/chapters/{id}/scenes`、`GET /api/scenes/{id}/shots`
- `GET /api/projects/{id}/characters`、`GET /api/projects/{id}/world`
- `POST /api/projects/{id}/pipeline/run` - 啟動完整 pipeline（背景）
- `POST /api/projects/{id}/pipeline/run/{stage}` - 重跑單一階段
- `GET /api/projects/{id}/pipeline/status` - 查詢進度（前端輪詢）
- `GET /api/projects/{id}/shots` - 結果分鏡（含圖片 / 音訊 asset id）
- `GET /api/assets/{id}/file` - 串流圖片 / 音訊
- `GET /api/projects/{id}/video` - 取得完整影片（`full.mp4`）
- `GET /api/projects/{id}/videos` - 列出所有影片（各章 + 完整片）
- `GET /api/videos/{id}/file` - 串流指定影片

pipeline 階段：`parse_chapters` -> `parse_scenes` -> `extract_characters` -> `extract_world` -> `generate_storyboard` -> `generate_images` -> `generate_audio` -> `compose_video`

## Adapter 切換

- LLM：由 `apps/api/config/models.json` 設定（見「啟用本地 LLM」）。
- 生圖：由 `apps/api/config/tools.json` 的 `image` 設定（見「啟用本地生圖」）。
- 配音：由 `apps/api/config/tools.json` 的 `tts` 設定（見「本地配音」）。
- 影片透過 `apps/api/.env` 的 `VIDEO_ADAPTER` 切換：`ffmpeg`（預設）/ `moviepy`（需 requirements-optional.txt）。

新增真實實作時，只要在對應 `apps/api/app/adapters/<type>/` 新增類別並在 `factory.py` 註冊即可，pipeline 與 API 不需更動。

## 啟用本地 LLM（Ollama）

LLM 採用可切換的 adapter 架構，介面如下（[apps/api/app/adapters/llm/base.py](apps/api/app/adapters/llm/base.py)）：

```python
generate_text(prompt, system="") -> str          # 純文字
generate_json(prompt, schema=None, system="") -> Any  # 產生並解析 JSON
health_check() -> bool                            # 連線 / 可用性
```

提供 `MockLLMAdapter`（離線規則式）與 `OllamaLLMAdapter`（本地大模型，支援 qwen3-coder / deepseek-r1 等）。

### 1. 安裝 Ollama 並 pull 模型

```bash
# 安裝：https://ollama.com/download
ollama serve                 # 啟動服務（安裝後通常已在背景執行）
ollama pull qwen3            # 下載模型（擇一）
ollama pull qwen3-coder:30b
ollama pull deepseek-r1
curl http://localhost:11434/api/tags   # 確認可連線與已安裝模型
```

### 2. 設定 config/models.json

由 [apps/api/config/models.json](apps/api/config/models.json) 驅動（新格式）：

```json
{
  "defaultProvider": "ollama",
  "providers": {
    "ollama": {
      "baseUrl": "http://localhost:11434",
      "model": "qwen-fast",
      "temperature": 0.3,
      "timeoutSeconds": 180,
      "maxRetries": 3,
      "options": { "num_ctx": 8192 },
      "presets": {
        "qwen": "qwen3-coder:30b",
        "qwen-fast": "qwen3:latest",
        "deepseek": "deepseek-r1"
      }
    },
    "mock": { "enabled": true }
  }
}
```

設定說明：

- `defaultProvider`：`ollama` 或 `mock`（切換 mock / ollama 只改這一個值）。
- `providers.ollama.baseUrl`：Ollama 服務位址。
- `providers.ollama.model`：實際模型名（如 `qwen3:latest`、`deepseek-r1`），也可填 `presets` 的鍵（如 `qwen-fast`）。
- `temperature` / `timeoutSeconds` / `options`：生成參數（`options` 直接傳給 Ollama，如 `num_ctx`）。
- `maxRetries`：JSON 解析失敗時的重試次數。

### 3. 切換 mock / ollama

- 用 Ollama：`defaultProvider` 設為 `ollama`（預設）。
- 離線測試：`defaultProvider` 設為 `mock`，或在 `apps/api/.env` 設 `FORCE_MOCK=true`（會一併讓生圖 / TTS 走 mock）。

### LLM 行為

- 所有 JSON 任務都用 `format=json` 強制模型輸出 JSON。
- 解析失敗會自動重試，並送出「修復」prompt 請模型修正為合法 JSON（最多 `maxRetries` 次）。
- 重試 / 修復仍失敗時，會自動**回退到 Mock adapter** 讓 pipeline 不中斷（會在 log 記錄警告）。
- 相容推理型模型：自動移除 `<think>...</think>` 區塊與 markdown code fence。
- prompt 模板為 markdown 檔，放在 [apps/api/config/prompts/](apps/api/config/prompts/)：`character_extract.md`、`world_extract.md`、`storyboard.md`、`image_prompt.md`、`chapter_split.md`、`scene_split.md`（拆章 / 拆場景目前為規則式，模板供未來改用 LLM）。可直接編輯，找不到檔案時退回程式內建模板。

### 測試 LLM

```powershell
cd apps/api
.\.venv\Scripts\python.exe scripts\test_llm.py
```

會檢查：Ollama 連線（列出已安裝模型）、章節拆分、分鏡 JSON、角色與世界觀生成。

## LLM 輸出穩定化（落盤 / logs / 重跑）

### 產出落盤

每次跑完相關階段，LLM 產出會落盤到 `apps/api/data/projects/{projectId}/analysis/`：

- `chapters.json`、`scenes.json`、`characters.json`、`world.json`、`storyboard.json`

這些檔反映資料庫中「經過 schema 驗證後」的最終結果，可直接檢視或給其他工具使用。

### Schema 驗證與缺欄處理

每筆 LLM 產出都會做輕量 schema 驗證：

- 缺欄位或空值 → 自動補預設值。
- 缺「必填」欄位（角色 / 世界觀的 `name`、分鏡的 `image_prompt` / `narration_text`）→ 在 `data/logs/{projectId}.log` 記一筆 warning。
- 任何單筆資料有問題都不會中斷整條 pipeline。

### LLM 呼叫記錄

每次送給 Ollama 的呼叫都會完整落盤到 `apps/api/data/logs/{projectId}/llm/{時間}_{序號}_{task}.json`，內容包含：

```json
{ "task": "...", "adapter": "ollama", "ok": true, "error": "",
  "system": "...", "prompt": "...", "raw_responses": ["..."], "parsed": { } }
```

排查 JSON 格式錯誤時：看 `ok`/`error` 與 `raw_responses`（模型原始輸出），對照 `parsed`（解析結果）。

### 一鍵重跑（不需整條 pipeline）

用腳本重跑單一階段：

```powershell
cd apps/api
.\.venv\Scripts\python.exe scripts\rerun.py <projectId> <stage>
```

常用：

```powershell
.\.venv\Scripts\python.exe scripts\rerun.py 1 extract_characters     # 只重跑角色
.\.venv\Scripts\python.exe scripts\rerun.py 1 generate_storyboard    # 只重跑分鏡
.\.venv\Scripts\python.exe scripts\rerun.py 1 refine_image_prompts   # 只重跑生圖提示詞
```

也可用 API（背景執行）：

```bash
POST /api/projects/{id}/pipeline/run/{stage}
# stage：parse_chapters | parse_scenes | extract_characters | extract_world |
#        generate_storyboard | refine_image_prompts | generate_images |
#        generate_audio | compose_video
```

> `refine_image_prompts` 會用 LLM 重新精修每個分鏡的英文生圖提示詞，但不重跑 storyboard。

## 啟用本地生圖（ComfyUI）

生圖由 [apps/api/config/tools.json](apps/api/config/tools.json) 的 `image` 區塊驅動，採 `defaultProvider` + `providers` 格式：

```json
{
  "image": {
    "defaultProvider": "comfyui",
    "providers": {
      "comfyui": {
        "baseUrl": "http://127.0.0.1:8188",
        "workflowPath": "config/comfyui/workflows/text2image_api.json",
        "checkpoint": "v1-5-pruned-emaonly.safetensors",
        "width": 1280,
        "height": 720,
        "steps": 25,
        "cfg": 7,
        "sampler": "euler",
        "scheduler": "normal",
        "negativePrompt": "lowres, bad anatomy, bad hands, watermark, text, blurry",
        "timeoutSeconds": 300,
        "pollIntervalSeconds": 1.0
      },
      "mock": { "enabled": true }
    }
  }
}
```

設定說明：

- `defaultProvider`：`comfyui`（本地 ComfyUI）或 `mock`（直接用 placeholder）。
- `baseUrl`：ComfyUI 服務位址，預設 `http://127.0.0.1:8188`。
- `workflowPath`：ComfyUI API 格式 workflow JSON 範本（相對於 `apps/api`）。預設用內建範本 [config/comfyui/workflows/text2image_api.json](apps/api/config/comfyui/workflows/text2image_api.json)。設 `null` 則改用程式內建 workflow。
- `checkpoint`：模型檔名（需存在於 ComfyUI 的 `models/checkpoints/`）。
- `width` / `height`：輸出尺寸（16:9，預設 1280x720）。
- `steps` / `cfg` / `sampler` / `scheduler` / `negativePrompt`：生圖參數。

> 相容性：舊格式 `image.provider` + `image.comfyui` 與舊鍵名 `samplerName` 仍可讀取。

### Workflow 範本與佔位符

範本本身是**合法 JSON**，佔位符以字串 sentinel 表示，載入後依型別注入：

- 字串：`%positive%`、`%negative%`、`%sampler%`、`%scheduler%`、`%checkpoint%`
- 數值：`%seed%`、`%steps%`、`%cfg%`、`%width%`、`%height%`

要使用自訂 workflow：在 ComfyUI 開啟「Settings → Enable Dev mode」後用「Save (API Format)」匯出，再把要動態替換的欄位改成上述佔位符即可。

### 啟動 ComfyUI 並確認連線

```bash
# 1. 安裝 ComfyUI：https://github.com/comfyanonymous/ComfyUI
# 2. 放入一個 checkpoint 到 ComfyUI/models/checkpoints/
# 3. 啟動（預設埠 8188）
python main.py
# 4. 確認可連線
curl http://127.0.0.1:8188/system_stats
```

或用內建測試指令（於 `apps/api`）：

```powershell
.\.venv\Scripts\python.exe scripts\test_comfyui.py               # 檢查設定 / workflow / 連線
.\.venv\Scripts\python.exe scripts\test_generate_one_image.py    # 產生單張圖片
.\.venv\Scripts\python.exe scripts\test_generate_chapter_images.py  # 批次（整章）生圖
```

### 切換 mock / comfyui

- 用 ComfyUI：`image.defaultProvider` 設為 `comfyui`。
- 純 placeholder：設為 `mock`，或在 `apps/api/.env` 設 `FORCE_MOCK=true`（會一併讓 LLM / TTS 走 mock）。

### 生圖行為與錯誤處理

- 每個 shot 生成一張 16:9 圖片，輸出到 `apps/api/data/images/{projectId}/{chapterId}/{shotId}.png`。
- 每張圖帶 `positivePrompt` / `negativePrompt` / `seed` / `width` / `height`。
- 流程：讀 workflow → 注入參數 → POST `/prompt` → 輪詢 `/history/{prompt_id}` → 從 `/view` 下載 → 存檔。
- **ComfyUI 未啟動 / workflow 不存在 / 單張生圖失敗** → 自動回退 Pillow placeholder（asset meta 標記 `fallback` 與 `reason`），**單張失敗不會中斷整章影片**。
- 生圖記錄寫到 `apps/api/data/logs/{projectId}/image_generation.log`（每張圖的 prompt、seed、輸出路徑、成功 / 回退原因）。

## 本地配音（TTS）

把每個 shot 的 narration 轉成本地 wav。**全程本地、不使用任何雲端 / Edge TTS / ElevenLabs**。第一版只做旁白（不做多角色對話）。

配音由 [apps/api/config/tools.json](apps/api/config/tools.json) 的 `tts` 區塊驅動，採 `defaultProvider` + `providers` 格式（預設已切到 **CosyVoice**，未啟動會自動 fallback mock）：

```json
{
  "tts": {
    "defaultProvider": "cosyvoice",
    "providers": {
      "mock":       { "enabled": true,  "defaultDurationSeconds": 5 },
      "cosyvoice":  { "enabled": true,  "baseUrl": "http://127.0.0.1:50000", "defaultVoiceId": "narrator",
                      "language": "zh", "speed": 1.0, "sampleRate": 22050, "fallbackProvider": "mock" },
      "gpt_sovits": { "enabled": false, "baseUrl": "http://127.0.0.1:9880",  "defaultVoiceId": "narrator", "fallbackProvider": "mock" },
      "chattts":    { "enabled": false, "baseUrl": "http://127.0.0.1:9966",  "defaultVoiceId": "narrator", "fallbackProvider": "mock" }
    }
  }
}
```

### TTS Adapter 介面

[apps/api/app/adapters/tts/base.py](apps/api/app/adapters/tts/base.py)：

```python
health_check() -> bool
synthesize(text, voice_id, out_path) -> AudioResult
synthesize_batch(reqs, project_id) -> list[AudioResult]   # 逐段容錯 + 記錄
get_audio_duration(audio_path) -> float                    # ffprobe 量測
```

四種 adapter：

- `mock`（已完整實作）：FFmpeg 產生對應時長靜音 wav；空白旁白用 `defaultDurationSeconds`。
- `cosyvoice`（**已實作真實本地生音**）：清理文字 → 長旁白切段 → 逐段呼叫 CosyVoice → 合併 wav；失敗自動 fallback mock。
- `gpt_sovits`（stub，可擴充）：已建好 class / 設定 / `health_check`；`synthesize` 待實作。
- `chattts`（stub）：同上。

> **架構保證**：pipeline 主流程只透過 `TTSAdapter` 介面呼叫，**不直接依賴 CosyVoice / GPT-SoVITS**。切換 provider 只改 `config/tools.json` 的 `defaultProvider`，不需動 pipeline。

### CosyVoice 真實本地生音

- API 呼叫**只集中在** [apps/api/app/adapters/tts/providers/cosyvoice_client.py](apps/api/app/adapters/tts/providers/cosyvoice_client.py)。不同版本的 CosyVoice API 端點 / 請求格式不同時，**只改這個檔**（`ENDPOINT` / `_build_request` / `_extract_audio`），其他檔案不動。
- 預設假設 `POST {baseUrl}/inference_sft`（form: `tts_text` / `spk_id` / `speed`），回傳音訊 bytes（wav 或 raw PCM），再用 ffmpeg 統一轉成 `pcm_s16le` wav。
- **文字清理**（[text_normalize.py](apps/api/app/adapters/tts/text_normalize.py)）：移除 Markdown / HTML、收斂多餘空白與重複標點、夾在中文間的半形標點轉全形、空白文字 fallback 靜音。
- **長旁白切段**：narration 超過 120 字時依標點自動切段，逐段生成後合併成同一個 shot wav；`audio_manifest` 仍記為同一個 shot（`splitCount` 記錄段數）。
- **輸出格式**：統一 wav（mono、`sampleRate` 預設 22050），Video Composer 可直接讀取。

啟用真實 CosyVoice：

```bash
# 1. 安裝並啟動本地 CosyVoice 服務（預設埠 50000）
# 2. tools.json 的 tts.defaultProvider 已是 cosyvoice，確認 baseUrl 正確
# 3. 確認連線
.\.venv\Scripts\python.exe scripts\test_cosyvoice_health.py
```

### 切換 provider

- 用 mock：`tts.defaultProvider` 設 `mock`（或 `.env` 設 `FORCE_MOCK=true`）。
- 用 **CosyVoice**：`defaultProvider` 設 `cosyvoice`（預設），啟動服務即可；未啟動則每段 fallback mock。
- 接 **GPT-SoVITS**：`defaultProvider` 設 `gpt_sovits`，填 `referenceAudio` / `promptText`，並實作 `GptSoVitsAdapter.synthesize`（可參考 CosyVoice 的 client 架構）。
- 接 **ChatTTS**：`defaultProvider` 設 `chattts` 並實作 `synthesize`。

### 錯誤處理與 fallback

任一情況（CosyVoice 未啟動 / 連線失敗 / 回傳非音訊 / wav 損壞 / 文字為空 / 單段失敗）都會：記錄 log → `audio_manifest` 標 `status=fallback`、`isFallback=true` → 用 `fallbackProvider`（mock）產生靜音 wav → **不中斷 pipeline**。

### 輸出位置

- 音訊：`apps/api/data/voices/{projectId}/{chapterId}/{shotId}.wav`
- 音訊清單：`apps/api/data/projects/{projectId}/assets/audio_manifest.json`（每段含 `provider` / `fallbackProvider` / `isFallback` / `textLength` / `splitCount` / `sampleRate` / `duration` / `status` / `error` / `narration` / `voiceId` / `audioPath`）
- 配音記錄：`apps/api/data/logs/{projectId}/tts_generation.log`（provider / fallbackProvider / shotId / textLength / splitCount / outputPath / duration / status / error）
- 字幕（.srt）：`apps/api/data/subtitles/{projectId}/{chapterId}.srt`（每個 shot 一段，時間軸 = 鏡頭起訖，過長自動斷行）

### 測試指令（於 `apps/api`）

```powershell
.\.venv\Scripts\python.exe scripts\test_tts_mock.py               # mock 產生 wav
.\.venv\Scripts\python.exe scripts\test_generate_chapter_audio.py # 批次配音 + manifest + log
.\.venv\Scripts\python.exe scripts\test_video_with_audio.py       # Composer 讀 wav 長度 + 字幕
.\.venv\Scripts\python.exe scripts\test_cosyvoice_health.py       # CosyVoice 連線檢查
.\.venv\Scripts\python.exe scripts\test_cosyvoice_one_audio.py    # 單段生音（離線 fallback）
.\.venv\Scripts\python.exe scripts\test_tts_provider_switch.py    # provider 切換 / 介面一致
.\.venv\Scripts\python.exe scripts\test_tts_fallback.py           # 失敗 / 空白 / 長文切段
.\.venv\Scripts\python.exe scripts\test_pipeline_real_tts.py      # 真實 TTS adapter 跑完整 pipeline
.\.venv\Scripts\python.exe scripts\test_pipeline.py               # 完整 mock pipeline（仍 25/25）
```

## 旁白 / 字幕 / 音訊品質優化（第 9.6 段）

在不更動 pipeline 主流程下，配音前後加入三道品質處理，全部可在 `apps/api/config/tools.json` 調整且失敗時安全降級。

### 1) Narration Normalizer（`app/adapters/tts/narration.py`）

送入 TTS / 字幕前正規化旁白：移除 Markdown、收斂多餘空白、統一中文標點、移除重複標點、空白旁白安全 fallback（改用靜音）、長句自動切段（> 120 字依標點切段）。回傳結構化 `NarrationResult`（`original` / `final` / `normalized` / `warnings`）。

### 2) Subtitle Formatter（`app/adapters/video/subtitle_format.py`）

字幕排版規則（`config/tools.json` 的 `subtitle`）：

- 每行最多 `maxCharsPerLine`（預設 22）字。
- 每段最多 `maxLines`（預設 2）行，超出截斷並加省略號。
- 避免標點出現在行首（下一行若以標點開頭會向左退一字）。
- 時間軸對齊各 shot 的音訊長度（含 padding 後）。

`.srt` 字幕改用此 formatter 產生。

### 3) Audio Quality Processor（`app/adapters/audio/quality.py`）

用 FFmpeg 對每段 wav 做：

- **Loudness normalization**（`loudnorm`，target LUFS 預設 `-16`）。
- **尾端 silence padding**（`apad`，預設 `0.3` 秒）。
- 處理失敗 → **保留原始 wav**、記 warning，不中斷 pipeline。

`config/tools.json` 的 `audio` 區塊：

```json
"audio": { "enabled": true, "loudnessNormalization": true, "targetLUFS": -16, "silencePaddingSeconds": 0.3 }
```

### 4) BGM Adapter（預留，第一版不啟用）

- `app/adapters/bgm/`：`BGMAdapter`（介面）/ `MockBGMAdapter`（回 None）/ `LocalBGMAdapter`（stub）。
- Video Composer（FFmpeg / MoviePy）`compose()` 已預留 `bgm_path` / `bgm_volume` / `ducking_enabled` 參數；`config/tools.json` 的 `bgm` 區塊預設 `enabled=false`，pipeline 不傳入故不啟用。

### Manifest 擴充與 Logs

`audio_manifest.json` 每段新增：`originalNarration` / `finalNarration` / `normalized` / `loudnessNormalized` / `silencePaddingSeconds` / `subtitleLines` / `warnings`。

音訊品質記錄：`apps/api/data/logs/{projectId}/audio_quality.log`。

### 測試指令（於 `apps/api`）

```powershell
.\.venv\Scripts\python.exe scripts\test_narration_normalizer.py   # 旁白正規化
.\.venv\Scripts\python.exe scripts\test_subtitle_formatter.py     # 字幕排版（22字/2行/標點不置首）
.\.venv\Scripts\python.exe scripts\test_audio_loudness.py         # loudnorm + padding / 安全 fallback
.\.venv\Scripts\python.exe scripts\test_video_audio_quality.py    # 影片總長對齊處理後音訊 + 字幕
.\.venv\Scripts\python.exe scripts\test_pipeline.py               # 完整 mock pipeline（仍 25/25）
```

## 影片合成（Video Composer）

由 `apps/api/.env` 的 `VIDEO_ADAPTER` 切換：`ffmpeg`（預設）/ `moviepy`（需 requirements-optional.txt）。

每個鏡頭的合成規則：

- 一張圖片 + 一段旁白音訊。
- 畫面長度依 **TTS 產生的 wav 實際長度**（以 `ffprobe` 量測）決定；wav 不存在會自動呼叫 MockTTS 產生靜音、wav 損壞（讀不到長度）也會回退靜音，**單章不會因此失敗**。
- **Ken Burns**：背景緩慢推近 / 拉遠（鏡頭交替），用 `zoompan` 實作。
- **燒錄字幕**：以 Pillow 產生透明字幕疊圖（CJK 字型、底部置中半透明框、自動換行最多 3 行），用 `overlay` 疊在背景上，字幕固定不隨 Ken Burns 移動。
- **外掛字幕（.srt）**：每章另輸出 `apps/api/data/subtitles/{projectId}/{chapterId}.srt`，時間軸依鏡頭起訖、過長自動斷行。

輸出（皆位於 `apps/api/data/videos/{projectId}/`）：

- 逐章合成 `chapter_001.mp4`、`chapter_002.mp4`…（每章一筆 `label=chapter_N` 的 Video 紀錄）。
- 最後合併所有章節為 `full.mp4`（`label=final`）；`GET /api/projects/{id}/video` 預設回傳此檔。

FFmpeg adapter（[apps/api/app/adapters/video/ffmpeg_adapter.py](apps/api/app/adapters/video/ffmpeg_adapter.py)）提供：

```python
compose(shots, out_path, width, height, fps) -> VideoResult   # 單章：逐鏡頭段落再串接
concat_videos(video_paths, out_path) -> VideoResult           # 合併多章為完整影片
```

> 需要 `ffmpeg` 與 `ffprobe` 在 PATH 中（可用 `apps/api/.env` 的 `FFMPEG_BIN` / `FFPROBE_BIN` 覆寫）。

## 一鍵測試完整 MVP

在還沒接入真實 Ollama / ComfyUI / TTS 前，可用純 mock 跑完整條 pipeline 驗證穩定性：

```powershell
cd apps/api
.\.venv\Scripts\python.exe scripts\test_pipeline.py
```

此腳本會（使用獨立的 `data/test_run/` 測試資料夾與資料庫，不影響正式資料）：

1. 建立專案、寫入範例小說
2. 依序執行：拆章 → 拆場景 → 角色 / 世界觀 → 分鏡 → 圖片 → 旁白 → 逐章影片 → 合併完整影片
3. 檢查每個階段 Job 狀態、資料筆數、影片檔案是否存在且非空
4. 容錯測試：刪除某鏡頭的圖片與音訊後重跑合成，確認會自動補 placeholder / 靜音並仍成功產出影片

全部通過時結束碼為 0，並印出影片輸出位置；有失敗會列出 `FAIL` 項目與結束碼非 0。

> 此測試以 `FORCE_MOCK=1` 強制 LLM / 生圖 / TTS 走 mock，但影片仍使用真實的 FFmpeg composer。

## 專案狀態與排錯

### 狀態欄位

- 專案（`project.status`）：`pending`（待處理）/ `processing`（處理中）/ `completed`（完成）/ `failed`（失敗）。
- 各階段（`job.status`）：`pending` / `running` / `done` / `failed`，失敗時 `job.error` 會帶錯誤摘要。

### 記錄檔

每個專案一份記錄檔：`apps/api/data/logs/{projectId}.log`，記錄每個階段的開始 / 完成 / 失敗原因。排查問題時先看這個檔。

### 影片輸出位置

`apps/api/data/videos/{projectId}/`：逐章 `chapter_001.mp4`、`chapter_002.mp4`…，以及合併後的 `full.mp4`。

### 容錯行為

- 圖片檔不存在 → 自動產生 placeholder 圖。
- 音訊檔不存在 → 自動產生對應時長的靜音。
- 字幕過長 → 自動換行（最多 3 行，超出截斷）。
- 單章影片合成失敗 → 記錄該章為 `failed` 並繼續其他章，不讓整個專案崩潰；至少一章成功就會合併出 `full.mp4`。
- FFmpeg 執行失敗 → 拋出含指令與錯誤輸出尾段的明確訊息，並寫入記錄檔。

### 常見問題（FAQ）

- **`ffmpeg/ffprobe 不是內部或外部命令`**：未安裝或不在 PATH。安裝 FFmpeg 並確認 `ffmpeg -version`、`ffprobe -version` 可執行，或在 `.env` 設定 `FFMPEG_BIN` / `FFPROBE_BIN` 絕對路徑。
- **`no such column: ...`**：資料庫為舊版結構。本專案啟動時會自動補上新欄位；若仍異常，停掉伺服器後刪除 `apps/api/data/novel2video.sqlite3` 重建。
- **`database is locked` / 無法刪除 sqlite**：有伺服器正佔用資料庫。先停掉 `uvicorn` 再操作。
- **Ollama / ComfyUI 未啟動**：生圖會自動回退 placeholder；若要完全離線測試，設 `.env` 的 `FORCE_MOCK=true` 或直接跑 `scripts/test_pipeline.py`。
- **主控台中文亂碼**：Windows 主控台編碼問題，記錄檔（UTF-8）內容正常；可執行 `chcp 65001` 切換主控台為 UTF-8。

## 進度

詳見 [TODO.md](TODO.md)。

<!-- MODULE-STATUS:START -->
- [x] Monorepo 結構與根目錄檔案
- [x] 後端核心（FastAPI / config / SQLite / models / schemas）
- [x] Adapter 抽象介面與 mock 實作（LLM / Image / TTS / Video，已實測產出 MP4）
- [x] 拆章/拆場景 parser 與 pipeline orchestrator（8 階段、jobs 進度、背景執行）
- [x] API 路由（專案 / 上傳 / pipeline / 資產，已用 TestClient 端到端驗證）
- [x] 前端 Web UI（專案列表 / 上傳 / 進度輪詢 / 結果預覽，build 通過）
- [x] 端到端 mock pipeline 產出 MP4（live 伺服器實跑，ffprobe 驗證 h264+aac）
- [x] Ollama LLM adapter（可切換介面 generate_text/generate_json/health_check、models.json providers 格式、JSON mode、重試+修復、失敗回退 mock、md prompt 模板，已對接 qwen3 實測）
- [x] ComfyUI 生圖 adapter（tools.json 設定、workflow 送出 / 狀態輪詢 / 圖片下載、不可用時回退 placeholder）
- [x] TTS adapter 介面 + Mock 實作（synthesize(text, voiceId, outputPath)）；GPT-SoVITS / CosyVoice 保留 stub 與設定
- [x] Video Composer（Ken Burns + 字幕 + 依音訊長度；逐章 chapter_NNN.mp4 + 合併 full.mp4，輸出至 data/videos/{projectId}/）
- [x] MVP 穩定化：專案狀態（pending/processing/completed/failed）、per-project logs、容錯（缺圖補 placeholder / 缺音補靜音 / 單章失敗不崩潰）、一鍵測試 scripts/test_pipeline.py
- [x] LLM 輸出穩定化：產出落盤 analysis/*.json、schema 驗證（缺欄補預設+warning）、LLM 呼叫記錄（prompt/raw/parsed）、一鍵重跑 scripts/rerun.py（含 refine_image_prompts）
- [x] 真實本地 TTS（CosyVoiceAdapter）：client 隔離、文字正規化、長文切段合併、失敗回退 mock、manifest 擴充、五支測試
- [x] 環境檢查 scripts/check_environment.py（Node/npm/Python/FFmpeg/Ollama + ComfyUI/CosyVoice installPath 與 API）
- [x] 旁白/字幕/音訊品質優化（第 9.6 段）：Narration Normalizer、Subtitle Formatter（22字/2行/標點不置首）、Audio Quality Processor（loudnorm + silence padding，失敗保留原檔）、BGM adapter 預留、manifest 擴充、audio_quality.log、四支測試
<!-- MODULE-STATUS:END -->
