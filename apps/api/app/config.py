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

    # LLM 模型設定檔（驅動 provider / baseUrl / modelName 等）
    models_config: str = "./config/models.json"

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

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def models_config_path(self) -> Path:
        p = Path(self.models_config)
        if not p.is_absolute():
            p = BASE_DIR / p
        return p

    @property
    def storage_path(self) -> Path:
        p = Path(self.storage_dir)
        if not p.is_absolute():
            p = BASE_DIR / p
        return p

    def project_storage(self, project_id: int) -> Path:
        return self.storage_path / f"project_{project_id}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
