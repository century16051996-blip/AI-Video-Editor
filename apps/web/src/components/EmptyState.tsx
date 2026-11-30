import type { ReactNode } from "react";

interface Props {
  title: string;
  description: string;
  icon?: ReactNode;
}

export function EmptyState({ title, description, icon }: Props) {
  return (
    <div className="flex min-h-56 flex-col items-center justify-center rounded-xl border border-dashed border-zinc-800 bg-zinc-900/30 p-8 text-center">
      {icon && <div className="mb-3 text-zinc-500">{icon}</div>}
      <h3 className="text-sm font-medium text-zinc-300">{title}</h3>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-zinc-500">{description}</p>
    </div>
  );
}
