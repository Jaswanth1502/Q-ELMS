const STYLES = {
  primary: 'bg-primary text-white border-primary hover:brightness-95',
  secondary: 'bg-white text-ink border-line hover:bg-workspace',
  dark: 'bg-slate text-white border-slate hover:brightness-110',
  quiet: 'bg-transparent text-primary border-transparent hover:bg-pale-blue',
}

export function Button({ variant = 'secondary', size = 'md', icon: Icon, busy = false, disabled, children, className = '', ...props }) {
  const dimensions = size === 'sm' ? 'h-7 px-2 text-[12px]' : 'h-9 px-3'
  return (
    <button type="button" disabled={disabled || busy} aria-busy={busy || undefined}
      className={`inline-flex shrink-0 items-center justify-center gap-1.5 rounded-md border font-medium whitespace-nowrap disabled:cursor-not-allowed disabled:opacity-50 ${dimensions} ${STYLES[variant]} ${className}`}
      {...props}>
      {Icon && <Icon size={size === 'sm' ? 13 : 15} aria-hidden />}
      {children}
    </button>
  )
}

export function IconButton({ icon: Icon, label, ...props }) {
  return (
    <button type="button" aria-label={label} title={label} {...props}
      className="inline-flex size-7 items-center justify-center rounded-md text-muted hover:bg-workspace hover:text-ink disabled:cursor-not-allowed disabled:opacity-40">
      <Icon size={15} aria-hidden />
    </button>
  )
}
