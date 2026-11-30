import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  FolderOpen,
  Heart,
  PlayCircle,
  Search,
  Sparkles,
  Video,
} from "lucide-react";
import { api } from "../lib/api";
import type { Clip, ClipFeatures, Media } from "../lib/types";
import { useProjects } from "../features/projects/useProjects";
import { useJob } from "../features/jobs/useJob";
import { PageHeader } from "../components/PageHeader";
import { EmptyState } from "../components/EmptyState";
import { ProgressBar } from "../components/ProgressBar";

interface Meta {
  duration_sec?: number;
  fps?: number;
  width?: number;
  height?: number;
  aspect?: string;
  scene_count?: number;
}

function featuresOf(clip: Clip): ClipFeatures {
  try {
    return JSON.parse(clip.features_json) as ClipFeatures;
  } catch {
    return {} as ClipFeatures;
  }
}

export function Assets() {
  const projects = useProjects();
  const client = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [favoriteOnly, setFavoriteOnly] = useState(false);
  const [activeJob, setActiveJob] = useState<string | null>(null);
  const [preview, setPreview] = useState<Clip | null>(null);

  useEffect(() => {
    if (!selected && projects.data?.length) setSelected(projects.data[0].id);
  }, [projects.data, selected]);

  const assets = useQuery({
    queryKey: ["assets", selected],
    queryFn: () => api.assets(selected ?? ""),
    enabled: Boolean(selected),
    refetchInterval: 8000,
  });
  const clips = useQuery({
    queryKey: ["clips", selected, search, favoriteOnly],
    queryFn: () => api.clips.list(selected ?? "", search, favoriteOnly),
    enabled: Boolean(selected),
  });
  const live = useJob(activeJob);

  const refresh = () => {
    client.invalidateQueries({ queryKey: ["clips", selected] });
    client.invalidateQueries({ queryKey: ["jobs", selected] });
    client.invalidateQueries({ queryKey: ["assets", selected] });
  };

  const analyze = useMutation({
    mutationFn: (assetIds?: string[]) => {
      if (!selected) throw new Error("Chọn dự án trước");
      return api.clips.analyze(selected, assetIds);
    },
    onSuccess: (jobs) => {
      setActiveJob(jobs[0]?.id ?? null);
      refresh();
    },
  });

  const toggleFavorite = useMutation({
    mutationFn: (clip: Clip) => api.clips.patch(clip.id, { favorite: !clip.favorite }),
    onSuccess: refresh,
  });

  const buildProxy = useMutation({
    mutationFn: (clip: Clip) => api.clips.proxy(clip.id),
    onSuccess: (job) => {
      setActiveJob(job.id);
      refresh();
    },
  });

  useEffect(() => {
    if (live?.type === "succeeded" || live?.type === "failed" || live?.type === "cancelled") refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [live?.type]);

  const error = analyze.error?.message ?? toggleFavorite.error?.message ?? buildProxy.error?.message ?? null;

  return (
    <>
      <PageHeader
        title="Thư viện nguyên liệu"
        subtitle="Tách cảnh thật bằng OpenCV. Mỗi clip có thumbnail, điểm chất lượng heuristic và xem trước 480p do FFmpeg tạo."
        actions={
          <button
            disabled={!selected || !assets.data?.length || analyze.isPending}
            onClick={() => analyze.mutate()}
            className="flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-500 disabled:opacity-40"
          >
            <Sparkles size={15} /> {analyze.isPending ? "Đang tách cảnh" : "Tách cảnh tất cả"}
          </button>
        }
      />

      {projects.data && projects.data.length > 1 && (
        <select
          value={selected ?? ""}
          onChange={(e) => setSelected(e.target.value)}
          className="mb-4 rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm"
        >
          {projects.data.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      )}
      {error && <p className="mb-4 rounded-lg bg-red-950/40 p-2 text-xs text-red-300">{error}</p>}
      {live && live.type !== "succeeded" && (
        <div className="mb-5 rounded-lg border border-zinc-800 bg-zinc-950/60 p-3">
          <ProgressBar value={live.progress ?? 0} label={live.message} />
        </div>
      )}

      <section className="mb-6 rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-medium"><Video size={16} /> File đã nạp</h2>
        {assets.data?.length ? (
          <div className="grid gap-2 sm:grid-cols-2">
            {assets.data.map((asset: Media) => {
              const meta: Meta = asset.metadata_json ? JSON.parse(asset.metadata_json) : {};
              return (
                <div key={asset.id} className="flex items-center justify-between gap-3 rounded-lg bg-zinc-950/60 px-3 py-2 text-xs">
                  <div className="min-w-0">
                    <div className="truncate text-zinc-300">{asset.original_name}</div>
                    <div className="mt-0.5 text-zinc-600">
                      {(asset.size_bytes / 1048576).toFixed(1)} MB · {meta.duration_sec ?? "?"}s · {meta.scene_count != null ? `${meta.scene_count} cảnh` : "chưa tách"}
                    </div>
                  </div>
                  <button
                    disabled={analyze.isPending}
                    onClick={() => analyze.mutate([asset.id])}
                    className="shrink-0 rounded border border-zinc-700 px-2 py-1 text-zinc-400 hover:border-emerald-600 hover:text-emerald-400 disabled:opacity-40"
                  >
                    Tách
                  </button>
                </div>
              );
            })}
          </div>
        ) : (
          <EmptyState title="Chưa có nguyên liệu" description="Nạp video trong Dashboard rồi quay lại trang này." />
        )}
      </section>

      <section>
        <div className="mb-3 flex flex-wrap items-center gap-3">
          <h2 className="text-sm font-medium">Các cảnh đã tách</h2>
          <div className="relative ml-auto">
            <Search size={14} className="absolute left-2.5 top-2.5 text-zinc-600" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Tìm tên file / caption / category"
              className="w-64 rounded-lg border border-zinc-700 bg-zinc-950 py-2 pl-8 pr-3 text-xs outline-none focus:border-emerald-600"
            />
          </div>
          <button
            onClick={() => setFavoriteOnly((value) => !value)}
            className={`flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs ${favoriteOnly ? "border-rose-700 text-rose-400" : "border-zinc-700 text-zinc-400"}`}
          >
            <Heart size={14} fill={favoriteOnly ? "currentColor" : "none"} /> Yêu thích
          </button>
        </div>

        {clips.data?.length ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {clips.data.map((clip) => {
              const f = featuresOf(clip);
              return (
                <article key={clip.id} className="overflow-hidden rounded-xl border border-zinc-800 bg-zinc-900/40">
                  <div className="relative aspect-video bg-zinc-950">
                    {clip.thumbnail ? (
                      <img src={`/media/${clip.thumbnail}`} alt={clip.asset_name} className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full items-center justify-center text-xs text-zinc-700">Không có thumbnail</div>
                    )}
                    <span className="absolute bottom-2 left-2 rounded bg-black/70 px-2 py-0.5 font-mono text-[10px] text-zinc-200">
                      {clip.start_sec.toFixed(1)}–{clip.end_sec.toFixed(1)}s
                    </span>
                    <button
                      onClick={() => toggleFavorite.mutate(clip)}
                      className={`absolute right-2 top-2 rounded-full bg-black/60 p-1.5 ${clip.favorite ? "text-rose-400" : "text-zinc-400 hover:text-rose-400"}`}
                      title="Đánh dấu yêu thích"
                    >
                      <Heart size={14} fill={clip.favorite ? "currentColor" : "none"} />
                    </button>
                  </div>
                  <div className="space-y-2 p-3 text-xs">
                    <div className="truncate font-medium text-zinc-200">{clip.asset_name}</div>
                    <div className="flex flex-wrap gap-1.5">
                      <span className="rounded bg-zinc-800 px-2 py-0.5 text-zinc-400">{f.category ?? "—"}</span>
                      <span className="rounded bg-zinc-800 px-2 py-0.5 text-zinc-400">{f.angle_proxy ?? "—"}</span>
                      <span className="rounded bg-zinc-800 px-2 py-0.5 text-zinc-400">{f.motion?.type ?? "—"}</span>
                      <span className="rounded bg-zinc-800 px-2 py-0.5 text-zinc-400">chất lượng {clip.quality_score ?? "—"}</span>
                    </div>
                    <p className={clip.caption ? "text-zinc-300" : "text-zinc-600"}>
                      {clip.caption ?? `AI: ${f.ai_status ?? "—"}`}
                    </p>
                    {clip.proxy_path ? (
                      <button
                        onClick={() => setPreview(clip)}
                        className="flex items-center gap-1.5 text-emerald-400 hover:text-emerald-300"
                      >
                        <PlayCircle size={14} /> Xem trước 480p
                      </button>
                    ) : (
                      <button
                        disabled={buildProxy.isPending || Boolean(live && live.type !== "succeeded")}
                        onClick={() => buildProxy.mutate(clip)}
                        className="flex items-center gap-1.5 text-zinc-500 hover:text-emerald-400 disabled:opacity-40"
                      >
                        <PlayCircle size={14} /> Tạo video xem trước
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        ) : (
          <EmptyState
            icon={<FolderOpen size={24} />}
            title="Chưa có cảnh nào"
            description="Bấm “Tách cảnh tất cả” để OpenCV đọc frame thật và tạo thumbnail cho từng đoạn."
          />
        )}
      </section>

      {preview && preview.proxy_path && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-6"
          onClick={() => setPreview(null)}
        >
          <div className="w-full max-w-3xl rounded-xl border border-zinc-800 bg-zinc-900 p-4" onClick={(e) => e.stopPropagation()}>
            <div className="mb-3 flex items-center justify-between text-sm">
              <span className="text-zinc-300">{preview.asset_name} · {preview.start_sec.toFixed(1)}–{preview.end_sec.toFixed(1)}s</span>
              <button onClick={() => setPreview(null)} className="text-zinc-500 hover:text-zinc-200">Đóng</button>
            </div>
            <video controls autoPlay className="w-full rounded-lg bg-black" src={`/media/${preview.proxy_path}`} />
          </div>
        </div>
      )}
    </>
  );
}
