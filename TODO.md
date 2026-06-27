# TODO

## 第一階段 MVP

### 已完成
- [x] 建立 monorepo 結構（apps/api、apps/web）
- [x] 後端核心：FastAPI app、config、SQLite、SQLAlchemy models、Pydantic schemas
- [x] Adapter 抽象介面：LLM / Image / TTS / Video（base + factory）
- [x] Mock 實作：MockLLM、MockImage（Pillow 佔位圖）、MockTTS（靜音音訊）、FFmpeg 影片合成
- [x] 拆章 / 拆場景 parser（規則式）
- [x] Pipeline orchestrator + jobs 進度追蹤 + 背景任務
- [x] API 路由：projects、novels（上傳）、pipeline、assets（檔案串流）
- [x] 前端：專案列表、上傳、pipeline 進度輪詢、結果預覽
- [x] 端到端整合：live 伺服器用範例小說跑完整 mock pipeline，產出並驗證 MP4

> MVP 已完成，整條 mock pipeline 可在 Windows 本地端到端跑通。

## 第二階段（之後）

### 真實 adapter
- [x] OllamaLLMAdapter：接 Qwen / DeepSeek，config/models.json 設定、JSON mode、重試+修復、prompt 模板
- [x] ComfyUIAdapter：接本地 ComfyUI `/prompt` API + workflow JSON（含狀態輪詢、圖片下載、placeholder 回退）
- [x] TTS 抽象介面 synthesize(text, voiceId, outputPath) + MockTTSAdapter（輸出 data/voices/{projectId}/{shotId}.wav）
- [ ] GPTSoVITSAdapter：實作 synthesize（設定格式已備：baseUrl/referenceAudio/promptText/language）
- [ ] CosyVoiceAdapter：實作 synthesize（設定格式已備：baseUrl/language）
- [ ] voice_id -> 音色對應表（多角色不同聲音）
- [ ] MoviePyVideoAdapter：轉場、Ken Burns 運鏡、字幕樣式

### 強化
- [ ] 角色一致性（角色參考圖 / LoRA 綁定）
- [ ] 背景音樂與音效
- [ ] 背景任務改用 Celery / RQ
- [ ] 多場景批次與重試機制
- [ ] 使用者編輯分鏡 / 提示詞後重新生成
