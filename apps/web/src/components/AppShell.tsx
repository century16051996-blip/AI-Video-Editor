import { NavLink, Outlet } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  CircleDot,
  Download,
  Film,
  FolderOpen,
  LayoutDashboard,
  ScanEye,
  Scissors,
  Settings,
  Sparkles,
} from "lucide-react";
import { api } from "../lib/api";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/reference", label: "Video mẫu", icon: Film },
  { to: "/assets", label: "Thư viện nguyên liệu", icon: FolderOpen },
  { to: "/analysis", label: "Phân tích video", icon: ScanEye },
  { to: "/matching", label: "AI Matching", icon: Sparkles },
  { to: "/editor", label: "Video Editor", icon: Scissors },
  { to: "/export", label: "Export", icon: Download },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function AppShell() {
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 15000 });
  const ok = health.data?.status === "ok";

  return (
    <div className="flex h-full">
      <aside className="flex w-60 shrink-0 flex-col border-r border-zinc-800 bg-zinc-900/50 p-3">
        <div className="flex items-center gap-2 px-2 py-3">
          <CircleDot size={20} className="text-emerald-500" />
          <div>
            <div className="text-sm font-semibold">Video Recreator</div>
            <div className="text-[10px] uppercase tracking-wider text-zinc-500">local-first</div>
          </div>
        </div>
        <nav className="mt-2 space-y-0.5">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${
                  isActive ? "bg-zinc-800 text-zinc-100" : "text-zinc-400 hover:bg-zinc-800/50 hover:text-zinc-200"
                }`
              }
            >
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto space-y-1 px-2 pb-1 text-[11px] text-zinc-500">
          <div className="flex items-center gap-2">
            <span className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-emerald-500" : "bg-red-500"}`} />
            Backend {ok ? "sẵn sàng" : "chưa kết nối"}
          </div>
          <div className="truncate">DB: {health.data?.db ?? "—"}</div>
        </div>
      </aside>
      <main className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-6xl p-8"><Outlet /></div>
      </main>
    </div>
  );
}
