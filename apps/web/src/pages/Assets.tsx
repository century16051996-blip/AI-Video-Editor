import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useProjects } from "../features/projects/useProjects";
import { PageHeader } from "../components/PageHeader";
import { EmptyState } from "../components/EmptyState";
import { FolderOpen } from "lucide-react";

interface Meta {
  duration_sec?: number;
  fps?: number;
  width?: number;
  height?: number;
  aspect?: string;
}

export function Assets() {
  const projects = useProjects();
  const [selected, setSelected] = useState<string | null>(null);
  useEffect(() => {
    if (!selected && projects.data?.length) setSelected(projects.data[0].id);
  }, [projects.data, selected]);

  const assets = useQuery({
    queryKey: ["assets", selected],
    queryFn: () => api.assets(selected ?? ""),
    enabled: Boolean(selected),
    refetchInterval: 8000,
  });

  return (
    <>
      <PageHeader title="Thư viện nguyên liệu" subtitle="Danh sách file đã upload và metadata thật do OpenCV đọc được." />
      {projects.data && projects.data.length > 1 && (
        <select
          value={selected ?? ""}
          onChange={(e) => setSelected(e.target.value)}
          className="mb-4 rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm"
        >
          {projects.data.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      )}
      {assets.data?.length ? (
        <div className="overflow-hidden rounded-xl border border-zinc-800">
          <table className="w-full text-left text-xs">
            <thead className="bg-zinc-900 text-zinc-500">
              <tr><th className="px-4 py-3">Tên file</th><th className="px-4 py-3">Dung lượng</th><th className="px-4 py-3">Thời lượng</th><th className="px-4 py-3">FPS</th><th className="px-4 py-3">Khung hình</th></tr>
            </thead>
            <tbody className="divide-y divide-zinc-800 bg-zinc-950/40">
              {assets.data.map((asset) => {
                const meta: Meta = asset.metadata_json ? JSON.parse(asset.metadata_json) : {};
                return (
                  <tr key={asset.id} className="text-zinc-300">
                    <td className="px-4 py-3">{asset.original_name}</td>
                    <td className="px-4 py-3 text-zinc-500">{(asset.size_bytes / 1048576).toFixed(1)} MB</td>
                    <td className="px-4 py-3 text-zinc-500">{meta.duration_sec != null ? `${meta.duration_sec}s` : "—"}</td>
                    <td className="px-4 py-3 text-zinc-500">{meta.fps ?? "—"}</td>
                    <td className="px-4 py-3 text-zinc-500">{meta.width && meta.height ? `${meta.width}×${meta.height} (${meta.aspect ?? "?"})` : "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : <EmptyState icon={<FolderOpen size={24} />} title="Thư viện trống" description="Nạp nguyên liệu từ Dashboard. Tách cảnh và thumbnail sẽ có ở Giai đoạn 3." />}
    </>
  );
}
