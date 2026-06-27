import type {
  Chapter,
  Character,
  Novel,
  PipelineStatus,
  Project,
  ProjectStats,
  ShotItem,
  Video,
  WorldSetting,
} from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body && !(init.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = data.detail ?? detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  assetUrl: (id: number) => `${API_BASE}/api/assets/${id}/file`,
  videoUrl: (id: number) => `${API_BASE}/api/videos/${id}/file`,

  listProjects: () => req<Project[]>("/api/projects"),
  getProject: (id: number) => req<ProjectStats>(`/api/projects/${id}`),
  createProject: (name: string, description: string) =>
    req<Project>("/api/projects", {
      method: "POST",
      body: JSON.stringify({ name, description }),
    }),
  deleteProject: (id: number) =>
    req<{ ok: boolean }>(`/api/projects/${id}`, { method: "DELETE" }),

  getNovel: (id: number) => req<Novel | null>(`/api/projects/${id}/novel`),
  uploadNovel: (id: number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<Novel>(`/api/projects/${id}/novel`, {
      method: "POST",
      body: fd,
    });
  },

  listChapters: (id: number) =>
    req<Chapter[]>(`/api/projects/${id}/chapters`),
  listCharacters: (id: number) =>
    req<Character[]>(`/api/projects/${id}/characters`),
  listWorld: (id: number) =>
    req<WorldSetting[]>(`/api/projects/${id}/world`),
  listShots: (id: number) => req<ShotItem[]>(`/api/projects/${id}/shots`),
  getVideo: (id: number) => req<Video | null>(`/api/projects/${id}/video`),

  runPipeline: (id: number) =>
    req<{ started: boolean }>(`/api/projects/${id}/pipeline/run`, {
      method: "POST",
    }),
  pipelineStatus: (id: number) =>
    req<PipelineStatus>(`/api/projects/${id}/pipeline/status`),
};
