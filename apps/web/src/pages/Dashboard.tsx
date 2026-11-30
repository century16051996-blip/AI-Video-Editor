import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderPlus, Upload, X } from "lucide-react";
import { api } from "../lib/api";
import { useCreateProject, useProjects } from "../features/projects/useProjects";
import { useJob } from "../features/jobs/useJob";
import { PageHeader } from "../components/PageHeader";
import { EmptyState } from "../components/EmptyState";
import { ProgressBar } from "../components/ProgressBar";

export function Dashboard() {
  const projects = useProjects();
  const createProject = useCreateProject();
  const client = useQueryClient();
  const [name, setName] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [activeJob, setActiveJob] = useState<string | null>(null);

  useEffect(() => {
    if (!selected && projects.data?.length) setSelected(projects.data[0].id);
  }, [projects.data, selected]);

  const jobs = useQuery({
    queryKey: ["jobs", selected],
    queryFn: () => api.jobs.list(selected ?? undefined),
    enabled: Boolean(selected),
    refetchInterval: 4000,
  });
  const live = useJob(activeJob);

  const refreshJobs = () => client.invalidateQueries({ queryKey: ["jobs", selected] });

  const uploadReference = useMutation({
    mutationFn: (file: File) => {
      if (!selected) throw new Error("Hãy chọn hoặc tạo dự án trước");
      return api.upload.reference(selected, file);
    },
    onSuccess: (media) => {
      setActiveJob(media.probe_job_id ?? null);
      refreshJobs();
    },
  });

  const uploadAssets = useMutation({
    mutationFn: (files: File[]) => {
      if (!selected) throw new Error("Hãy chọn hoặc tạo dự án trước");
      return api.upload.assets(selected, files);
    },
    onSuccess: (items) => {
      setActiveJob(items[0]?.probe_job_id ?? null);
      refreshJobs();
      client.invalidateQueries({ queryKey: ["assets", selected] });
    },
  });

  const error = uploadReference.error?.message ?? uploadAssets.error?.message ?? null;
  const selectedName = projects.data?.find((p) => p.id === selected)?.name;

  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle="Tạo dự án, nạp video mẫu và thư viện nguyên liệu. Mọi dữ liệu hiển thị đều đọc từ backend."
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <section className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-medium"><FolderPlus size={16} /> Dự án</h2>
          <form
            className="mb-3 flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (!name.trim()) return;
              createProject.mutate(name.trim(), { onSuccess: (p) => { setName(""); setSelected(p.id); } });
            }}
          >
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Tên dự án mới"
              className="min-w-0 flex-1 rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-emerald-600"
            />
            <button className="rounded-lg bg-emerald-600 px-3 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-500" type="submit">
              Tạo
            </button>
          </form>
          <div className="space-y-1">
            {projects.data?.length ? projects.data.map((project) => (
              <button
                key={project.id}
                onClick={() => setSelected(project.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm ${
                  selected === project.id ? "bg-zinc-800 text-zinc-100" : "text-zinc-400 hover:bg-zinc-800/50"
                }`}
              >
                <span className="truncate">{project.name}</span>
                <span className="text-[10px] text-zinc-600">{project.id.slice(0, 6)}</span>
              </button>
            )) : <p className="py-4 text-center text-xs text-zinc-500">Chưa có dự án nào.</p>}
          </div>
        </section>

        <section className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4 lg:col-span-2">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-medium"><Upload size={16} /> Nạp video</h2>
          {selectedName ? <p className="mb-4 text-xs text-zinc-500">Dự án đang chọn: <span className="text-zinc-300">{selectedName}</span></p> : null}
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="cursor-pointer rounded-lg border border-dashed border-zinc-700 p-4 text-center text-xs text-zinc-400 hover:border-emerald-600 hover:text-zinc-200">
              Video mẫu (1 file)
              <input
                type="file"
                accept="video/*"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) uploadReference.mutate(file);
                }}
              />
            </label>
            <label className="cursor-pointer rounded-lg border border-dashed border-zinc-700 p-4 text-center text-xs text-zinc-400 hover:border-emerald-600 hover:text-zinc-200">
              Nguyên liệu (nhiều file)
              <input
                type="file"
                accept="video/*"
                multiple
                className="hidden"
                onChange={(e) => {
                  const files = Array.from(e.target.files ?? []);
                  if (files.length) uploadAssets.mutate(files);
                }}
              />
            </label>
          </div>
          {error && <p className="mt-3 rounded-lg bg-red-950/40 p-2 text-xs text-red-300">{error}</p>}
          {live && (
            <div className="mt-4 rounded-lg border border-zinc-800 bg-zinc-950/60 p-3">
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="text-zinc-300">{live.type}</span>
                <button onClick={() => setActiveJob(null)} className="text-zinc-500 hover:text-zinc-200"><X size={14} /></button>
              </div>
              <ProgressBar value={live.progress ?? 0} label={live.message} />
            </div>
          )}
        </section>
      </div>

      <section className="mt-6 rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
        <h2 className="mb-3 text-sm font-medium">Tiến trình xử lý</h2>
        {jobs.data?.length ? (
          <div className="space-y-2">
            {jobs.data.map((job) => (
              <div key={job.id} className="flex items-center gap-4 rounded-lg bg-zinc-950/50 px-3 py-2 text-xs">
                <span className="w-32 shrink-0 font-mono text-zinc-400">{job.type}</span>
                <span className="w-24 shrink-0 text-zinc-500">{job.status}</span>
                <div className="flex-1"><ProgressBar value={job.progress} /></div>
                <span className="w-56 truncate text-zinc-500">{job.message}</span>
                {["queued", "running"].includes(job.status) && (
                  <button
                    onClick={() => api.jobs.cancel(job.id).then(refreshJobs)}
                    className="text-red-400 hover:text-red-300"
                  >
                    Hủy
                  </button>
                )}
              </div>
            ))}
          </div>
        ) : <EmptyState title="Chưa có tác vụ" description="Upload video để tạo job đọc metadata thật bằng OpenCV." />}
      </section>
    </>
  );
}
