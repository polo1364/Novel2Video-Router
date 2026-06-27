"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { Project } from "@/lib/types";

const STATUS_LABELS: Record<string, string> = {
  pending: "待處理",
  processing: "處理中",
  completed: "完成",
  failed: "失敗",
  // 舊資料相容
  created: "待處理",
  uploaded: "待處理",
  generating: "處理中",
  done: "完成",
};

export default function HomePage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    try {
      setProjects(await api.listProjects());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function onCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    try {
      await api.createProject(name.trim(), desc.trim());
      setName("");
      setDesc("");
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function onDelete(id: number) {
    if (!confirm("確定刪除此專案？")) return;
    await api.deleteProject(id);
    await load();
  }

  return (
    <div className="space-y-8">
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
        <h1 className="mb-1 text-xl font-semibold text-white">建立新專案</h1>
        <p className="mb-4 text-sm text-slate-400">
          建立專案後上傳小說，即可執行 mock pipeline 產生測試影片。
        </p>
        <form onSubmit={onCreate} className="flex flex-col gap-3 sm:flex-row">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="專案名稱"
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm outline-none focus:border-indigo-500"
          />
          <input
            value={desc}
            onChange={(e) => setDesc(e.target.value)}
            placeholder="描述（可選）"
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm outline-none focus:border-indigo-500"
          />
          <button
            type="submit"
            className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-medium text-white hover:bg-indigo-500"
          >
            建立
          </button>
        </form>
      </section>

      {error && (
        <p className="rounded-lg border border-red-800 bg-red-950/50 px-4 py-2 text-sm text-red-300">
          {error}
        </p>
      )}

      <section>
        <h2 className="mb-4 text-lg font-semibold text-white">專案列表</h2>
        {loading ? (
          <p className="text-slate-400">載入中…</p>
        ) : projects.length === 0 ? (
          <p className="text-slate-400">尚無專案，先建立一個吧。</p>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {projects.map((p) => (
              <div
                key={p.id}
                className="flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-900/50 p-5 transition hover:border-indigo-600"
              >
                <div>
                  <div className="mb-2 flex items-center justify-between">
                    <h3 className="font-medium text-white">{p.name}</h3>
                    <span className="rounded-full bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
                      {STATUS_LABELS[p.status] ?? p.status}
                    </span>
                  </div>
                  <p className="mb-4 line-clamp-2 text-sm text-slate-400">
                    {p.description || "（無描述）"}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <Link
                    href={`/projects/${p.id}`}
                    className="rounded-lg bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-500"
                  >
                    開啟
                  </Link>
                  <button
                    onClick={() => onDelete(p.id)}
                    className="text-sm text-slate-500 hover:text-red-400"
                  >
                    刪除
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
