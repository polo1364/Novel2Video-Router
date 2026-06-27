# Novel2Video Studio

完全本地執行、由開源工具組成的小說轉影片系統。上傳小說 TXT / Markdown 後，自動拆章、拆場景、建立角色與世界觀、生成分鏡、生圖、配音，最後用 FFmpeg 合成 MP4。

> 第一階段 (MVP)：以 mock adapter 串通整條 pipeline，全程本地、零雲端 API。真實的 Ollama / ComfyUI / GPT-SoVITS 只預留 adapter 介面，尚未接上。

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
- 本地 LLM：Ollama（預留 Qwen / DeepSeek，MVP 用 mock）
- 生圖：ComfyUI（預留，MVP 用 mock 佔位圖）
- 配音：GPT-SoVITS / CosyVoice（預留，MVP 用 mock 靜音音訊）
- 影片合成：FFmpeg（預設）/ MoviePy（可選）

## 設計原則

1. 一切本地、零雲端 API。
2. 所有外部能力（LLM、生圖、TTS、影片）都走抽象 adapter，靠設定切換 mock / 真實實作。
3. pipeline 階段化、可單獨重跑、進度可在 Web UI 觀察。

## 系統需求

- Python 3.11+（已在 3.14 測試）
- Node.js 18+
- FFmpeg（需在 PATH 中，影片合成必需）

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
- `GET /api/projects/{id}/video`、`GET /api/videos/{id}/file` - 合成影片

pipeline 階段：`parse_chapters` -> `parse_scenes` -> `extract_characters` -> `extract_world` -> `generate_storyboard` -> `generate_images` -> `generate_audio` -> `compose_video`

## Adapter 切換

- LLM：由 `apps/api/config/models.json` 設定（見「啟用本地 LLM」）。
- 生圖：由 `apps/api/config/tools.json` 的 `image` 設定（見「啟用本地生圖」）。
- 配音：由 `apps/api/config/tools.json` 的 `tts` 設定（見「本地配音」）。
- 影片透過 `apps/api/.env` 的 `VIDEO_ADAPTER` 切換：`ffmpeg`（預設）/ `moviepy`（需 requirements-optional.txt）。

新增真實實作時，只要在對應 `apps/api/app/adapters/<type>/` 新增類別並在 `factory.py` 註冊即可，pipeline 與 API 不需更動。

## 啟用本地 LLM（Ollama）

LLM 由 [apps/api/config/models.json](apps/api/config/models.json) 驅動：

```json
{
  "provider": "ollama",
  "baseUrl": "http://localhost:11434",
  "modelName": "qwen3-coder",
  "temperature": 0.3,
  "timeoutSeconds": 120,
  "maxRetries": 3,
  "options": { "num_ctx": 8192 },
  "presets": { "qwen": "qwen3-coder", "deepseek": "deepseek-r1" }
}
```

設定說明：

- `provider`：`mock`（離線規則式，預設）或 `ollama`（本地大模型）。
- `baseUrl`：Ollama 服務位址，預設 `http://localhost:11434`。
- `modelName`：實際模型名（如 `qwen3-coder`、`deepseek-r1`、`qwen3:latest`），也可填 `presets` 的鍵。
- `temperature` / `timeoutSeconds` / `options`：生成參數（`options` 直接傳給 Ollama，如 `num_ctx`）。
- `maxRetries`：JSON 解析失敗時的重試次數。

啟動 Ollama：

```bash
# 1. 安裝 Ollama：https://ollama.com/download
# 2. 下載模型（擇一）
ollama pull qwen3-coder
ollama pull deepseek-r1
# 3. 啟動服務（安裝後通常已在背景執行；手動啟動可用）
ollama serve
# 4. 確認可連線
curl http://localhost:11434/api/tags
```

接著把 `config/models.json` 的 `provider` 改成 `ollama`、`modelName` 填上你下載的模型，重啟後端即可。LLM 行為：

- 所有任務都用 `format=json` 強制模型輸出 JSON。
- 解析失敗會自動重試，並送出「修復」prompt 請模型把輸出修正為合法 JSON（最多 `maxRetries` 次）。
- 相容推理型模型：會自動移除 `<think>...</think>` 區塊與 markdown code fence。
- prompt 模板集中在 [apps/api/app/adapters/llm/prompts.py](apps/api/app/adapters/llm/prompts.py)。
- 將 `provider` 改回 `mock` 即可離線測試，不需 Ollama。

## 啟用本地生圖（ComfyUI）

生圖由 [apps/api/config/tools.json](apps/api/config/tools.json) 驅動：

```json
{
  "image": {
    "provider": "comfyui",
    "comfyui": {
      "baseUrl": "http://localhost:8188",
      "checkpoint": "v1-5-pruned-emaonly.safetensors",
      "steps": 20,
      "cfg": 7.0,
      "samplerName": "euler",
      "scheduler": "normal",
      "negativePrompt": "lowres, bad anatomy, watermark, text, blurry",
      "timeoutSeconds": 300,
      "pollIntervalSeconds": 1.0,
      "workflowPath": null
    }
  }
}
```

設定說明：

- `provider`：`comfyui`（本地 ComfyUI）或 `mock`（直接用 placeholder）。
- `baseUrl`：ComfyUI 服務位址，預設 `http://localhost:8188`。
- `checkpoint`：要使用的模型檔名（需存在於 ComfyUI 的 `models/checkpoints/`）。
- `steps` / `cfg` / `samplerName` / `scheduler` / `negativePrompt`：生圖參數。
- `workflowPath`：可選。指向自訂的 ComfyUI API 格式 workflow JSON；範本內可用佔位符
  `%positive%`、`%negative%`、`%width%`、`%height%`、`%seed%`、`%checkpoint%`。留 `null` 則使用內建 workflow。

啟動 ComfyUI：

```bash
# 1. 安裝 ComfyUI：https://github.com/comfyanonymous/ComfyUI
# 2. 放入一個 checkpoint 到 ComfyUI/models/checkpoints/
# 3. 啟動（預設埠 8188）
python main.py
# 4. 確認可連線
curl http://localhost:8188/system_stats
```

生圖行為：

- 每個 shot 生成一張 16:9 圖片（尺寸取自 `.env` 的 `VIDEO_WIDTH` x `VIDEO_HEIGHT`，預設 1280x720）。
- 圖片存到 `apps/api/data/images/{projectId}/{shotId}.png`。
- 流程：送出 workflow 到 `/prompt` → 輪詢 `/history/{prompt_id}` 查狀態 → 從 `/view` 下載圖片。
- **若 ComfyUI 不可用**（連線失敗、模型缺失、逾時），自動回退到 Pillow placeholder 圖，pipeline 不中斷（asset meta 會標記 `fallback`）。

## 本地配音（TTS）

配音由 [apps/api/config/tools.json](apps/api/config/tools.json) 的 `tts` 區塊驅動：

```json
{
  "tts": {
    "provider": "mock",
    "voiceId": "default",
    "gptSovits": {
      "baseUrl": "http://localhost:9880",
      "referenceAudio": "",
      "promptText": "",
      "language": "zh"
    },
    "cosyvoice": {
      "baseUrl": "http://localhost:50000",
      "language": "zh"
    }
  }
}
```

抽象介面（[apps/api/app/adapters/tts/base.py](apps/api/app/adapters/tts/base.py)）：

```python
synthesize(text: str, voice_id: str, out_path: Path) -> AudioResult
```

三種 adapter：

- `mock`（已實作）：用 FFmpeg 產生對應時長的靜音 wav 佔位，不需任何模型。
- `gpt_sovits`（stub，第二階段）：預留 `baseUrl` / `referenceAudio` / `promptText` / `language` 設定。
- `cosyvoice`（stub，第二階段）：預留 `baseUrl` / `language` 設定。

行為：

- 每個 shot 產生一段旁白，存到 `apps/api/data/voices/{projectId}/{shotId}.wav`。
- `provider` 設為 `mock` 即可離線測試；之後接上真實引擎只要實作對應 adapter 的 `synthesize`。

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
- [x] Ollama LLM adapter（models.json 設定、JSON mode、重試+修復、prompt 模板，已對接 qwen3 實測）
- [x] ComfyUI 生圖 adapter（tools.json 設定、workflow 送出 / 狀態輪詢 / 圖片下載、不可用時回退 placeholder）
- [x] TTS adapter 介面 + Mock 實作（synthesize(text, voiceId, outputPath)）；GPT-SoVITS / CosyVoice 保留 stub 與設定
<!-- MODULE-STATUS:END -->
