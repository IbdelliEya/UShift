import { fromMinutes, shortTime, toMinutes } from '../dates'
import type { Break, TodayStatus } from '../types'

export interface TimelineRow {
  key: string
  label: string
  sublabel?: string
  start: string
  end: string
  breaks: Break[]
  status?: TodayStatus
  onClick?: () => void
}

export const STATUS_LABEL: Record<TodayStatus, string> = {
  upcoming: 'Starts later',
  due: 'Starting now',
  late: 'Late',
  working: 'Working',
  on_break: 'On break',
  done: 'Finished',
  missed: 'Did not clock in',
  unscheduled: 'Working (no shift)',
}

function describe(row: TimelineRow): string {
  const parts = [`${row.label}: ${shortTime(row.start)} to ${shortTime(row.end)}`]
  for (const b of row.breaks) parts.push(`${b.kind} ${shortTime(b.start_time)} to ${shortTime(b.end_time)}`)
  if (row.status) parts.push(STATUS_LABEL[row.status])
  return parts.join(', ')
}

/**
 * Day view: one bar per person, with breaks (striped) and lunches (solid) inside it,
 * and a line for the current time.
 */
export default function Timeline({ rows, now, title }: { rows: TimelineRow[]; now?: string; title: string }) {
  if (rows.length === 0) return null
  const from = Math.max(0, Math.floor(Math.min(...rows.map((r) => toMinutes(r.start))) / 60) * 60 - 60)
  const to = Math.min(24 * 60, Math.ceil(Math.max(...rows.map((r) => toMinutes(r.end))) / 60) * 60 + 60)
  const span = to - from
  const pct = (m: number) => `${((m - from) / span) * 100}%`
  const hours = Array.from({ length: span / 60 + 1 }, (_, i) => from + i * 60)
  const nowMin = now ? toMinutes(now) : null

  return (
    <figure className="timeline" aria-label={title}>
      <div className="tl-scale" aria-hidden="true">
        <span className="tl-label" />
        <div className="tl-track">
          {hours.map((h) => (
            <span key={h} className="tl-hour" style={{ left: pct(h) }}>
              {fromMinutes(h)}
            </span>
          ))}
        </div>
      </div>
      <ul className="tl-rows">
        {rows.map((row) => {
          const s = toMinutes(row.start)
          const e = toMinutes(row.end)
          const Bar = row.onClick ? 'button' : 'div'
          return (
            <li key={row.key} className="tl-row">
              <span className="tl-label">
                <strong>{row.label}</strong>
                {row.sublabel && <span className="muted small">{row.sublabel}</span>}
              </span>
              <div className="tl-track">
                {hours.map((h) => (
                  <span key={h} className="tl-grid" style={{ left: pct(h) }} aria-hidden="true" />
                ))}
                <Bar
                  className={`tl-bar status-${row.status ?? 'plain'}`}
                  style={{ left: pct(s), width: `${((e - s) / span) * 100}%` }}
                  aria-label={describe(row)}
                  title={describe(row)}
                  onClick={row.onClick}
                  type={row.onClick ? 'button' : undefined}
                >
                  {row.breaks.map((b) => {
                    const bs = toMinutes(b.start_time)
                    const be = toMinutes(b.end_time)
                    return (
                      <span
                        key={b.id}
                        className={`tl-break ${b.kind}`}
                        style={{ left: `${((bs - s) / (e - s)) * 100}%`, width: `${((be - bs) / (e - s)) * 100}%` }}
                        aria-hidden="true"
                      />
                    )
                  })}
                  <span className="tl-bar-text" aria-hidden="true">
                    {shortTime(row.start)}–{shortTime(row.end)}
                  </span>
                </Bar>
                {nowMin !== null && nowMin >= from && nowMin <= to && (
                  <span className="tl-now" style={{ left: pct(nowMin) }} aria-hidden="true" />
                )}
              </div>
            </li>
          )
        })}
      </ul>
      <figcaption className="legend small">
        <span><i className="sw work" /> Working time</span>
        <span><i className="sw break" /> Break (15 min)</span>
        <span><i className="sw lunch" /> Lunch</span>
        {nowMin !== null && <span><i className="sw now" /> Now</span>}
      </figcaption>
    </figure>
  )
}
