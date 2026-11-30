import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, RotateCcw, Sparkles, X } from "lucide-react";
import { api } from "../lib/api";
import type { MatchCandidate, MatchScene } from "../lib/types";
import { useProjects } from "../features/projects/useProjects";
import { useJob } from "../features/jobs/useJob";
import { PageHeader } from "../components/PageHeader";
import { EmptyState } from "../components/EmptyState";
import { ProgressBar } from "../components/ProgressBar";

const STATUS_LABEL: Record<MatchScene["decision"], string> = {
  pending: "Chưa duyệt",
  approved: "Đã duyệt",
  rejected: "Đã loại",
  replaced: "Đã thay cảnh",
};

function CandidateCard({
  candidate,
  selected,
  onSelect,
}: {
  candidate: MatchCandidate;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      onClick={onSelect}
      className={`flex w-full gap-3 rounded-lg border p-2 text-left transition-colors ${
        selected ? "border-emerald-600 bg-emerald-950/20" : "border-zinc-800 hover:border-zinc-600"
      }`}
    >
      <div className="h-14 w-24 shrink-0 overflow-hidden rounded bg-zinc-950">
        {candidate.thumbnail ? (
          <img src={`/media/${candidate.thumbnail}`} alt="" className="h-full w-full object-cover" />
        ) : null}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-2 text-xs">
          <span className="truncate text-zinc-300">{candidate.asset_name}</span>
          <span className="font-mono text-emerald-400">{candidate.score.toFixed(3)}</span>
        </div>
        <div className="mt-1 text-[10px] text-zinc-600">
          {candidate.start_sec.toFixed(1)}–{candidate.end_sec.toFixed(1)}s · {candidate.category ?? "—"}
          {candidate.caption ? ` · ${candidate.caption}` : ""}
        </div>
        <div className="mt-1.5"><ProgressBar value={candidate.score} /></div>
      </div>
    </button>
  );
}

export function Matching() {
  const projects = useProjects();
  const client = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [activeJob, setActiveJob] = useState<string | null>(null);

  useEffect(() => {
    if (!selected && projects.data?.length) setSelected(projects.data[0].id);
  }, [projects.data, selected]);

  const plan = useQuery({
    queryKey: ["matching", selected],
    queryFn: () => api.matching.get(selected ?? ""),
    enabled: Boolean(selected),
  });
  const live = useJob(activeJob);

  const create = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error("Chọn dự án trước");
      return api.matching.create(selected);
    },
    onSuccess: (job) => {
      setActiveJob(job.id);
      client.invalidateQueries({ queryKey: ["matching", selected] });
    },
  });

  const decide = useMutation({
    mutationFn: (args: { sceneId: string; decision: string; clipId?: string }) => {
      if (!plan.data) throw new Error("Chưa có bản so khớp");
      return api.matching.decide(plan.data.id, args.sceneId, args.decision, args.clipId);
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ["matching", selected] }),
  });

  useEffect(() => {
    if (live?.type === "succeeded" || live?.type === "failed" || live?.type === "cancelled") {
      client.invalidateQueries({ queryKey: ["matching", selected] });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [live?.type]);

  const data = plan.data?.plan;
  const error = create.error?.message ?? decide.error?.message ?? null;

  return (
    <>
      <PageHeader
        title="AI Matching"
        subtitle="Mỗi cảnh mẫu được chấm điểm với mọi clip nguyên liệu. Bạn có thể duyệt, loại hoặc thay cảnh thủ công."
        actions={
          <button
            disabled={!selected || create.isPending}
            onClick={() => create.mutate()}
            className="flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-500 disabled:opacity-40"
          >
            <Sparkles size={15} /> {create.isPending ? "Đang so khớp" : "Tạo bản matching"}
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

      {data ? (
        <div className="space-y-5">
          <section className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4 text-xs text-zinc-500">
            <div className="flex flex-wrap gap-x-6 gap-y-1">
              <span>Nguồn điểm: <span className="text-zinc-200">{data.source}</span></span>
              <span>Embedding: <span className="text-zinc-200">{data.embedding_status}</span></span>
              <span>Cảnh: {data.scene_count} · Clip: {data.clip_count}</span>
              <span>Tạo lúc: {data.generated_at}</span>
            </div>
            <p className="mt-2 text-[11px]">
              Trọng số: {Object.entries(data.weights).map(([key, value]) => `${key}=${value}`).join(" · ")}
            </p>
          </section>

          {data.scenes.map((scene) => {
            const selectedCandidate = scene.candidates.find((item) => item.clip_id === scene.selected_clip_id);
            return (
              <section key={scene.scene_id} className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
                  <div className="text-sm text-zinc-200">
                    <span className="mr-2 font-medium">#{scene.index}</span>
                    <span className="mr-2 rounded bg-zinc-800 px-2 py-0.5 text-[10px] text-zinc-400">{scene.stage ?? "—"}</span>
                    <span className="text-xs text-zinc-500">{scene.start.toFixed(1)}–{scene.end.toFixed(1)}s</span>
                  </div>
                  <span className={`rounded-full px-2.5 py-1 text-[10px] ${
                    scene.decision === "approved" ? "bg-emerald-950 text-emerald-400" :
                    scene.decision === "rejected" ? "bg-red-950 text-red-400" :
                    scene.decision === "replaced" ? "bg-amber-950 text-amber-400" : "bg-zinc-800 text-zinc-400"
                  }`}>
                    {STATUS_LABEL[scene.decision]}
                  </span>
                </div>

                <div className="grid gap-4 lg:grid-cols-[220px_1fr]">
                  <div>
                    <div className="aspect-video overflow-hidden rounded-lg bg-zinc-950">
                      {scene.evidence_frame ? (
                        <img src={`/media/${scene.evidence_frame}`} alt="" className="h-full w-full object-cover" />
                      ) : null}
                    </div>
                    <p className="mt-2 text-[10px] leading-relaxed text-zinc-600">{scene.scene_text}</p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      <button
                        disabled={decide.isPending}
                        onClick={() => decide.mutate({ sceneId: scene.scene_id, decision: "approved" })}
                        className="flex items-center gap-1 rounded border border-emerald-800 px-2 py-1 text-[10px] text-emerald-400 hover:bg-emerald-950/40 disabled:opacity-40"
                      >
                        <Check size={12} /> Duyệt
                      </button>
                      <button
                        disabled={decide.isPending}
                        onClick={() => decide.mutate({ sceneId: scene.scene_id, decision: "rejected" })}
                        className="flex items-center gap-1 rounded border border-red-900 px-2 py-1 text-[10px] text-red-400 hover:bg-red-950/40 disabled:opacity-40"
                      >
                        <X size={12} /> Loại
                      </button>
                      {scene.decision !== "pending" && (
                        <button
                          disabled={decide.isPending}
                          onClick={() => decide.mutate({ sceneId: scene.scene_id, decision: "approved" })}
                          className="flex items-center gap-1 rounded border border-zinc-700 px-2 py-1 text-[10px] text-zinc-400 hover:text-zinc-200 disabled:opacity-40"
                        >
                          <RotateCcw size={12} /> Reset
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    {selectedCandidate ? (
                      <p className="mb-2 text-xs text-emerald-400">
                        Đang dùng: {selectedCandidate.asset_name} · {selectedCandidate.start_sec.toFixed(1)}–{selectedCandidate.end_sec.toFixed(1)}s
                      </p>
                    ) : (
                      <p className="mb-2 text-xs text-zinc-500">Chưa chọn clip cho cảnh này.</p>
                    )}
                    {scene.candidates.map((candidate) => (
                      <CandidateCard
                        key={candidate.clip_id}
                        candidate={candidate}
                        selected={candidate.clip_id === scene.selected_clip_id}
                        onSelect={() => decide.mutate({
                          sceneId: scene.scene_id,
                          decision: "replaced",
                          clipId: candidate.clip_id,
                        })}
                      />
                    ))}
                  </div>
                </div>
              </section>
            );
          })}
        </div>
      ) : (
        !live && (
          <EmptyState
            title="Chưa có bản matching"
            description="Cần phân tích video mẫu (GĐ2) và tách cảnh nguyên liệu (GĐ3), sau đó bấm “Tạo bản matching”."
          />
        )
      )}
    </>
  );
}
