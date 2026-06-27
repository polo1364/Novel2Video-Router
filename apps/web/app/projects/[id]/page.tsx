"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import {
  STAGE_LABELS,
  type Chapter,
  type Character,
  type PipelineStatus,
  type ProjectStats,
  type ShotItem,
  type Video,
  type WorldSetting,
} from "@/lib/types";

type Tab = "chapters" | "characters" | "world" | "shots" | "video";

export default function ProjectDetailPage() {
  const params = useParams();
  const projectId = Number(params.id);

  const [project, setProject] = useState<ProjectStats | null>(null);
  const [status, setStatus] = useState<PipelineStatus | null>(null);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [world, setWorld] = useState<WorldSetting[]>([]);
  const [shots, setShots] = useState<ShotItem[]>([]);
  const [video, setVideo] = useState<Video | null>(null);
  const [tab, setTab] = useState<Tab>("chapters");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const refreshData = useCallback(async () => {
    const [p, ch, cr, w, sh, v] = await Promise.all([
      api.getProject(projectId),
      api.listChapters(projectId),
      api.listCharacters(projectId),
      api.listWorld(projectId),
      api.listShots(projectId),
      api.getVideo(projectId),
    ]);
    setProject(p);
    setChapters(ch);
    setCharacters(cr);
    setWorld(w);
    setShots(sh);
    setVideo(v);
  }, [projectId]);

  const refreshStatus = useCallback(async () => {
    const s = await api.pipelineStatus(projectId);
    setStatus(s);
    return s;
  }, [projectId]);

  useEffect(() => {
    if (!projectId) return;
    refreshData().catch((e) => setError((e as Error).message));
    refreshStatus().catch(() => {});
  }, [projectId, refreshData, refreshStatus]);

  // 當 pipeline 執行中時輪詢進度
  useEffect(() => {
    const isProcessing = (st?: string) =>
      st === "processing" || st === "generating";
    const running =
      isProcessing(status?.project_status) ||
      status?.stages.some((j) => j.status === "running");
    if (running && !pollRef.current) {
      pollRef.current = setInterval(async () => {
        const s = await refreshStatus();
        const stillRunning =
          isProcessing(s.project_status) ||
          s.stages.some((j) => j.status === "running");
        if (!stillRunning && pollRef.current) {
          clearInterval(pollRef.current);
          pollRef.current = null;
          await refreshData();
        }
      }, 1500);
    }
    return () => {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
    };
  }, [status, refreshStatus, refreshData]);

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      await api.uploadNovel(projectId, file);
      await refreshData();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }

  async function onRun() {
    setBusy(true);
    setError("");
    try {
      await api.runPipeline(projectId);
      await refreshStatus();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!project) {
    return <p className="text-slate-400">載入中…</p>;
  }

  const hasNovel = project.has_novel || project.chapter_count > 0;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <Link href="/" className="text-sm text-indigo-400 hover:underline">
            ← 返回專案列表
          </Link>
          <h1 className="mt-1 text-2xl font-semibold text-white">
            {project.name}
          </h1>
          <p className="text-sm text-slate-400">
            狀態：{project.status} · {project.chapter_count} 章 ·{" "}
            {project.scene_count} 場景 · {project.shot_count} 分鏡 ·{" "}
            {project.character_count} 角色
          </p>
        </div>
      </div>

      {error && (
        <p className="rounded-lg border border-red-800 bg-red-950/50 px-4 py-2 text-sm text-red-300">
          {error}
        </p>
      )}

      {/* 上傳與執行 */}
      <section className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <h2 className="mb-2 font-medium text-white">1. 上傳小說</h2>
          <p className="mb-3 text-sm text-slate-400">
            支援 .txt / .md / .markdown。
          </p>
          <input
            type="file"
            accept=".txt,.md,.markdown"
            onChange={onUpload}
            disabled={busy}
            className="block w-full text-sm text-slate-300 file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-600 file:px-4 file:py-2 file:text-sm file:font-medium file:text-white hover:file:bg-indigo-500"
          />
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <h2 className="mb-2 font-medium text-white">2. 執行 Pipeline</h2>
          <p className="mb-3 text-sm text-slate-400">
            自動拆章→分鏡→生圖→旁白→合成影片（mock）。
          </p>
          <button
            onClick={onRun}
            disabled={busy || !hasNovel}
            className="rounded-lg bg-emerald-600 px-5 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:cursor-not-allowed disabled:bg-slate-700"
          >
            {busy ? "處理中…" : "開始生成"}
          </button>
          {!hasNovel && (
            <p className="mt-2 text-xs text-amber-400">請先上傳小說。</p>
          )}
        </div>
      </section>

      {/* 進度 */}
      {status && (
        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-medium text-white">Pipeline 進度</h2>
            <span className="text-sm text-slate-400">
              總進度 {status.overall_progress}%
            </span>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {status.stages.map((j) => (
              <div key={j.stage} className="text-sm">
                <div className="mb-1 flex items-center justify-between">
                  <span className="text-slate-300">
                    {STAGE_LABELS[j.stage] ?? j.stage}
                  </span>
                  <StatusBadge status={j.status} />
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className={`h-full rounded-full ${
                      j.status === "failed"
                        ? "bg-red-500"
                        : "bg-indigo-500"
                    }`}
                    style={{ width: `${j.progress}%` }}
                  />
                </div>
                {j.message && (
                  <p className="mt-0.5 text-xs text-slate-500">{j.message}</p>
                )}
                {j.error && (
                  <p className="mt-0.5 text-xs text-red-400">{j.error}</p>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 結果 tabs */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50">
        <div className="flex flex-wrap gap-1 border-b border-slate-800 p-2">
          {(
            [
              ["chapters", `章節 (${chapters.length})`],
              ["characters", `角色 (${characters.length})`],
              ["world", `世界觀 (${world.length})`],
              ["shots", `分鏡 (${shots.length})`],
              ["video", "影片"],
            ] as [Tab, string][]
          ).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setTab(key)}
              className={`rounded-lg px-4 py-1.5 text-sm ${
                tab === key
                  ? "bg-indigo-600 text-white"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="p-5">
          {tab === "chapters" && <ChapterList chapters={chapters} />}
          {tab === "characters" && <CharacterList characters={characters} />}
          {tab === "world" && <WorldList world={world} />}
          {tab === "shots" && <ShotGallery shots={shots} />}
          {tab === "video" && <VideoView video={video} />}
        </div>
      </section>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    pending: "bg-slate-700 text-slate-300",
    running: "bg-amber-600 text-white",
    done: "bg-emerald-600 text-white",
    failed: "bg-red-600 text-white",
  };
  const labels: Record<string, string> = {
    pending: "待處理",
    running: "執行中",
    done: "完成",
    failed: "失敗",
  };
  return (
    <span
      className={`rounded-full px-2 py-0.5 text-xs ${
        map[status] ?? "bg-slate-700"
      }`}
    >
      {labels[status] ?? status}
    </span>
  );
}

function ChapterList({ chapters }: { chapters: Chapter[] }) {
  if (chapters.length === 0)
    return <p className="text-slate-400">尚無章節，執行 pipeline 後產生。</p>;
  return (
    <ul className="space-y-2">
      {chapters.map((c) => (
        <li
          key={c.id}
          className="rounded-lg border border-slate-800 bg-slate-950/50 px-4 py-2 text-sm"
        >
          <span className="text-slate-500">#{c.index + 1}</span>{" "}
          <span className="text-slate-200">{c.title}</span>
        </li>
      ))}
    </ul>
  );
}

function CharacterList({ characters }: { characters: Character[] }) {
  if (characters.length === 0)
    return <p className="text-slate-400">尚無角色資料。</p>;
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {characters.map((c) => (
        <div
          key={c.id}
          className="rounded-lg border border-slate-800 bg-slate-950/50 p-4"
        >
          <h4 className="font-medium text-white">{c.name}</h4>
          <p className="mt-1 text-sm text-slate-400">{c.description}</p>
          {c.appearance && (
            <p className="mt-1 text-xs text-slate-500">外貌：{c.appearance}</p>
          )}
        </div>
      ))}
    </div>
  );
}

function WorldList({ world }: { world: WorldSetting[] }) {
  if (world.length === 0)
    return <p className="text-slate-400">尚無世界觀資料。</p>;
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {world.map((w) => (
        <div
          key={w.id}
          className="rounded-lg border border-slate-800 bg-slate-950/50 p-4"
        >
          <div className="flex items-center gap-2">
            <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
              {w.category}
            </span>
            <h4 className="font-medium text-white">{w.name}</h4>
          </div>
          <p className="mt-1 text-sm text-slate-400">{w.description}</p>
        </div>
      ))}
    </div>
  );
}

function ShotGallery({ shots }: { shots: ShotItem[] }) {
  if (shots.length === 0)
    return <p className="text-slate-400">尚無分鏡，執行 pipeline 後產生。</p>;
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {shots.map((s) => (
        <div
          key={s.id}
          className="overflow-hidden rounded-lg border border-slate-800 bg-slate-950/50"
        >
          {s.image_asset_id ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={api.assetUrl(s.image_asset_id)}
              alt={s.shot_description}
              className="aspect-video w-full object-cover"
            />
          ) : (
            <div className="flex aspect-video w-full items-center justify-center bg-slate-800 text-xs text-slate-500">
              無圖片
            </div>
          )}
          <div className="p-3">
            <p className="text-sm text-slate-300">{s.shot_description}</p>
            <p className="mt-1 text-xs text-slate-500">
              {s.narration_text}
            </p>
            {s.audio_asset_id && (
              <audio
                controls
                src={api.assetUrl(s.audio_asset_id)}
                className="mt-2 w-full"
              />
            )}
            <p className="mt-1 text-xs text-slate-600">
              時長 {s.duration}s
            </p>
          </div>
        </div>
      ))}
    </div>
  );
}

function VideoView({ video }: { video: Video | null }) {
  if (!video)
    return (
      <p className="text-slate-400">尚未合成影片，執行完整 pipeline 後產生。</p>
    );
  return (
    <div className="space-y-3">
      <video
        controls
        src={api.videoUrl(video.id)}
        className="w-full rounded-lg border border-slate-800"
      />
      <p className="text-sm text-slate-400">
        解析度 {video.resolution} · 時長 {video.duration}s
      </p>
      <a
        href={api.videoUrl(video.id)}
        download
        className="inline-block rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
      >
        下載 MP4
      </a>
    </div>
  );
}
