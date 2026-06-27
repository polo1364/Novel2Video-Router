export interface Project {
  id: number;
  name: string;
  description: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectStats extends Project {
  chapter_count: number;
  scene_count: number;
  shot_count: number;
  character_count: number;
  has_novel: boolean;
  has_video: boolean;
}

export interface Novel {
  id: number;
  project_id: number;
  filename: string;
  format: string;
  char_count: number;
}

export interface Chapter {
  id: number;
  project_id: number;
  novel_id: number;
  index: number;
  title: string;
}

export interface Character {
  id: number;
  project_id: number;
  name: string;
  aliases: string[];
  description: string;
  appearance: string;
  first_scene_id: number | null;
}

export interface WorldSetting {
  id: number;
  project_id: number;
  category: string;
  name: string;
  description: string;
}

export interface Job {
  id: number;
  project_id: number;
  stage: string;
  status: string;
  progress: number;
  message: string;
  error: string;
}

export interface PipelineStatus {
  project_id: number;
  project_status: string;
  overall_progress: number;
  current_stage: string | null;
  stages: Job[];
}

export interface ShotItem {
  id: number;
  scene_id: number;
  index: number;
  shot_description: string;
  image_prompt: string;
  narration_text: string;
  duration: number;
  image_asset_id: number | null;
  audio_asset_id: number | null;
}

export interface Video {
  id: number;
  project_id: number;
  status: string;
  duration: number;
  resolution: string;
}

export const STAGE_LABELS: Record<string, string> = {
  parse_chapters: "拆章",
  parse_scenes: "拆場景",
  extract_characters: "抽取角色",
  extract_world: "抽取世界觀",
  generate_storyboard: "生成分鏡",
  generate_images: "生成圖片",
  generate_audio: "生成旁白",
  compose_video: "合成影片",
};
