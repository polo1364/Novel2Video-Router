from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# 專案根目錄 (apps/api)
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "Novel2Video API"
    cors_origins: str = "http://localhost:3000"

    database_url: str = "sqlite:///./data/novel2video.sqlite3"
    storage_dir: str = "./storage"
    data_dir: str = "./data"
    log_dir: str = "./data/logs"

    # 測試 / 離線模式：強制 LLM / Image / TTS 一律走 mock（影片仍用真實 composer）
    force_mock: bool = False

    # LLM 模型設定檔（驅動 provider / baseUrl / modelName 等）
    models_config: str = "./config/models.json"
    # 外部工具設定檔（ComfyUI / TTS 等）
    tools_config: str = "./config/tools.json"
    # LLM prompt 模板目錄（markdown）
    prompts_dir: str = "./config/prompts"

    # Adapter 選擇
    llm_adapter: str = "mock"
    image_adapter: str = "mock"
    tts_adapter: str = "mock"
    video_adapter: str = "ffmpeg"

    # 預留：真實 adapter 連線設定
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    comfyui_base_url: str = "http://localhost:8188"
    gpt_sovits_base_url: str = "http://localhost:9880"

    # 影片合成參數
    video_width: int = 1280
    video_height: int = 720
    video_fps: int = 24
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def models_config_path(self) -> Path:
        return self._resolve(self.models_config)

    @property
    def tools_config_path(self) -> Path:
        return self._resolve(self.tools_config)

    @property
    def prompts_path(self) -> Path:
        return self._resolve(self.prompts_dir)

    @property
    def storage_path(self) -> Path:
        return self._resolve(self.storage_dir)

    @property
    def data_path(self) -> Path:
        return self._resolve(self.data_dir)

    @property
    def log_path(self) -> Path:
        return self._resolve(self.log_dir)

    def project_log(self, project_id: int) -> Path:
        """每個專案的記錄檔：data/logs/{projectId}.log"""
        return self.log_path / f"{project_id}.log"

    def llm_log_dir(self, project_id: int) -> Path:
        """LLM 呼叫記錄目錄：data/logs/{projectId}/llm/"""
        return self.log_path / str(project_id) / "llm"

    def analysis_dir(self, project_id: int) -> Path:
        """LLM 產出落盤目錄：data/projects/{projectId}/analysis/"""
        return self.data_path / "projects" / str(project_id) / "analysis"

    def project_storage(self, project_id: int) -> Path:
        return self.storage_path / f"project_{project_id}"

    def image_output(
        self, project_id: int, chapter_id: int, shot_id: int
    ) -> Path:
        """生圖輸出路徑：data/images/{projectId}/{chapterId}/{shotId}.png"""
        return (
            self.data_path
            / "images"
            / str(project_id)
            / str(chapter_id)
            / f"{shot_id}.png"
        )

    def image_log(self, project_id: int) -> Path:
        """生圖記錄檔：data/logs/{projectId}/image_generation.log"""
        return self.log_path / str(project_id) / "image_generation.log"

    def voice_output(
        self, project_id: int, chapter_id: int, shot_id: int
    ) -> Path:
        """配音輸出路徑：data/voices/{projectId}/{chapterId}/{shotId}.wav"""
        return (
            self.data_path
            / "voices"
            / str(project_id)
            / str(chapter_id)
            / f"{shot_id}.wav"
        )

    def tts_log(self, project_id: int) -> Path:
        """配音記錄檔：data/logs/{projectId}/tts_generation.log"""
        return self.log_path / str(project_id) / "tts_generation.log"

    def audio_quality_log(self, project_id: int) -> Path:
        """音訊品質記錄檔：data/logs/{projectId}/audio_quality.log"""
        return self.log_path / str(project_id) / "audio_quality.log"

    def assets_dir(self, project_id: int) -> Path:
        """專案 assets 目錄：data/projects/{projectId}/assets/"""
        return self.data_path / "projects" / str(project_id) / "assets"

    def audio_manifest(self, project_id: int) -> Path:
        """音訊清單：data/projects/{projectId}/assets/audio_manifest.json"""
        return self.assets_dir(project_id) / "audio_manifest.json"

    def subtitle_output(self, project_id: int, chapter_no: int) -> Path:
        """字幕輸出：data/subtitles/{projectId}/{chapterId}.srt"""
        return (
            self.data_path / "subtitles" / str(project_id) / f"{chapter_no}.srt"
        )

    def video_dir(self, project_id: int) -> Path:
        """影片輸出目錄：data/videos/{projectId}/"""
        return self.data_path / "videos" / str(project_id)

    def chapter_video_output(self, project_id: int, chapter_no: int) -> Path:
        return self.video_dir(project_id) / f"chapter_{chapter_no:03d}.mp4"

    def final_video_output(self, project_id: int) -> Path:
        return self.video_dir(project_id) / "full.mp4"

    @staticmethod
    def _resolve(value: str) -> Path:
        p = Path(value)
        if not p.is_absolute():
            p = BASE_DIR / p
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
