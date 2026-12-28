import { useId } from 'react'

function Wrapper({ id, label, hint, error, children, className = '' }) {
  return (
    <div className={`flex min-w-0 flex-col gap-1 ${className}`}>
      <label htmlFor={id} className="label">{label}</label>
      {children}
      {error ? <p id={`${id}-note`} className="text-[12px] font-medium">⚠ {error}</p>
        : hint && <p id={`${id}-note`} className="text-[12px] text-muted">{hint}</p>}
    </div>
  )
}

const attributes = (id, error, hint) => ({
  id, 'aria-invalid': error ? true : undefined, 'aria-describedby': error || hint ? `${id}-note` : undefined,
})

export function TextField({ label, hint, error, value, onChange, className, multiline, ...props }) {
  const id = useId()
  const shared = { ...attributes(id, error, hint), value: value ?? '', onChange: (e) => onChange(e.target.value), ...props }
  return (
    <Wrapper {...{ id, label, hint, error, className }}>
      {multiline ? <textarea rows={3} {...shared} className="control h-auto py-2" /> : <input {...shared} className={`control ${props.type === 'number' ? 'num' : ''}`} />}
    </Wrapper>
  )
}

export const NumberField = (props) => <TextField type="number" step="any" {...props} />

/** options: [value, label] pairs. */
export function SelectField({ label, hint, error, value, onChange, options, placeholder, className, ...props }) {
  const id = useId()
  return (
    <Wrapper {...{ id, label, hint, error, className }}>
      <select {...attributes(id, error, hint)} value={value ?? ''} onChange={(e) => onChange(e.target.value)} className="control" {...props}>
        {placeholder && <option value="">{placeholder}</option>}
        {options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
      </select>
    </Wrapper>
  )
}

export function CheckField({ label, checked, onChange, ...props }) {
  return (
    <label className="inline-flex items-center gap-2">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="size-4 accent-primary" {...props} />
      {label}
    </label>
  )
}

export function RangeField({ label, value, onChange, text, ...props }) {
  const id = useId()
  return (
    <Wrapper id={id} label={<span className="flex justify-between"><span>{label}</span><span className="num text-ink">{text}</span></span>}>
      <input id={id} type="range" value={value} onChange={(e) => onChange(Number(e.target.value))} className="w-full accent-primary" {...props} />
    </Wrapper>
  )
}
