export type Bar = { label: string; value: number; text: string; tone?: 'before' | 'now' | 'real' | 'strong' }

/** Labelled bars from a common zero. Every value is written out, so the list reads without the drawing. */
export function Bars({ bars, title, max }: { bars: Bar[]; title: string; max?: number }) {
  const top = max ?? Math.max(...bars.map((b) => b.value), 1)
  return (
    <figure className="bars">
      <figcaption className="small">{title}</figcaption>
      <dl>
        {bars.map((b) => (
          <div key={b.label} className="bar" data-tone={b.tone}>
            <dt>{b.label}</dt>
            <dd>
              <span className="fill" aria-hidden="true"><i style={{ width: `${(b.value / top) * 100}%` }} /></span>
              <span className="figures value">{b.text}</span>
            </dd>
          </div>
        ))}
      </dl>
    </figure>
  )
}
