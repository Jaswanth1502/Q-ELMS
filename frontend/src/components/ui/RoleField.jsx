import { useId } from 'react'
import { ROLES } from '../../utils/roles'

/** The three roles as tiles. They are radio buttons, so arrow keys and screen readers work. */
export function RoleField({ label, value, onChange, error, note }) {
  const id = useId()
  const chosen = ROLES.find((r) => r.key === value)
  return (
    <fieldset className="min-w-0" aria-describedby={`${id}-note`}>
      <legend className="label mb-1">{label}</legend>
      <div className="grid grid-cols-3 gap-2">
        {ROLES.map(({ key, label: name, icon: Icon }) => (
          <label key={key} className="flex cursor-pointer flex-col items-center gap-1.5 rounded-md border border-line px-1 py-3 text-[13px] font-medium text-muted hover:bg-workspace has-checked:border-primary has-checked:bg-pale-blue has-checked:text-ink has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-primary">
            <input type="radio" name={id} value={key} checked={value === key} onChange={() => onChange(key)} className="sr-only" />
            <Icon size={20} className={value === key ? 'text-primary' : ''} aria-hidden />
            {name}
          </label>
        ))}
      </div>
      <p id={`${id}-note`} className={`mt-1 text-[12px] ${error ? 'font-medium' : 'text-muted'}`}>
        {error ? `⚠ ${error}` : <>{chosen?.text} {chosen && note?.(chosen)}</>}
      </p>
    </fieldset>
  )
}
