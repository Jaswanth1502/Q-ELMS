export function RunProgress({ run }) {
  return (
    <div className="w-44">
      <div role="progressbar" aria-valuenow={run.progress} aria-valuemin={0} aria-valuemax={100} aria-label={`Run ${run.id}`}
        className="h-1.5 overflow-hidden rounded-sm bg-pale-blue">
        <div className="h-full bg-primary transition-[width]" style={{ width: `${run.progress}%` }} />
      </div>
      <p className="mt-0.5 truncate text-[12px] text-muted" title={run.stage}>{run.stage}</p>
    </div>
  )
}
