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

所有外部能力都走抽象 adapter，透過 `apps/api/.env` 切換（預設全 mock）：

- `LLM_ADAPTER`：`mock`（規則啟發式）/ `ollama`（stub，第二階段）
- `IMAGE_ADAPTER`：`mock`（Pillow 佔位圖）/ `comfyui`（stub）
- `TTS_ADAPTER`：`mock`（FFmpeg 靜音）/ `gpt_sovits` / `cosyvoice`（stub）
- `VIDEO_ADAPTER`：`ffmpeg`（預設，subprocess）/ `moviepy`（需 requirements-optional.txt）

新增真實實作時，只要在對應 `apps/api/app/adapters/<type>/` 新增類別並在 `factory.py` 註冊即可，pipeline 與 API 不需更動。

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
<!-- MODULE-STATUS:END -->
