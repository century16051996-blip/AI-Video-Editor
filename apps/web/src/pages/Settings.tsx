import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { PageHeader } from "../components/PageHeader";

export function Settings() {
  const ai = useQuery({ queryKey: ["ai-health"], queryFn: api.aiHealth, refetchInterval: 30000 });
  const backend = useQuery({ queryKey: ["health"], queryFn: api.health });

  const rows = [
    ["AI provider", ai.data?.provider ?? "—"],
    ["AI configured", ai.data?.configured ? "có" : "không"],
    ["Dry run", ai.data?.dry_run ? "bật" : "tắt"],
    ["API key có trong backend", ai.data?.api_key_present ? "có (không hiển thị)" : "không"],
    ["FFmpeg", backend.data?.ffmpeg ?? "—"],
    ["AI service", backend.data?.ai_service ?? "—"],
  ];

  return (
    <>
      <PageHeader title="Settings" subtitle="Cấu hình nằm ở file .env trên backend. Giao diện không bao giờ nhận API key." />
      <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
        <dl className="divide-y divide-zinc-800 text-sm">
          {rows.map(([label, value]) => (
            <div key={label} className="flex items-center justify-between gap-4 py-3">
              <dt className="text-zinc-500">{label}</dt>
              <dd className="truncate font-mono text-xs text-zinc-300">{value}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-4 text-xs leading-relaxed text-zinc-500">
          Chế độ mặc định là code-first: cắt/ghép/phân tích cơ bản chạy không cần AI. Để bật cloud AI, sửa
          AI_PROVIDER và AI_API_KEY trong .env rồi khởi động lại.
        </p>
      </div>
    </>
  );
}
