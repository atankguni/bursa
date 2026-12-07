/**
 * A small line of values over time, in the current text colour. `step` draws a
 * value that holds until the next one (a policy rate), not a slope between them.
 */
export default function Sparkline({
  values,
  height = 28,
  step = false,
  className = '',
}: {
  values: number[]
  height?: number
  step?: boolean
  className?: string
}) {
  if (values.length < 2) return <div style={{ height }} className={className} />
  const lo = Math.min(...values)
  const hi = Math.max(...values)
  const span = hi - lo || 1
  const y = (v: number) => (2 + (1 - (v - lo) / span) * (height - 4)).toFixed(2)
  const x = (i: number) => ((i / (values.length - 1)) * 100).toFixed(2)
  const points = values
    .flatMap((v, i) => {
      const here = `${x(i)},${y(v)}`
      const prev = values[i - 1]
      return step && prev !== undefined ? [`${x(i)},${y(prev)}`, here] : [here]
    })
    .join(' ')
  return (
    <svg
      viewBox={`0 0 100 ${height}`}
      preserveAspectRatio="none"
      style={{ height }}
      className={`w-full overflow-visible ${className}`}
      aria-hidden
    >
      <polyline
        points={points}
        fill="none"
        stroke="currentColor"
        strokeWidth={1.5}
        vectorEffect="non-scaling-stroke"
        strokeLinejoin="round"
      />
    </svg>
  )
}
