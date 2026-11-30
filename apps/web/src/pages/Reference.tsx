import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Film, Play } from "lucide-react";
import { api } from "../lib/api";
import { useProjects } from "../features/projects/useProjects";
import { useJob } from "../features/jobs/useJob";
import { PageHeader } from "../components/PageHeader";
import { EmptyState } from "../components/EmptyState";
import { ProgressBar } from "../components/ProgressBar";

export function Reference() {
  const projects = useProjects();
  const client = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [activeJob, setActiveJob] = useState<string | null>(null);

  useEffect(() => {
    if (!selected && projects.data?.length) setSelected(projects.data[0].id);
  }, [projects.data, selected]);

  const references = useQuery({
    queryKey: ["reference", selected],
    queryFn: () => api.reference.list(selected ?? ""),
    enabled: Boolean(selected),
  });
  const analysis = useQuery({
    queryKey: ["analysis", selected],
    queryFn: () => api.reference.analysis(selected ?? ""),
    enabled: Boolean(selected),
  });
  const live = useJob(activeJob);

  const analyze = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error("Chọn dự án trước");
      return api.reference.analyze(selected);
    },
    onSuccess: (job) => {
      setActiveJob(job.id);
      client.invalidateQueries({ queryKey: ["analysis", selected] });
    },
  });

  useEffect(() => {
    if (live?.type === "succeeded") client.invalidateQueries({ queryKey: ["analysis", selected] });
  }, [live?.type, client, selected]);

  const data = analysis.data;

  return (
    <>
      <PageHeader
        title="Video mẫu & Phân tích"
        subtitle="Storyboard được tạo từ frame và âm thanh thật. AI chỉ bổ sung khi bạn bật provider."
        actions={
          <button
            disabled={!selected || !references.data?.length || analyze.isPending}
            onClick={() => analyze.mutate()}
            className="flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-500 disabled:opacity-40"
          >
            <Play size={15} /> {analyze.isPending ? "Đang phân tích" : "Phân tích video"}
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

      {!references.data?.length && (
        <EmptyState icon={<Film size={24} />} title="Chưa có video mẫu" description="Nạp video mẫu trong Dashboard để bắt đầu." />
      )}

      {analyze.error && <p className="mb-4 text-xs text-red-400">{analyze.error.message}</p>}
      {live && live.type !== "succeeded" && (
        <div className="mb-5 rounded-lg border border-zinc-800 bg-zinc-950/60 p-3">
          <ProgressBar value={live.progress ?? 0} label={live.message} />
        </div>
      )}

      {data ? (
        <div className="space-y-6">
          <section className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[
              ["Thời lượng", `${data.meta.duration_sec.toFixed(2)}s`],
              ["FPS", data.meta.fps ?? "—"],
              ["Độ phân giải", `${data.meta.width}×${data.meta.height}`],
              ["Tỷ lệ", data.meta.aspect ?? "—"],
              ["Số cảnh", String(data.scenes.length)],
              ["Âm thanh", data.audio.sound_type_proxy],
            ].map(([label, value]) => (
              <div key={label} className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-3">
                <div className="text-[10px] uppercase tracking-wider text-zinc-500">{label}</div>
                <div className="mt-1 text-sm text-zinc-200">{value}</div>
              </div>
            ))}
          </section>

          <section className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
            <h2 className="mb-3 text-sm font-medium">Cấu trúc video</h2>
            <div className="flex flex-wrap gap-2">
              {data.stages.map((stage) => (
                <span key={stage.name} className="rounded-full border border-zinc-700 bg-zinc-950 px-3 py-1 text-xs text-zinc-300">
                  <span className="text-emerald-400">{stage.name}</span>
                  <span className="ml-2 text-zinc-500">{stage.start.toFixed(1)}–{stage.end.toFixed(1)}s · {stage.scene_ids.length} cảnh</span>
                </span>
              ))}
            </div>
            <p className="mt-3 text-[11px] text-zinc-500">
              Nguồn: image={data.sources.visual ?? "—"} · audio={data.sources.audio ?? "—"} · AI={data.sources.ai ?? "—"} ·
              transcript={data.audio.transcript_status}
            </p>
          </section>

          <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {data.scenes.map((scene) => (
              <article key={scene.id} className="overflow-hidden rounded-xl border border-zinc-800 bg-zinc-900/40">
                {scene.evidence_frame && (
                  <img src={`/media/${scene.evidence_frame}`} alt={`Cảnh ${scene.index}`} className="aspect-video w-full object-cover" />
                )}
                <div className="space-y-2 p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-zinc-200">#{scene.index} · {scene.stage ?? "—"}</span>
                    <span className="text-zinc-500">{scene.start.toFixed(1)}–{scene.end.toFixed(1)}s</span>
                  </div>
                  <div className="text-zinc-500">
                    Vào cảnh: {scene.transition_in} · chuyển động: {scene.motion.type}
                    {scene.motion.zoom_ratio ? ` (zoom ${scene.motion.zoom_ratio})` : ""}
                  </div>
                  {scene.caption ? <p className="text-zinc-300">“{scene.caption}”</p> : (
                    <p className="text-zinc-600">Chưa có mô tả AI — {scene.ai_status}</p>
                  )}
                  {scene.actions?.length ? <p className="text-zinc-500">Hành động: {scene.actions.join(", ")}</p> : null}
                  {scene.on_screen_text ? <p className="text-zinc-500">Chữ trên màn hình: {scene.on_screen_text}</p> : null}
                </div>
              </article>
            ))}
          </section>

          {data.audio.transcript?.length ? (
            <section className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
              <h2 className="mb-3 text-sm font-medium">Lời thoại</h2>
              <div className="space-y-1 text-xs text-zinc-400">
                {data.audio.transcript.map((line, i) => (
                  <p key={i}><span className="mr-2 font-mono text-zinc-600">{line.start?.toFixed(1)}s</span>{line.text}</p>
                ))}
              </div>
            </section>
          ) : null}
        </div>
      ) : (
        !live && <EmptyState title="Chưa có phân tích" description="Bấm “Phân tích video” để tạo storyboard từ video mẫu đã nạp." />
      )}
    </>
  );
}
