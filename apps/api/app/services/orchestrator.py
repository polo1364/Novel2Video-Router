"""Pipeline 編排器：依序執行各階段，並透過 jobs 表回報進度。"""
from __future__ import annotations

import json
import traceback
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

import random

from ..adapters.audio import quality as audio_quality
from ..adapters.base import ComposeShot, ImageRequest, TTSRequest
from ..adapters.tts.narration import NarrationResult, normalize_narration
from ..adapters.video.subtitle_format import format_subtitle_lines
from ..adapters.factory import (
    get_image_adapter,
    get_llm_adapter,
    get_tts_adapter,
    get_video_adapter,
)
from ..config import settings
from ..database import SessionLocal
from ..logging_utils import (
    get_audio_quality_logger,
    get_project_logger,
)
from ..tools_config import (
    get_audio_quality_config,
    get_image_tools_config,
    get_subtitle_config,
    get_tts_tools_config,
)
from ..models import (
    Asset,
    Chapter,
    Character,
    Job,
    Novel,
    Project,
    ProjectStatus,
    Scene,
    Shot,
    Stage,
    Status,
    Video,
    WorldSetting,
)
from . import parser

# 抽取角色 / 世界觀時取樣的最大字數
SAMPLE_LIMIT = 8000


def _write_analysis(project_id: int, name: str, data) -> None:
    """把 LLM 產出落盤到 data/projects/{projectId}/analysis/{name}.json。"""
    try:
        d = settings.analysis_dir(project_id)
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass


def _dump_chapters(db: Session, project_id: int) -> None:
    chapters = db.scalars(
        select(Chapter)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.index)
    )
    _write_analysis(
        project_id,
        "chapters",
        [
            {"index": c.index, "title": c.title, "char_count": len(c.content or "")}
            for c in chapters
        ],
    )


def _dump_scenes(db: Session, project_id: int) -> None:
    rows = db.execute(
        select(Chapter.index, Scene.index, Scene.summary, Scene.content)
        .join(Scene, Scene.chapter_id == Chapter.id)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.index, Scene.index)
    ).all()
    _write_analysis(
        project_id,
        "scenes",
        [
            {
                "chapter_index": ci,
                "index": si,
                "summary": summary,
                "char_count": len(content or ""),
            }
            for ci, si, summary, content in rows
        ],
    )


def _dump_characters(db: Session, project_id: int) -> None:
    chars = db.scalars(
        select(Character)
        .where(Character.project_id == project_id)
        .order_by(Character.id)
    )
    _write_analysis(
        project_id,
        "characters",
        [
            {
                "name": c.name,
                "aliases": c.aliases or [],
                "description": c.description,
                "appearance": c.appearance,
            }
            for c in chars
        ],
    )


def _dump_world(db: Session, project_id: int) -> None:
    worlds = db.scalars(
        select(WorldSetting)
        .where(WorldSetting.project_id == project_id)
        .order_by(WorldSetting.id)
    )
    _write_analysis(
        project_id,
        "world",
        [
            {"category": w.category, "name": w.name, "description": w.description}
            for w in worlds
        ],
    )


def _dump_storyboard(db: Session, project_id: int) -> None:
    rows = db.execute(
        select(
            Chapter.index,
            Scene.index,
            Shot.index,
            Shot.shot_description,
            Shot.image_prompt,
            Shot.narration_text,
            Shot.duration,
        )
        .join(Scene, Scene.chapter_id == Chapter.id)
        .join(Shot, Shot.scene_id == Scene.id)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.index, Scene.index, Shot.index)
    ).all()
    _write_analysis(
        project_id,
        "storyboard",
        [
            {
                "chapter_index": ci,
                "scene_index": si,
                "shot_index": shi,
                "shot_description": desc,
                "image_prompt": img,
                "narration_text": narr,
                "duration": dur,
            }
            for ci, si, shi, desc, img, narr, dur in rows
        ],
    )


# === Job 進度工具 ===
def ensure_jobs(db: Session, project_id: int) -> None:
    existing = {
        j.stage for j in db.scalars(select(Job).where(Job.project_id == project_id))
    }
    for stage in Stage.ORDER:
        if stage not in existing:
            db.add(Job(project_id=project_id, stage=stage, status=Status.PENDING))
    db.commit()


def _job(db: Session, project_id: int, stage: str) -> Job:
    job = db.scalar(
        select(Job).where(Job.project_id == project_id, Job.stage == stage)
    )
    if job is None:
        job = Job(project_id=project_id, stage=stage)
        db.add(job)
        db.commit()
        db.refresh(job)
    return job


def _update(
    db: Session,
    project_id: int,
    stage: str,
    *,
    status: str | None = None,
    progress: int | None = None,
    message: str | None = None,
    error: str | None = None,
) -> None:
    job = _job(db, project_id, stage)
    if status is not None:
        job.status = status
    if progress is not None:
        job.progress = progress
    if message is not None:
        job.message = message
    if error is not None:
        job.error = error
    db.commit()


# === 對外入口 ===
def run_full_pipeline(project_id: int) -> None:
    """在背景執行緒中呼叫；自行管理 DB session。"""
    db = SessionLocal()
    log = get_project_logger(project_id)
    try:
        ensure_jobs(db, project_id)
        project = db.get(Project, project_id)
        if project is None:
            log.error("找不到專案 id=%s，pipeline 中止", project_id)
            return
        project.status = ProjectStatus.PROCESSING
        db.commit()
        log.info("==== Pipeline 開始（project=%s）====", project_id)

        for stage in Stage.ORDER:
            _run_stage(db, project_id, stage, log)

        project = db.get(Project, project_id)
        project.status = ProjectStatus.COMPLETED
        db.commit()
        log.info("==== Pipeline 完成（project=%s）====", project_id)
    except Exception as exc:  # noqa: BLE001 - 背景任務需吞例外並記錄
        log.exception("Pipeline 失敗（project=%s）：%s", project_id, exc)
        project = db.get(Project, project_id)
        if project:
            project.status = ProjectStatus.FAILED
            db.commit()
    finally:
        db.close()


def run_single_stage(project_id: int, stage: str) -> None:
    db = SessionLocal()
    log = get_project_logger(project_id)
    try:
        ensure_jobs(db, project_id)
        _run_stage(db, project_id, stage, log)
    except Exception as exc:  # noqa: BLE001
        log.exception("單一階段 %s 失敗（project=%s）：%s", stage, project_id, exc)
    finally:
        db.close()


def _run_stage(db: Session, project_id: int, stage: str, log=None) -> None:
    if log is None:
        log = get_project_logger(project_id)
    handler = _HANDLERS[stage]
    _update(db, project_id, stage, status=Status.RUNNING, progress=0, error="")
    log.info("[%s] 開始", stage)
    try:
        handler(db, project_id)
        _update(db, project_id, stage, status=Status.DONE, progress=100)
        log.info("[%s] 完成", stage)
    except Exception as exc:  # noqa: BLE001
        tb = traceback.format_exc()
        _update(
            db,
            project_id,
            stage,
            status=Status.FAILED,
            error=f"{exc}\n{tb[-500:]}",
        )
        log.error("[%s] 失敗：%s\n%s", stage, exc, tb[-1500:])
        raise


# === 各階段實作 ===
def _stage_parse_chapters(db: Session, project_id: int) -> None:
    novel = db.scalar(
        select(Novel)
        .where(Novel.project_id == project_id)
        .order_by(Novel.id.desc())
    )
    if novel is None:
        raise ValueError("尚未上傳小說。")

    # 清除舊章節（連帶清 scenes/shots）
    for ch in db.scalars(select(Chapter).where(Chapter.project_id == project_id)):
        db.delete(ch)
    db.commit()

    chapters = parser.split_chapters(novel.raw_text, novel.format)
    if not chapters:
        raise ValueError("無法從小說內容拆出章節。")
    for i, ch in enumerate(chapters):
        db.add(
            Chapter(
                project_id=project_id,
                novel_id=novel.id,
                index=i,
                title=ch.title,
                content=ch.content,
            )
        )
    db.commit()
    _dump_chapters(db, project_id)
    _update(
        db, project_id, Stage.PARSE_CHAPTERS, message=f"拆出 {len(chapters)} 章"
    )


def _stage_parse_scenes(db: Session, project_id: int) -> None:
    chapters = list(
        db.scalars(
            select(Chapter)
            .where(Chapter.project_id == project_id)
            .order_by(Chapter.index)
        )
    )
    if not chapters:
        raise ValueError("尚未拆章。")

    total = 0
    for ci, ch in enumerate(chapters):
        for sc in list(ch.scenes):
            db.delete(sc)
        scenes = parser.split_scenes(ch.content)
        for si, sc in enumerate(scenes):
            db.add(
                Scene(
                    chapter_id=ch.id,
                    index=si,
                    summary=sc.summary,
                    content=sc.content,
                )
            )
            total += 1
        db.commit()
        _update(
            db,
            project_id,
            Stage.PARSE_SCENES,
            progress=int((ci + 1) / len(chapters) * 100),
            message=f"累計 {total} 個場景",
        )
    _dump_scenes(db, project_id)


def _project_sample_text(db: Session, project_id: int) -> str:
    scenes = db.scalars(
        select(Scene)
        .join(Chapter, Scene.chapter_id == Chapter.id)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.index, Scene.index)
    )
    buf: list[str] = []
    length = 0
    for sc in scenes:
        buf.append(sc.content)
        length += len(sc.content)
        if length >= SAMPLE_LIMIT:
            break
    return "\n".join(buf)


def _stage_extract_characters(db: Session, project_id: int) -> None:
    llm = get_llm_adapter()
    llm.project_id = project_id
    sample = _project_sample_text(db, project_id)
    for c in db.scalars(select(Character).where(Character.project_id == project_id)):
        db.delete(c)
    db.commit()

    drafts = llm.extract_characters(sample)
    for d in drafts:
        db.add(
            Character(
                project_id=project_id,
                name=d.name,
                aliases=d.aliases,
                description=d.description,
                appearance=d.appearance,
            )
        )
    db.commit()
    _dump_characters(db, project_id)
    _update(
        db,
        project_id,
        Stage.EXTRACT_CHARACTERS,
        message=f"抽取 {len(drafts)} 個角色",
    )


def _stage_extract_world(db: Session, project_id: int) -> None:
    llm = get_llm_adapter()
    llm.project_id = project_id
    sample = _project_sample_text(db, project_id)
    for w in db.scalars(
        select(WorldSetting).where(WorldSetting.project_id == project_id)
    ):
        db.delete(w)
    db.commit()

    drafts = llm.extract_world(sample)
    for d in drafts:
        db.add(
            WorldSetting(
                project_id=project_id,
                category=d.category,
                name=d.name,
                description=d.description,
            )
        )
    db.commit()
    _dump_world(db, project_id)
    _update(
        db, project_id, Stage.EXTRACT_WORLD, message=f"抽取 {len(drafts)} 條設定"
    )


def _ordered_scenes(db: Session, project_id: int) -> list[Scene]:
    return list(
        db.scalars(
            select(Scene)
            .join(Chapter, Scene.chapter_id == Chapter.id)
            .where(Chapter.project_id == project_id)
            .order_by(Chapter.index, Scene.index)
        )
    )


def _ordered_shots(db: Session, project_id: int) -> list[Shot]:
    return list(
        db.scalars(
            select(Shot)
            .join(Scene, Shot.scene_id == Scene.id)
            .join(Chapter, Scene.chapter_id == Chapter.id)
            .where(Chapter.project_id == project_id)
            .order_by(Chapter.index, Scene.index, Shot.index)
        )
    )


def _stage_generate_storyboard(db: Session, project_id: int) -> None:
    llm = get_llm_adapter()
    llm.project_id = project_id
    scenes = _ordered_scenes(db, project_id)
    if not scenes:
        raise ValueError("尚未拆場景。")

    # 清除舊分鏡
    for sh in _ordered_shots(db, project_id):
        db.delete(sh)
    db.commit()

    total = 0
    for i, scene in enumerate(scenes):
        drafts = llm.generate_storyboard(scene.content)
        for si, d in enumerate(drafts):
            db.add(
                Shot(
                    scene_id=scene.id,
                    index=si,
                    shot_description=d.shot_description,
                    image_prompt=d.image_prompt,
                    narration_text=d.narration_text,
                    duration=d.duration,
                )
            )
            total += 1
        db.commit()
        _update(
            db,
            project_id,
            Stage.GENERATE_STORYBOARD,
            progress=int((i + 1) / len(scenes) * 100),
            message=f"累計 {total} 個分鏡",
        )
    _dump_storyboard(db, project_id)


def _stage_generate_images(db: Session, project_id: int) -> None:
    image = get_image_adapter()
    cfg = get_image_tools_config().comfyui
    log = get_project_logger(project_id)
    shots = _ordered_shots(db, project_id)
    if not shots:
        raise ValueError("尚未生成分鏡。")

    width = cfg.width or settings.video_width
    height = cfg.height or settings.video_height

    # 清掉既有 image assets，並組出每個 shot 的生圖請求
    reqs: list[ImageRequest] = []
    for shot in shots:
        for a in [a for a in shot.assets if a.type == "image"]:
            db.delete(a)
        chapter_id = shot.scene.chapter_id
        reqs.append(
            ImageRequest(
                positive_prompt=shot.image_prompt or shot.shot_description,
                negative_prompt=cfg.negative_prompt,
                seed=random.randint(1, 2**31 - 1),
                width=width,
                height=height,
                out_path=settings.image_output(project_id, chapter_id, shot.id),
                project_id=project_id,
                chapter_id=chapter_id,
                shot_id=shot.id,
            )
        )
    db.commit()

    log.info("生圖開始：adapter=%s 共 %d 張", image.name, len(reqs))
    _update(db, project_id, Stage.GENERATE_IMAGES, progress=5, message="開始生圖")

    results = image.generate_batch(reqs, project_id)

    fallbacks = 0
    for i, (shot, result) in enumerate(zip(shots, results)):
        if result.meta.get("fallback"):
            fallbacks += 1
        db.add(
            Asset(
                project_id=project_id,
                shot_id=shot.id,
                type="image",
                path=str(result.path),
                status="done",
                adapter=image.name,
                meta=result.meta,
            )
        )
        db.commit()
        _update(
            db,
            project_id,
            Stage.GENERATE_IMAGES,
            progress=int((i + 1) / len(results) * 100),
            message=f"{i + 1}/{len(results)} 張圖片",
        )
    log.info(
        "生圖完成：成功 %d 張，回退 placeholder %d 張",
        len(results) - fallbacks,
        fallbacks,
    )


def _stage_generate_audio(db: Session, project_id: int) -> None:
    tts = get_tts_adapter()
    voice_id = get_tts_tools_config().voice_id
    aq_cfg = get_audio_quality_config()
    sub_cfg = get_subtitle_config()
    log = get_project_logger(project_id)
    aq_log = get_audio_quality_logger(project_id)
    shots = _ordered_shots(db, project_id)
    if not shots:
        raise ValueError("尚未生成分鏡。")

    # 清掉既有 audio assets；正規化旁白後組出配音請求
    reqs: list[TTSRequest] = []
    narrations: list[NarrationResult] = []
    for shot in shots:
        for a in [a for a in shot.assets if a.type == "audio"]:
            db.delete(a)
        nr = normalize_narration(shot.narration_text or "")
        narrations.append(nr)
        chapter_id = shot.scene.chapter_id
        reqs.append(
            TTSRequest(
                text=nr.final,
                out_path=settings.voice_output(project_id, chapter_id, shot.id),
                voice_id=voice_id,
                project_id=project_id,
                chapter_id=chapter_id,
                shot_id=shot.id,
            )
        )
    db.commit()

    log.info("配音開始：provider=%s 共 %d 段", tts.name, len(reqs))
    _update(db, project_id, Stage.GENERATE_AUDIO, progress=5, message="開始配音")

    results = tts.synthesize_batch(reqs, project_id)

    manifest: list[dict] = []
    fallbacks = 0
    for i, (shot, req, result, nr) in enumerate(zip(shots, reqs, results, narrations)):
        if result.meta.get("fallback"):
            fallbacks += 1

        # 音訊品質處理（loudnorm + 尾端靜音）；失敗保留原始 wav
        warnings = list(nr.warnings)
        aq = audio_quality.process_file(
            Path(result.path),
            enabled=aq_cfg.enabled,
            loudness_normalization=aq_cfg.loudness_normalization,
            target_lufs=aq_cfg.target_lufs,
            silence_padding=aq_cfg.silence_padding,
            ffmpeg_bin=settings.ffmpeg_bin,
            ffprobe_bin=settings.ffprobe_bin,
        )
        warnings.extend(aq.warnings)
        final_duration = aq.duration or result.duration
        aq_log.info(
            "shot=%s loudnessNormalized=%s padding=%.2fs dur=%.2fs warnings=%s",
            shot.id, aq.loudness_normalized, aq.silence_padding,
            final_duration, aq.warnings,
        )

        # 字幕行（依正規化後旁白）
        sub_lines = format_subtitle_lines(
            nr.final, sub_cfg.max_chars_per_line, sub_cfg.max_lines
        )

        meta = dict(result.meta)
        meta.update(
            {
                "loudnessNormalized": aq.loudness_normalized,
                "silencePaddingSeconds": aq.silence_padding,
                "warnings": warnings,
            }
        )
        db.add(
            Asset(
                project_id=project_id,
                shot_id=shot.id,
                type="audio",
                path=str(result.path),
                status="done",
                adapter=tts.name,
                meta=meta,
            )
        )
        shot.duration = final_duration

        m = result.meta
        manifest.append(
            {
                "projectId": project_id,
                "chapterId": req.chapter_id,
                "shotId": shot.id,
                "originalNarration": nr.original,
                "finalNarration": nr.final,
                "narration": nr.final,
                "normalized": nr.normalized,
                "voiceId": req.voice_id,
                "provider": m.get("provider", tts.name),
                "fallbackProvider": m.get("fallbackProvider"),
                "isFallback": bool(m.get("isFallback") or m.get("fallback")),
                "textLength": m.get("textLength", len(req.text or "")),
                "splitCount": m.get("splitCount"),
                "sampleRate": m.get("sampleRate"),
                "loudnessNormalized": aq.loudness_normalized,
                "silencePaddingSeconds": aq.silence_padding,
                "subtitleLines": sub_lines,
                "audioPath": str(result.path),
                "duration": final_duration,
                "status": m.get(
                    "status", "fallback" if m.get("fallback") else "ok"
                ),
                "warnings": warnings,
                "error": m.get("error"),
            }
        )
        db.commit()
        _update(
            db,
            project_id,
            Stage.GENERATE_AUDIO,
            progress=int((i + 1) / len(results) * 100),
            message=f"{i + 1}/{len(results)} 段旁白",
        )

    _write_audio_manifest(project_id, manifest)
    log.info(
        "配音完成：成功 %d 段，回退靜音 %d 段，manifest 已寫入",
        len(results) - fallbacks,
        fallbacks,
    )


def _write_audio_manifest(project_id: int, entries: list[dict]) -> None:
    path = settings.audio_manifest(project_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"projectId": project_id, "count": len(entries), "items": entries}
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _ensure_image_path(db: Session, project_id: int, shot: Shot, log) -> Path:
    """確保 shot 有可用圖片；缺檔則自動補 placeholder。"""
    asset = next((a for a in shot.assets if a.type == "image"), None)
    if asset and asset.path and Path(asset.path).exists():
        return Path(asset.path)

    log.warning("[compose] shot %s 缺少圖片，自動產生 placeholder", shot.id)
    from ..adapters.image.mock import MockImageAdapter

    out = settings.image_output(project_id, shot.scene.chapter_id, shot.id)
    res = MockImageAdapter().generate(
        shot.image_prompt or shot.shot_description or "placeholder",
        out,
        settings.video_width,
        settings.video_height,
    )
    if asset:
        asset.path, asset.adapter, asset.status = str(res.path), "mock", "done"
    else:
        db.add(
            Asset(
                project_id=project_id,
                shot_id=shot.id,
                type="image",
                path=str(res.path),
                status="done",
                adapter="mock",
                meta=res.meta,
            )
        )
    db.commit()
    return Path(res.path)


def _ensure_audio_path(db: Session, project_id: int, shot: Shot, log) -> Path:
    """確保 shot 有可用音訊；缺檔或損壞則自動補靜音。"""
    from ..adapters.tts.mock import MockTTSAdapter

    mock = MockTTSAdapter(settings.ffmpeg_bin)
    asset = next((a for a in shot.assets if a.type == "audio"), None)
    if asset and asset.path and Path(asset.path).exists():
        # 檢查音訊是否損壞（ffprobe 取不到長度）
        if mock.get_audio_duration(Path(asset.path)) > 0:
            return Path(asset.path)
        log.warning("[compose] shot %s 音訊損壞，重新產生靜音", shot.id)
    else:
        log.warning("[compose] shot %s 缺少音訊，自動產生靜音", shot.id)

    out = settings.voice_output(project_id, shot.scene.chapter_id, shot.id)
    res = mock.synthesize(
        shot.narration_text or "", get_tts_tools_config().voice_id, out
    )
    if asset:
        asset.path, asset.adapter, asset.status = str(res.path), "mock", "done"
    else:
        db.add(
            Asset(
                project_id=project_id,
                shot_id=shot.id,
                type="audio",
                path=str(res.path),
                status="done",
                adapter="mock",
                meta=res.meta,
            )
        )
    if not shot.duration or shot.duration <= 0:
        shot.duration = res.duration
    db.commit()
    return Path(res.path)


def _srt_timestamp(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if ms == 1000:
        s, ms = s + 1, 0
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _write_chapter_srt(
    project_id: int, chapter_no: int, compose: list[ComposeShot]
) -> Path:
    """依鏡頭時間軸輸出 .srt 字幕（每個 shot 一段，start->end）。

    字幕行使用 Subtitle Formatter（每行 max_chars、最多 max_lines、標點不置首）。
    時間軸對齊各 shot 的音訊長度（ComposeShot.duration）。
    """
    sub_cfg = get_subtitle_config()
    out = settings.subtitle_output(project_id, chapter_no)
    out.parent.mkdir(parents=True, exist_ok=True)
    blocks: list[str] = []
    t = 0.0
    cue = 0
    for cs in compose:
        start, end = t, t + max(0.1, float(cs.duration or 0))
        t = end
        lines = format_subtitle_lines(
            cs.subtitle, sub_cfg.max_chars_per_line, sub_cfg.max_lines
        )
        if not lines:
            continue
        cue += 1
        blocks.append(
            f"{cue}\n{_srt_timestamp(start)} --> {_srt_timestamp(end)}\n"
            + "\n".join(lines)
            + "\n"
        )
    out.write_text("\n".join(blocks), encoding="utf-8")
    return out


def _compose_shots_for(db: Session, project_id: int, shots: list[Shot], log) -> list[ComposeShot]:
    compose: list[ComposeShot] = []
    for shot in shots:
        image_path = _ensure_image_path(db, project_id, shot, log)
        audio_path = _ensure_audio_path(db, project_id, shot, log)
        # 字幕用正規化後旁白（與配音一致）
        subtitle = normalize_narration(shot.narration_text or "").final
        compose.append(
            ComposeShot(
                image_path=image_path,
                audio_path=audio_path,
                duration=shot.duration,
                subtitle=subtitle,
            )
        )
    return compose


def _stage_compose_video(db: Session, project_id: int) -> None:
    log = get_project_logger(project_id)
    video = get_video_adapter()
    chapters = list(
        db.scalars(
            select(Chapter)
            .where(Chapter.project_id == project_id)
            .order_by(Chapter.index)
        )
    )
    if not chapters:
        raise ValueError("尚未拆章。")

    # 清除舊影片紀錄
    for v in db.scalars(select(Video).where(Video.project_id == project_id)):
        db.delete(v)
    db.commit()

    w, h, fps = settings.video_width, settings.video_height, settings.video_fps

    chapter_videos: list[Path] = []
    failures: list[str] = []
    for ci, chapter in enumerate(chapters):
        shots = list(
            db.scalars(
                select(Shot)
                .join(Scene, Shot.scene_id == Scene.id)
                .where(Scene.chapter_id == chapter.id)
                .order_by(Scene.index, Shot.index)
            )
        )
        if not shots:
            log.info("[compose] 第 %s 章沒有分鏡，略過", ci + 1)
            continue

        out_path = settings.chapter_video_output(project_id, ci + 1)
        # 單章失敗不應讓整個專案崩潰：記錄並繼續
        try:
            compose = _compose_shots_for(db, project_id, shots, log)
            srt_path = _write_chapter_srt(project_id, ci + 1, compose)
            log.info("[compose] 第 %s 章字幕輸出：%s", ci + 1, srt_path)
            result = video.compose(compose, out_path, w, h, fps)
            db.add(
                Video(
                    project_id=project_id,
                    label=f"chapter_{ci + 1}",
                    path=str(result.path),
                    status="done",
                    duration=result.duration,
                    resolution=result.resolution,
                )
            )
            db.commit()
            chapter_videos.append(out_path)
            log.info(
                "[compose] 第 %s 章完成（%ss）", ci + 1, result.duration
            )
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            msg = f"第 {ci + 1} 章合成失敗：{exc}"
            failures.append(msg)
            log.error("[compose] %s", msg)
            db.add(
                Video(
                    project_id=project_id,
                    label=f"chapter_{ci + 1}",
                    path=str(out_path),
                    status="failed",
                    duration=0.0,
                    resolution=f"{w}x{h}",
                )
            )
            db.commit()

        done = len(chapter_videos)
        _update(
            db,
            project_id,
            Stage.COMPOSE_VIDEO,
            progress=int((ci + 1) / len(chapters) * 90),
            message=f"已合成 {done}/{len(chapters)} 章影片",
        )

    if not chapter_videos:
        raise ValueError(
            "所有章節影片皆合成失敗：" + "；".join(failures)
        )

    # 合併多章為完整影片（最後建立 -> 為預設回傳的影片）
    final_path = settings.final_video_output(project_id)
    final = video.concat_videos(chapter_videos, final_path)
    db.add(
        Video(
            project_id=project_id,
            label="final",
            path=str(final.path),
            status="done",
            duration=final.duration,
            resolution=final.resolution,
        )
    )
    db.commit()

    suffix = f"，{len(failures)} 章失敗" if failures else ""
    log.info(
        "[compose] 完整影片完成：%s 章成功%s，總長 %ss",
        len(chapter_videos),
        suffix,
        final.duration,
    )
    _update(
        db,
        project_id,
        Stage.COMPOSE_VIDEO,
        progress=100,
        message=f"完成 {len(chapter_videos)} 章，總長 {final.duration}s{suffix}",
    )


def _stage_refine_image_prompts(db: Session, project_id: int) -> None:
    """用 LLM 重新精修每個分鏡的英文生圖提示詞（不重跑 storyboard）。"""
    log = get_project_logger(project_id)
    llm = get_llm_adapter()
    llm.project_id = project_id
    shots = _ordered_shots(db, project_id)
    if not shots:
        raise ValueError("尚未生成分鏡，無法精修生圖提示詞。")

    updated = 0
    for i, shot in enumerate(shots):
        source = shot.shot_description or shot.narration_text
        if not source:
            continue
        prompt = llm.generate_image_prompt(source)
        if prompt:
            shot.image_prompt = prompt
            updated += 1
        db.commit()
        _update(
            db,
            project_id,
            Stage.REFINE_IMAGE_PROMPTS,
            progress=int((i + 1) / len(shots) * 100),
            message=f"{i + 1}/{len(shots)} 個提示詞",
        )
    _dump_storyboard(db, project_id)
    log.info("[refine_image_prompts] 更新 %s/%s 個生圖提示詞", updated, len(shots))


_HANDLERS = {
    Stage.PARSE_CHAPTERS: _stage_parse_chapters,
    Stage.PARSE_SCENES: _stage_parse_scenes,
    Stage.EXTRACT_CHARACTERS: _stage_extract_characters,
    Stage.EXTRACT_WORLD: _stage_extract_world,
    Stage.GENERATE_STORYBOARD: _stage_generate_storyboard,
    Stage.GENERATE_IMAGES: _stage_generate_images,
    Stage.GENERATE_AUDIO: _stage_generate_audio,
    Stage.COMPOSE_VIDEO: _stage_compose_video,
    Stage.REFINE_IMAGE_PROMPTS: _stage_refine_image_prompts,
}
