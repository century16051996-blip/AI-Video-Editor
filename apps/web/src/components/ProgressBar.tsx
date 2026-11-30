interface Props {
  value: number;
  label?: string;
}

export function ProgressBar({ value, label }: Props) {
  const percent = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div className="w-full">
      {label && <div className="mb-1 flex justify-between text-xs text-zinc-400"><span>{label}</span><span>{percent}%</span></div>}
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-800">
        <div className="h-full rounded-full bg-emerald-500 transition-all" style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
}
