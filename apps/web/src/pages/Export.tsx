import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Film, Play } from "lucide-react";
import { api } from "../lib/api";
import type { ExportRecord } from "../lib/types";
import { useProjects } from "../features/projects/useProjects";
import { useJob } from "../features/jobs/useJob";
import { PageHeader } from "../components/PageHeader";
import { EmptyState } from "../components/EmptyState";
import { ProgressBar } from "../components/ProgressBar";

const ASPECTS = ["9:16", "16:9", "1:1", "4:5"] as const;

export function Export() {
  const projects = useProjects();
  const client = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [aspect, setAspect] = useState<(typeof ASPECTS)[number]>("9:16");
  const [resolution, setResolution] = useState(1080);
  const [fps, setFps] = useState(30);
  const [crf, setCrf] = useState(20);
  const [activeJob, setActiveJob] = useState<string | null>(null);

  useEffect(() => {
    if (!selected && projects.data?.length) setSelected(projects.data[0].id);
  }, [projects.data, selected]);

  const exports = useQuery({
    queryKey: ["exports", selected],
    queryFn: () => api.exports.list(selected ?? ""),
    enabled: Boolean(selected),
  });
  const live = useJob(activeJob);

  const create = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error("Chọn dự án trước");
      return api.exports.create(selected, { aspect, resolution, fps, crf });
    },
    onSuccess: (job) => {
      setActiveJob(job.id);
      client.invalidateQueries({ queryKey: ["exports", selected] });
    },
  });

  useEffect(() => {
    if (live?.type === "succeeded" || live?.type === "failed" || live?.type === "cancelled") {
      client.invalidateQueries({ queryKey: ["exports", selected] });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [live?.type]);

  return (
    <>
      <PageHeader
        title="Export"
        subtitle="Dựng MP4 bằng FFmpeg từ timeline đã lưu. Tiến trình đọc trực tiếp từ FFmpeg; có thể hủy tác vụ."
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

      <section className="mb-6 rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
        <div className="flex flex-wrap items-end gap-4">
          <label className="text-xs text-zinc-400">
            Tỷ lệ
            <select
              value={aspect}
              onChange={(e) => setAspect(e.target.value as (typeof ASPECTS)[number])}
              className="mt-1 block rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-200"
            >
              {ASPECTS.map((value) => <option key={value} value={value}>{value}</option>)}
            </select>
          </label>
          <label className="text-xs text-zinc-400">
            Độ phân giải
            <select
              value={resolution}
              onChange={(e) => setResolution(Number(e.target.value))}
              className="mt-1 block rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-200"
            >
              {[720, 1080, 1440].map((value) => <option key={value} value={value}>{value}p</option>)}
            </select>
          </label>
          <label className="text-xs text-zinc-400">
            FPS
            <select
              value={fps}
              onChange={(e) => setFps(Number(e.target.value))}
              className="mt-1 block rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-200"
            >
              {[24, 25, 30].map((value) => <option key={value} value={value}>{value}</option>)}
            </select>
          </label>
          <label className="text-xs text-zinc-400">
            CRF (càng thấp càng nét)
            <input
              type="number" min={16} max={30} value={crf}
              onChange={(e) => setCrf(Number(e.target.value))}
              className="mt-1 block w-24 rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-200"
            />
          </label>
          <button
            disabled={!selected || create.isPending}
            onClick={() => create.mutate()}
            className="flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-500 disabled:opacity-40"
          >
            <Play size={15} /> {create.isPending ? "Đang dựng" : "Export video"}
          </button>
        </div>
        {create.error && <p className="mt-3 text-xs text-red-400">{create.error.message}</p>}
        {live && live.type !== "succeeded" && (
          <div className="mt-4 max-w-xl">
            <ProgressBar value={live.progress ?? 0} label={live.message} />
          </div>
        )}
      </section>

      <h2 className="mb-3 text-sm font-medium">Bản đã xuất</h2>
      {exports.data?.length ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {exports.data.map((record: ExportRecord) => {
            let settings: Record<string, unknown> = {};
            try { settings = JSON.parse(record.settings_json); } catch { settings = {}; }
            return (
              <article key={record.id} className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
                {settings.status === "succeeded" && record.path ? (
                  <video controls className="aspect-video w-full rounded-lg bg-black" src={`/media/${record.path}`} />
                ) : (
                  <div className="flex aspect-video items-center justify-center rounded-lg bg-red-950/20 px-4 text-center text-xs text-red-300">
                    {String(settings.error ?? "Export không hoàn tất")}
                  </div>
                )}
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-500">
                  <span>
                    {String(settings.aspect ?? "—")} · {String(settings.width ?? "?")}×{String(settings.height ?? "?")} ·
                    {" "}{String(settings.fps ?? "?")}fps · {String(settings.duration_sec ?? "?")}s
                  </span>
                  <span className={settings.status === "succeeded" ? "text-emerald-400" : "text-red-400"}>
                    {String(settings.status ?? "unknown")}
                  </span>
                  {settings.status === "succeeded" && record.path && (
                    <a
                      href={`/media/${record.path}`}
                      download
                      className="flex items-center gap-1 text-emerald-400 hover:text-emerald-300"
                    >
                      <Download size={14} /> Tải xuống
                    </a>
                  )}
                </div>
                <div className="mt-1 text-[10px] text-zinc-600">
                  phụ đề: {String(settings.subtitle_source ?? "none")} · nhạc: {String(settings.music_status ?? "none")}
                </div>
              </article>
            );
          })}
        </div>
      ) : (
        <EmptyState icon={<Film size={24} />} title="Chưa có video xuất" description="Bấm “Export video” để FFmpeg dựng file MP4 từ timeline hiện tại." />
      )}
    </>
  );
}
