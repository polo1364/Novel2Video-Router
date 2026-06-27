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

### MVP 穩定化（已完成）
- [x] 專案狀態統一為 pending / processing / completed / failed
- [x] 每個專案記錄檔 data/logs/{projectId}.log（記錄各階段開始 / 完成 / 失敗）
- [x] 容錯：缺圖自動補 placeholder、缺音自動補靜音、字幕過長自動換行
- [x] 容錯：單章影片合成失敗不讓整個專案崩潰，至少一章成功即合併完整片
- [x] FFmpeg 失敗時輸出含指令與錯誤尾段的明確訊息
- [x] force_mock 模式（離線純 mock 測試）
- [x] 一鍵測試 scripts/test_pipeline.py（獨立測試 DB，25 項檢查含容錯）

## 第二階段（之後）

### 真實 adapter
- [x] LLM Adapter 介面（generate_text / generate_json / health_check）+ MockLLMAdapter
- [x] OllamaLLMAdapter：接 Qwen / DeepSeek，models.json providers 格式、JSON mode、重試+修復、失敗回退 mock
- [x] Prompt 模板 markdown 化（config/prompts/*.md）+ 一鍵 LLM 測試 scripts/test_llm.py
- [x] LLM 輸出穩定化：analysis/*.json 落盤、schema 驗證（缺欄補預設+warning）、LLM 呼叫記錄（logs/{pid}/llm/）、一鍵重跑 scripts/rerun.py + refine_image_prompts 階段
- [x] ComfyUI 生圖整合：ImageAdapter 介面（health_check / generate_image / generate_batch）、tools.json providers 格式、workflow 範本（型別注入佔位符）、輸出 data/images/{projectId}/{chapterId}/{shotId}.png、image_generation.log、單張失敗回退 placeholder 不中斷整章、測試指令 test_comfyui / test_generate_one_image / test_generate_chapter_images
- [x] 本地 TTS 整合：TTS 介面（health_check / synthesize / synthesize_batch / get_audio_duration）、tools.json providers 格式、MockTTSAdapter 完整實作、GPT-SoVITS / CosyVoice / ChatTTS stub、輸出 data/voices/{projectId}/{chapterId}/{shotId}.wav、audio_manifest.json、tts_generation.log、Composer 讀 wav 長度+損壞回退靜音、.srt 字幕（data/subtitles/{projectId}/{chapterId}.srt）、測試 test_tts_mock / test_generate_chapter_audio / test_video_with_audio
- [x] Video Composer：Ken Burns + 字幕 + 依音訊長度；逐章 chapter_NNN.mp4 + 合併 full.mp4（輸出 data/videos/{projectId}/）
- [x] CosyVoiceAdapter：真實本地生音（API 集中於 providers/cosyvoice_client.py、文字清理 text_normalize、長旁白>120字切段+合併、統一 wav、失敗 fallback mock、manifest 擴充 provider/fallbackProvider/isFallback/textLength/splitCount/sampleRate、測試 test_cosyvoice_* / test_tts_* / test_pipeline_real_tts）
- [x] 環境檢查 scripts/check_environment.py（Node/npm/Python/FFmpeg/Ollama + ComfyUI/CosyVoice installPath 與 API；核心 PASS 才回 exit 0）
- [x] 旁白/字幕/音訊品質優化（第 9.6 段）：Narration Normalizer（narration.py）、Subtitle Formatter（subtitle_format.py，22字/2行/標點不置首/對齊音訊）、Audio Quality Processor（quality.py，loudnorm + 0.3s padding，失敗保留原檔）、BGM adapter 預留（bgm/，Composer 預留 bgm_path/bgm_volume/ducking）、manifest 擴充（originalNarration/finalNarration/normalized/loudnessNormalized/silencePaddingSeconds/subtitleLines/warnings）、audio_quality.log、測試 test_narration_normalizer / test_subtitle_formatter / test_audio_loudness / test_video_audio_quality
- [ ] GPTSoVITSAdapter：實作 synthesize（可參考 cosyvoice_client 架構；設定已備 baseUrl/referenceAudio/promptText/language/fallbackProvider）
- [ ] ChatTTSAdapter：實作 synthesize（設定格式已備：baseUrl/language/fallbackProvider）
- [ ] voice_id -> 音色對應表（多角色不同聲音 / 對話配音）
- [ ] MoviePyVideoAdapter 進階：轉場特效、字幕樣式自訂（基礎 Ken Burns + 字幕已實作）
- [ ] 前端：影片分頁顯示各章影片清單（已有 /api/projects/{id}/videos 端點）

### 強化
- [ ] 角色一致性（角色參考圖 / LoRA 綁定）
- [ ] BGM 啟用：LocalBGMAdapter 實作 + Composer ducking 串接（介面與參數已預留）
- [ ] 背景任務改用 Celery / RQ
- [ ] 多場景批次與重試機制
- [ ] 使用者編輯分鏡 / 提示詞後重新生成
