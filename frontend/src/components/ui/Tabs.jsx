/** tabs: [key, label] pairs. */
export function Tabs({ tabs, value, onChange, label }) {
  return (
    <div role="tablist" aria-label={label} className="flex flex-wrap gap-1 border-b border-line px-2">
      {tabs.map(([key, text]) => (
        <button key={key} type="button" role="tab" aria-selected={value === key} onClick={() => onChange(key)}
          className={`-mb-px border-b-2 px-3 py-2 font-medium ${value === key ? 'border-primary text-primary' : 'border-transparent text-muted hover:text-ink'}`}>
          {text}
        </button>
      ))}
    </div>
  )
}
