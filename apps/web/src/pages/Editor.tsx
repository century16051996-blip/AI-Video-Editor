import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Clapperboard, Save, Trash2 } from "lucide-react";
import { api } from "../lib/api";
import type { EditItem } from "../lib/types";
import { useProjects } from "../features/projects/useProjects";
import { PageHeader } from "../components/PageHeader";
import { EmptyState } from "../components/EmptyState";

function parseSubtitles(raw: string): Array<{ start: number; end: number; text: string }> {
  return raw
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [start, end, ...rest] = line.split(",");
      const text = rest.join(",").trim();
      const a = Number(start);
      const b = Number(end);
      if (!Number.isFinite(a) || !Number.isFinite(b) || b <= a || !text) {
        throw new Error(`Dòng phụ đề không hợp lệ: ${line}`);
      }
      return { start: a, end: b, text };
    });
}

export function Editor() {
  const projects = useProjects();
  const client = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [items, setItems] = useState<EditItem[]>([]);
  const [subtitleLines, setSubtitleLines] = useState("");
  const [subtitleEnabled, setSubtitleEnabled] = useState(false);
  const [musicAsset, setMusicAsset] = useState("");
  const [volume, setVolume] = useState(0.35);

  useEffect(() => {
    if (!selected && projects.data?.length) setSelected(projects.data[0].id);
  }, [projects.data, selected]);

  const plan = useQuery({
    queryKey: ["edit-plan", selected],
    queryFn: () => api.editor.get(selected ?? ""),
    enabled: Boolean(selected),
  });
  const assets = useQuery({
    queryKey: ["assets", selected],
    queryFn: () => api.assets(selected ?? ""),
    enabled: Boolean(selected),
  });

  useEffect(() => {
    const data = plan.data?.plan;
    if (!data) return;
    setItems(data.items);
    setSubtitleLines(data.subtitles.lines.map((line) => `${line.start},${line.end},${line.text}`).join("\n"));
    setSubtitleEnabled(data.subtitles.enabled);
    setMusicAsset(data.music.asset_id ?? "");
    setVolume(data.music.volume);
  }, [plan.data]);

  const create = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error("Chọn dự án trước");
      return api.editor.create(selected);
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ["edit-plan", selected] }),
  });

  const save = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error("Chọn dự án trước");
      let lines: ReturnType<typeof parseSubtitles> = [];
      try {
        lines = parseSubtitles(subtitleLines);
      } catch (error) {
        throw error instanceof Error ? error : new Error(String(error));
      }
      return api.editor.save(selected, {
        items: items.map((item) => ({
          scene_id: item.scene_id,
          requested_duration: item.requested_duration,
          caption: item.caption,
        })),
        subtitles: {
          enabled: subtitleEnabled && lines.length > 0,
          source: lines.length ? "manual" : "none",
          lines,
        },
        music: { asset_id: musicAsset || null, volume },
      });
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ["edit-plan", selected] }),
  });

  const move = (index: number, delta: number) => {
    setItems((current) => {
      const target = index + delta;
      if (target < 0 || target >= current.length) return current;
      const copy = [...current];
      [copy[index], copy[target]] = [copy[target], copy[index]];
      return copy;
    });
  };

  const error = create.error?.message ?? save.error?.message ?? null;
  const total = items.reduce((sum, item) => sum + item.requested_duration, 0);

  return (
    <>
      <PageHeader
        title="Video Editor"
        subtitle="Timeline tạo từ các cảnh đã duyệt ở Matching. Sửa thứ tự, độ dài, chữ hiện trên ảnh, phụ đề và nhạc nền."
        actions={
          <button
            disabled={!selected || create.isPending}
            onClick={() => create.mutate()}
            className="flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-500 disabled:opacity-40"
          >
            <Clapperboard size={15} /> {create.isPending ? "Đang tạo" : "Tạo timeline"}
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

      {!plan.data && !create.isPending && (
        <EmptyState title="Chưa có timeline" description="Bấm “Tạo timeline” để lấy các cảnh đã duyệt trong bản Matching." />
      )}

      {plan.data && (
        <div className="space-y-5">
          <div className="flex items-center justify-between rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
            <div className="text-xs text-zinc-500">
              {items.length} cảnh · tổng <span className="text-zinc-200">{total.toFixed(2)}s</span>
              <span className="ml-3">cập nhật {plan.data.updated_at}</span>
            </div>
            <button
              disabled={save.isPending}
              onClick={() => save.mutate()}
              className="flex items-center gap-2 rounded-lg border border-emerald-700 px-3 py-1.5 text-xs text-emerald-400 hover:bg-emerald-950/40 disabled:opacity-40"
            >
              <Save size={14} /> {save.isPending ? "Đang lưu" : "Lưu thay đổi"}
            </button>
          </div>

          <section className="space-y-2">
            {items.map((item, index) => (
              <article key={item.scene_id} className="flex flex-wrap items-center gap-4 rounded-xl border border-zinc-800 bg-zinc-900/40 p-3">
                <div className="h-14 w-24 shrink-0 overflow-hidden rounded bg-zinc-950">
                  {item.thumbnail ? <img src={`/media/${item.thumbnail}`} alt="" className="h-full w-full object-cover" /> : null}
                </div>
                <div className="min-w-40 flex-1 text-xs">
                  <div className="text-zinc-200">#{index + 1} · {item.stage ?? "—"} · {item.asset_name}</div>
                  <div className="mt-0.5 text-zinc-600">
                    nguồn {item.source_start.toFixed(1)}–{item.source_end.toFixed(1)}s · tối đa {item.source_duration.toFixed(2)}s
                  </div>
                  <input
                    value={item.caption ?? ""}
                    onChange={(e) => setItems((current) => current.map((row, i) => i === index ? { ...row, caption: e.target.value } : row))}
                    placeholder="Chữ hiện trên ảnh (để trống nếu không có)"
                    className="mt-2 w-full rounded border border-zinc-700 bg-zinc-950 px-2 py-1 text-xs outline-none focus:border-emerald-600"
                  />
                </div>
                <div className="w-40">
                  <label className="mb-1 flex justify-between text-[10px] text-zinc-500">
                    <span>Thời lượng</span><span>{item.requested_duration.toFixed(2)}s</span>
                  </label>
                  <input
                    type="range"
                    min={0.2}
                    max={item.source_duration}
                    step={0.05}
                    value={item.requested_duration}
                    onChange={(e) => setItems((current) => current.map((row, i) => i === index ? {
                      ...row, requested_duration: Number(e.target.value),
                    } : row))}
                    className="w-full accent-emerald-500"
                  />
                </div>
                <div className="flex gap-1">
                  <button onClick={() => move(index, -1)} className="rounded border border-zinc-700 p-1.5 text-zinc-400 hover:text-zinc-100"><ArrowUp size={14} /></button>
                  <button onClick={() => move(index, 1)} className="rounded border border-zinc-700 p-1.5 text-zinc-400 hover:text-zinc-100"><ArrowDown size={14} /></button>
                  <button
                    onClick={() => setItems((current) => current.filter((_, i) => i !== index))}
                    className="rounded border border-zinc-700 p-1.5 text-zinc-500 hover:text-red-400"
                  ><Trash2 size={14} /></button>
                </div>
              </article>
            ))}
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
              <label className="flex items-center gap-2 text-sm text-zinc-300">
                <input type="checkbox" checked={subtitleEnabled} onChange={(e) => setSubtitleEnabled(e.target.checked)} />
                Bật phụ đề (burn vào video)
              </label>
              <p className="mt-1 text-[11px] text-zinc-600">Mỗi dòng: <code>start,end,chữ</code> (giây, theo timeline mới).</p>
              <textarea
                value={subtitleLines}
                onChange={(e) => setSubtitleLines(e.target.value)}
                rows={6}
                placeholder={'0.2,1.5,Xin chao\n1.6,2.4,That la dep'}
                className="mt-2 w-full rounded-lg border border-zinc-700 bg-zinc-950 p-2 font-mono text-xs outline-none focus:border-emerald-600"
              />
            </div>
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
              <label className="text-sm text-zinc-300">Nhạc nền</label>
              <select
                value={musicAsset}
                onChange={(e) => setMusicAsset(e.target.value)}
                className="mt-2 w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm"
              >
                <option value="">Không dùng nhạc</option>
                {assets.data?.map((asset) => <option key={asset.id} value={asset.id}>{asset.original_name}</option>)}
              </select>
              <label className="mt-4 flex justify-between text-xs text-zinc-500">
                <span>Âm lượng</span><span>{volume.toFixed(2)}</span>
              </label>
              <input
                type="range" min={0} max={1} step={0.05} value={volume}
                onChange={(e) => setVolume(Number(e.target.value))}
                className="w-full accent-emerald-500"
              />
              <p className="mt-3 text-[11px] leading-relaxed text-zinc-600">
                Nhạc được lặp lại cho đủ timeline. Nếu nguyên liệu không có audio, FFmpeg sẽ báo lỗi rõ ràng.
              </p>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
