import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import Timeline, { STATUS_LABEL } from '../components/Timeline'
import { useToast } from '../components/toast'
import { formatDay, isoDate, parseDate, shortTime, sinceText, toMinutes } from '../dates'
import type { Break, MyTime, Shift, TodayData, TodayRow, User } from '../types'

const REFRESH_MS = 30000

function nextBreak(breaks: Break[], now: string): Break | undefined {
  return breaks.find((b) => toMinutes(b.end_time) > toMinutes(now))
}

function inText(minutes: number): string {
  if (minutes <= 0) return 'now'
  return minutes < 60 ? `in ${minutes} min` : `in ${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, '0')}`
}

function useToday() {
  const [data, setData] = useState<TodayData | null>(null)
  const [error, setError] = useState('')
  const load = useCallback(async () => {
    try {
      setData(await api<TodayData>('/api/today'))
      setError('')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load today')
    }
  }, [])
  useEffect(() => {
    const first = setTimeout(load, 0)
    const timer = setInterval(load, REFRESH_MS)
    return () => {
      clearTimeout(first)
      clearInterval(timer)
    }
  }, [load])
  return { data, error, reload: load }
}

export default function TodayPage({ user, onOpenSchedule }: { user: User; onOpenSchedule: () => void }) {
  return user.role === 'manager' ? <ManagerToday onOpenSchedule={onOpenSchedule} /> : <EmployeeToday user={user} />
}

/* ---------------- manager: live board ---------------- */

function alertsFor(data: TodayData): { tone: 'warn' | 'info'; text: string }[] {
  const now = toMinutes(data.now)
  const list: { tone: 'warn' | 'info'; text: string }[] = []
  for (const r of data.rows) {
    if (r.status === 'late') list.push({ tone: 'warn', text: `${r.name} has not clocked in for ${r.shift_title} (started ${shortTime(r.start_time!)}).` })
    if (r.status === 'missed') list.push({ tone: 'warn', text: `${r.name} did not come to ${r.shift_title}.` })
    if (r.status === 'on_break' && r.on_break_since) {
      const away = Math.round((Date.now() - new Date(r.on_break_since).getTime()) / 60000)
      const planned = r.breaks.find((b) => toMinutes(b.start_time) <= now && now < toMinutes(b.end_time) + 15)
      const allowed = planned ? toMinutes(planned.end_time) - toMinutes(planned.start_time) : 15
      if (away > allowed + 5) list.push({ tone: 'warn', text: `${r.name} has been on break for ${away} min (planned ${allowed}).` })
    }
    const soon = r.breaks.find((b) => {
      const diff = toMinutes(b.start_time) - now
      return diff > 0 && diff <= 20
    })
    if (soon && (r.status === 'working' || r.status === 'due'))
      list.push({ tone: 'info', text: `${r.name}'s ${soon.kind} starts at ${shortTime(soon.start_time)}.` })
  }
  for (const s of data.active_shifts) {
    if (s.present < s.required)
      list.push({ tone: 'warn', text: `${s.title}: ${s.present} of ${s.required} people on the floor.` })
  }
  return list
}

function ManagerToday({ onOpenSchedule }: { onOpenSchedule: () => void }) {
  const { data, error } = useToday()
  if (error) return <p className="error">{error}</p>
  if (!data) return <p className="muted">Loading…</p>

  const scheduled = data.rows.filter((r) => r.shift_id !== null)
  const count = (...states: TodayRow['status'][]) => data.rows.filter((r) => states.includes(r.status)).length
  const alerts = alertsFor(data)
  const extra = data.rows.filter((r) => r.shift_id === null)

  return (
    <div className="stack">
      <p className="lead">
        {formatDay(parseDate(data.date))} · it is <strong>{shortTime(data.now)}</strong>. This page refreshes on its own.
      </p>

      <section className="kpis" aria-label="Today at a glance">
        <div className="kpi">
          <span className="kpi-value">{scheduled.length}</span>
          <span className="kpi-label">On the schedule</span>
        </div>
        <div className="kpi ok">
          <span className="kpi-value">{count('working', 'unscheduled')}</span>
          <span className="kpi-label">Working now</span>
        </div>
        <div className="kpi info">
          <span className="kpi-value">{count('on_break')}</span>
          <span className="kpi-label">On break</span>
        </div>
        <div className={count('late', 'missed') ? 'kpi warn' : 'kpi'}>
          <span className="kpi-value">{count('late', 'missed')}</span>
          <span className="kpi-label">Late or missing</span>
        </div>
      </section>

      {data.active_shifts.length > 0 && (
        <section className="chips" aria-label="Shifts running now">
          {data.active_shifts.map((s) => (
            <span key={s.shift_id} className={s.present >= s.required ? 'pill ok' : 'pill warn'}>
              {s.title} {shortTime(s.start_time)}–{shortTime(s.end_time)} · {s.present}/{s.required} on the floor
            </span>
          ))}
        </section>
      )}

      <div className="grid two wide-left">
        <section className="card">
          <div className="card-head">
            <h2>Today's timeline</h2>
            <button className="ghost small-btn" onClick={onOpenSchedule}>
              Open schedule
            </button>
          </div>
          {scheduled.length === 0 ? (
            <p className="muted">Nobody is scheduled today.</p>
          ) : (
            <Timeline
              title="Who works today, with breaks"
              now={data.now}
              rows={scheduled.map((r) => ({
                key: `${r.user_id}-${r.shift_id}`,
                label: r.name,
                sublabel: `${r.shift_title} · ${STATUS_LABEL[r.status]}`,
                start: r.start_time!,
                end: r.end_time!,
                breaks: r.breaks,
                status: r.status,
              }))}
            />
          )}
        </section>

        <section className="card">
          <h2>Needs attention</h2>
          {alerts.length === 0 ? (
            <p className="muted">All good: everyone is where they should be.</p>
          ) : (
            <ul className="alerts">
              {alerts.map((a, i) => (
                <li key={i} className={`alert ${a.tone}`}>
                  {a.text}
                </li>
              ))}
            </ul>
          )}
          {extra.length > 0 && (
            <>
              <h3>Working without a shift</h3>
              <ul className="list">
                {extra.map((r) => (
                  <li key={r.user_id} className="small">
                    {r.name} · since {r.clocked_in_at ? sinceText(r.clocked_in_at) : '?'}
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      </div>
    </div>
  )
}

/* ---------------- employee: my day + time clock ---------------- */

function EmployeeToday({ user }: { user: User }) {
  const toast = useToast()
  const { data, reload } = useToday()
  const [mine, setMine] = useState<MyTime | null>(null)
  const [week, setWeek] = useState<Shift[]>([])
  const [busy, setBusy] = useState(false)

  const loadMine = useCallback(async () => {
    const [m, w] = await Promise.all([
      api<MyTime>('/api/timeclock/me'),
      api<Shift[]>(`/api/shifts?week=${isoDate(new Date())}`),
    ])
    setMine(m)
    setWeek(w)
  }, [])

  useEffect(() => {
    const first = setTimeout(() => loadMine().catch(() => {}), 0)
    const timer = setInterval(() => loadMine().catch(() => {}), REFRESH_MS)
    return () => {
      clearTimeout(first)
      clearInterval(timer)
    }
  }, [loadMine])

  async function act(path: string, done: string) {
    setBusy(true)
    try {
      await api(`/api/timeclock/${path}`, { method: 'POST' })
      toast(done)
      await Promise.all([loadMine(), reload()])
    } catch (e) {
      toast(e instanceof Error ? e.message : 'Something went wrong', 'error')
    } finally {
      setBusy(false)
    }
  }

  const row = data?.rows[0]
  const clockedIn = Boolean(mine?.open_entry)
  const onBreak = Boolean(mine?.on_break_since)
  const next = row && data ? nextBreak(row.breaks, data.now) : undefined
  const today = data?.date ?? isoDate(new Date())
  const upcoming = week.filter((s) => s.date > today)

  let headline = 'You are not working today'
  if (onBreak) headline = `On break for ${sinceText(mine!.on_break_since!)}`
  else if (clockedIn) headline = `Working since ${new Date(mine!.open_entry!.clock_in).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}`
  else if (row) headline = `${row.shift_title} today, ${shortTime(row.start_time!)}–${shortTime(row.end_time!)}`

  return (
    <div className="stack">
      <section className={`card hero ${onBreak ? 'is-break' : clockedIn ? 'is-working' : ''}`} aria-live="polite">
        <div>
          <p className="eyebrow">{data ? formatDay(parseDate(data.date)) : ''}</p>
          <h2 className="hero-title">{headline}</h2>
          {next && data && (
            <p>
              Next: <strong>{next.kind === 'lunch' ? 'Lunch' : 'Break'}</strong> {shortTime(next.start_time)}–
              {shortTime(next.end_time)} ({inText(toMinutes(next.start_time) - toMinutes(data.now))})
            </p>
          )}
          <p className="muted small">This week: {mine?.hours_this_week ?? 0} h worked (breaks not counted)</p>
        </div>
        <div className="hero-actions">
          {!clockedIn && (
            <button className="primary big-btn" disabled={busy} onClick={() => act('clock-in', 'Clocked in. Have a good shift!')}>
              Clock in
            </button>
          )}
          {clockedIn && !onBreak && (
            <>
              <button className="secondary big-btn" disabled={busy} onClick={() => act('break-start', 'Enjoy your break')}>
                Start break
              </button>
              <button className="primary danger big-btn" disabled={busy} onClick={() => act('clock-out', 'Clocked out. See you next time!')}>
                Clock out
              </button>
            </>
          )}
          {onBreak && (
            <button className="primary big-btn" disabled={busy} onClick={() => act('break-end', 'Welcome back')}>
              End break
            </button>
          )}
        </div>
      </section>

      {row && data && (
        <section className="card">
          <h2>My day</h2>
          <Timeline
            title="My shift today, with breaks"
            now={data.now}
            rows={[{ key: 'me', label: row.shift_title ?? 'Shift', start: row.start_time!, end: row.end_time!, breaks: row.breaks, status: row.status }]}
          />
          <ul className="break-list">
            {row.breaks.map((b) => (
              <li key={b.id} className={toMinutes(b.end_time) <= toMinutes(data.now) ? 'past' : ''}>
                <span className={`tag ${b.kind}`}>{b.kind === 'lunch' ? 'Lunch' : 'Break'}</span>
                {shortTime(b.start_time)}–{shortTime(b.end_time)}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="card">
        <h2>Coming up this week</h2>
        {upcoming.length === 0 ? (
          <p className="muted">No more shifts this week.</p>
        ) : (
          <ul className="list">
            {upcoming.map((s) => (
              <li key={s.id} className="upcoming">
                <strong>{formatDay(parseDate(s.date))}</strong>
                <span>
                  {s.title} · {shortTime(s.start_time)}–{shortTime(s.end_time)}
                </span>
                <span className="muted small">
                  {s.assigned
                    .find((a) => a.id === user.id)
                    ?.breaks.map((b) => `${b.kind === 'lunch' ? 'Lunch' : 'Break'} ${shortTime(b.start_time)}`)
                    .join(' · ')}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
