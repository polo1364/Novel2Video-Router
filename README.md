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

## 進度

詳見 [TODO.md](TODO.md)。

<!-- MODULE-STATUS:START -->
- [x] Monorepo 結構與根目錄檔案
- [ ] 後端核心（FastAPI / config / SQLite / models / schemas）
- [ ] Adapter 抽象介面與 mock 實作
- [ ] 拆章/拆場景 parser 與 pipeline orchestrator
- [ ] API 路由（專案 / 上傳 / pipeline / 資產）
- [ ] 前端 Web UI
- [ ] 端到端 mock pipeline 產出 MP4
<!-- MODULE-STATUS:END -->
