import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import Dialog from '../components/Dialog'
import ShiftDialog from '../components/ShiftDialog'
import { useToast } from '../components/toast'
import { addDays, formatDay, hoursBetween, isoDate, mondayOf, parseDate, shortTime, weekDays } from '../dates'
import type { ScheduleProposal, Shift, User } from '../types'

type View = 'person' | 'shift'

const TEMPLATES = [
  { title: 'Morning', start_time: '08:00', end_time: '15:00' },
  { title: 'Evening', start_time: '14:00', end_time: '21:00' },
  { title: 'Day', start_time: '09:00', end_time: '17:00' },
  { title: 'Short', start_time: '10:00', end_time: '14:00' },
]

export default function SchedulePage({ user }: { user: User }) {
  const isManager = user.role === 'manager'
  const toast = useToast()
  const [monday, setMonday] = useState(() => mondayOf(new Date()))
  const [view, setView] = useState<View>('person')
  const [shifts, setShifts] = useState<Shift[]>([])
  const [team, setTeam] = useState<User[]>([])
  const [proposal, setProposal] = useState<ScheduleProposal | null>(null)
  const [openShift, setOpenShift] = useState<Shift | null>(null)
  const [adding, setAdding] = useState<string | null>(null) // date of the new shift
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const week = isoDate(monday)
  const load = useCallback(async () => {
    const list = await api<Shift[]>(`/api/shifts?week=${week}`)
    setShifts(list)
    if (isManager) setTeam((await api<User[]>('/api/team')).filter((m) => m.role === 'employee'))
  }, [week, isManager])

  useEffect(() => {
    const t = setTimeout(() => {
      setProposal(null)
      load().catch((e) => setError(e.message))
    }, 0)
    return () => clearTimeout(t)
  }, [load])

  // Keyboard: ← / → change week, T goes back to this week.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const target = e.target as HTMLElement
      if (['INPUT', 'SELECT', 'TEXTAREA'].includes(target.tagName) || document.querySelector('dialog[open]')) return
      if (e.key === 'ArrowLeft') setMonday((m) => addDays(m, -7))
      if (e.key === 'ArrowRight') setMonday((m) => addDays(m, 7))
      if (e.key.toLowerCase() === 't') setMonday(mondayOf(new Date()))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const names = useMemo(() => new Map(team.map((m) => [m.id, m.name])), [team])
  const days = weekDays(monday)

  // While a proposal is shown it replaces the saved assignments everywhere.
  const shown: Shift[] = useMemo(() => {
    if (!proposal) return shifts
    return shifts.map((s) => ({
      ...s,
      assigned: proposal.assignments
        .filter((a) => a.shift_id === s.id)
        .map((a) => ({ id: a.user_id, name: names.get(a.user_id) ?? '?', breaks: [] })),
    }))
  }, [shifts, proposal, names])

  const slots = shown.reduce((n, s) => n + s.required_staff, 0)
  const filled = shown.reduce((n, s) => n + Math.min(s.assigned.length, s.required_staff), 0)
  const coverage = slots ? Math.round((filled / slots) * 100) : 0

  async function generate() {
    setError('')
    setBusy(true)
    try {
      setProposal(await api<ScheduleProposal>('/api/schedule/generate', { method: 'POST', body: { week_start: week } }))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not generate a schedule')
    } finally {
      setBusy(false)
    }
  }

  async function applyProposal() {
    if (!proposal) return
    setBusy(true)
    try {
      await api('/api/schedule/apply', { method: 'POST', body: { week_start: week, assignments: proposal.assignments } })
      setProposal(null)
      await load()
      toast('Schedule saved. Breaks and lunches were planned for everyone.')
    } finally {
      setBusy(false)
    }
  }

  function openDetails(s: Shift) {
    if (proposal) return
    if (isManager) setOpenShift(shifts.find((x) => x.id === s.id) ?? s)
  }

  return (
    <div className="stack">
      <div className="toolbar">
        <div className="week-nav" role="group" aria-label="Choose week">
          <button className="ghost icon-btn" onClick={() => setMonday(addDays(monday, -7))} aria-label="Previous week">
            ←
          </button>
          <strong aria-live="polite">
            {formatDay(monday)} – {formatDay(addDays(monday, 6))}
          </strong>
          <button className="ghost icon-btn" onClick={() => setMonday(addDays(monday, 7))} aria-label="Next week">
            →
          </button>
          <button className="ghost small-btn" onClick={() => setMonday(mondayOf(new Date()))}>
            This week
          </button>
        </div>
        {isManager && (
          <div className="actions">
            <div className="segmented" role="group" aria-label="View">
              <button aria-pressed={view === 'person'} onClick={() => setView('person')}>
                By person
              </button>
              <button aria-pressed={view === 'shift'} onClick={() => setView('shift')}>
                By day
              </button>
            </div>
            <button className="secondary" onClick={() => setAdding(isoDate(monday))}>
              + Add shift
            </button>
            <button className="primary" onClick={generate} disabled={busy || shifts.length === 0}>
              {busy ? 'Working…' : '✨ Auto-schedule'}
            </button>
          </div>
        )}
      </div>
      {isManager && <p className="muted small kbd-hint">Tip: use ← and → to change week, T for this week. Click a shift to see breaks and find cover.</p>}

      {error && <p className="error">{error}</p>}

      {isManager && shifts.length > 0 && (
        <div className="coverage" aria-label="Week coverage">
          <div className="meter" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={coverage} aria-label="Shift coverage">
            <span style={{ width: `${coverage}%` }} className={coverage === 100 ? 'full' : ''} />
          </div>
          <span className="small">
            <strong>{coverage}%</strong> covered · {filled}/{slots} spots filled
            {slots - filled > 0 && <span className="missing"> · {slots - filled} open</span>}
          </span>
        </div>
      )}

      {proposal && (
        <div className="card proposal" role="region" aria-label="Proposed schedule">
          <div>
            <strong>Proposed schedule (not saved yet)</strong>
            <p className="small">
              {proposal.assignments.length} spots filled
              {Object.values(proposal.unfilled).reduce((a, b) => a + b, 0) > 0
                ? `, ${Object.values(proposal.unfilled).reduce((a, b) => a + b, 0)} can't be filled (nobody available or hours used up)`
                : ', every shift covered'}
              . Breaks are planned when you save.
            </p>
          </div>
          <div className="actions">
            <button className="ghost" onClick={() => setProposal(null)}>
              Discard
            </button>
            <button className="primary" onClick={applyProposal} disabled={busy}>
              Save schedule
            </button>
          </div>
        </div>
      )}

      {isManager && view === 'person' ? (
        <PersonGrid days={days} team={team} shifts={shown} onOpen={openDetails} onAdd={setAdding} />
      ) : (
        <DayGrid days={days} shifts={shown} me={isManager ? null : user.id} onOpen={openDetails} />
      )}

      {!isManager && shifts.length === 0 && <p className="muted">You have no shifts this week.</p>}

      {openShift && <ShiftDialog shift={openShift} onClose={() => setOpenShift(null)} onChanged={load} />}
      {adding && (
        <AddShiftDialog
          date={adding}
          onClose={() => setAdding(null)}
          onCreated={async (s) => {
            await load()
            setAdding(null)
            toast(`${s.title} added`)
            setOpenShift(s)
          }}
        />
      )}
    </div>
  )
}

function PersonGrid({
  days,
  team,
  shifts,
  onOpen,
  onAdd,
}: {
  days: Date[]
  team: User[]
  shifts: Shift[]
  onOpen: (s: Shift) => void
  onAdd: (date: string) => void
}) {
  const open = shifts.filter((s) => s.assigned.length < s.required_staff)
  return (
    <div className="table-wrap">
      <table className="roster">
        <caption className="sr-only">Week schedule by person. Each cell lists that person's shifts for the day.</caption>
        <thead>
          <tr>
            <th scope="col">Team member</th>
            {days.map((d) => (
              <th key={isoDate(d)} scope="col" className={isoDate(d) === isoDate(new Date()) ? 'today' : ''}>
                {formatDay(d)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {team.map((m) => {
            const mine = shifts.filter((s) => s.assigned.some((a) => a.id === m.id))
            const hours = mine.reduce((h, s) => h + hoursBetween(s.start_time, s.end_time), 0)
            const pct = Math.min(100, (hours / m.max_hours_per_week) * 100)
            return (
              <tr key={m.id}>
                <th scope="row">
                  <div className="person-cell">
                    <strong>{m.name}</strong>
                    <span className="small muted">
                      {Math.round(hours * 10) / 10} / {m.max_hours_per_week} h
                    </span>
                    <span className="mini-meter" aria-hidden="true">
                      <span style={{ width: `${pct}%` }} className={pct >= 100 ? 'full' : ''} />
                    </span>
                  </div>
                </th>
                {days.map((d) => {
                  const cell = mine.filter((s) => s.date === isoDate(d))
                  return (
                    <td key={isoDate(d)} className={isoDate(d) === isoDate(new Date()) ? 'today' : ''}>
                      {cell.length === 0 && <span className="off" aria-label="Off">—</span>}
                      {cell.map((s) => (
                        <button key={s.id} className={`shift-chip t-${s.title.toLowerCase()}`} onClick={() => onOpen(s)}>
                          <strong>{s.title}</strong>
                          <span>
                            {shortTime(s.start_time)}–{shortTime(s.end_time)}
                          </span>
                          {(() => {
                            const lunch = s.assigned.find((a) => a.id === m.id)?.breaks.find((b) => b.kind === 'lunch')
                            return lunch ? <span className="lunch-time">Lunch {shortTime(lunch.start_time)}</span> : null
                          })()}
                        </button>
                      ))}
                    </td>
                  )
                })}
              </tr>
            )
          })}
          <tr className="open-row">
            <th scope="row">
              <strong>Open spots</strong>
            </th>
            {days.map((d) => {
              const cell = open.filter((s) => s.date === isoDate(d))
              return (
                <td key={isoDate(d)}>
                  {cell.map((s) => (
                    <button key={s.id} className="shift-chip open" onClick={() => onOpen(s)}>
                      <strong>{s.title}</strong>
                      <span>needs {s.required_staff - s.assigned.length}</span>
                    </button>
                  ))}
                  <button className="add-cell" onClick={() => onAdd(isoDate(d))} aria-label={`Add a shift on ${formatDay(d)}`}>
                    +
                  </button>
                </td>
              )
            })}
          </tr>
        </tbody>
      </table>
    </div>
  )
}

function DayGrid({
  days,
  shifts,
  me,
  onOpen,
}: {
  days: Date[]
  shifts: Shift[]
  me: number | null
  onOpen: (s: Shift) => void
}) {
  return (
    <div className="week">
      {days.map((d) => {
        const dayShifts = shifts.filter((s) => s.date === isoDate(d))
        return (
          <section key={isoDate(d)} className={isoDate(d) === isoDate(new Date()) ? 'day today' : 'day'} aria-label={formatDay(d)}>
            <h3 className="day-head">{formatDay(d)}</h3>
            {dayShifts.length === 0 && <div className="muted small empty">—</div>}
            {dayShifts.map((s) => {
              const missing = s.required_staff - s.assigned.length
              const myBreaks = me !== null ? s.assigned.find((a) => a.id === me)?.breaks ?? [] : []
              return (
                <button
                  key={s.id}
                  className={missing > 0 && me === null ? 'shift understaffed' : 'shift'}
                  onClick={() => onOpen(s)}
                  disabled={me !== null}
                >
                  <span className="shift-title">{s.title}</span>
                  <span className="small">
                    {shortTime(s.start_time)}–{shortTime(s.end_time)}
                  </span>
                  <span className="small staff">
                    {s.assigned.length ? s.assigned.map((a) => a.name.split(' ')[0]).join(', ') : 'Unassigned'}
                    {me === null && missing > 0 && <span className="missing"> · needs {missing}</span>}
                  </span>
                  {myBreaks.length > 0 && (
                    <span className="small breaks-line">
                      {myBreaks.map((b) => `${b.kind === 'lunch' ? 'Lunch' : 'Break'} ${shortTime(b.start_time)}`).join(' · ')}
                    </span>
                  )}
                </button>
              )
            })}
          </section>
        )
      })}
    </div>
  )
}

function AddShiftDialog({
  date,
  onClose,
  onCreated,
}: {
  date: string
  onClose: () => void
  onCreated: (s: Shift) => Promise<void>
}) {
  const [form, setForm] = useState({ ...TEMPLATES[0], date, required_staff: 1 })
  const [error, setError] = useState('')

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      await onCreated(await api<Shift>('/api/shifts', { method: 'POST', body: form }))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create shift')
    }
  }

  return (
    <Dialog title={`New shift · ${formatDay(parseDate(form.date || date))}`} onClose={onClose}>
      <form onSubmit={submit}>
        <fieldset className="templates">
          <legend>Quick start</legend>
          {TEMPLATES.map((t) => (
            <button
              type="button"
              key={t.title}
              className="ghost small-btn"
              aria-pressed={form.title === t.title && form.start_time === t.start_time}
              onClick={() => setForm({ ...form, ...t })}
            >
              {t.title} {t.start_time}–{t.end_time}
            </button>
          ))}
        </fieldset>
        <div className="row wrap">
          <label>
            Title
            <input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required maxLength={80} />
          </label>
          <label>
            Date
            <input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} required />
          </label>
        </div>
        <div className="row wrap">
          <label>
            Start
            <input type="time" value={form.start_time} onChange={(e) => setForm({ ...form, start_time: e.target.value })} required />
          </label>
          <label>
            End
            <input type="time" value={form.end_time} onChange={(e) => setForm({ ...form, end_time: e.target.value })} required />
          </label>
          <label>
            Staff needed
            <input
              type="number"
              min={1}
              max={20}
              value={form.required_staff}
              onChange={(e) => setForm({ ...form, required_staff: Number(e.target.value) })}
            />
          </label>
        </div>
        <p className="hint">Breaks are added automatically: 4 h+ gets a 15-min break; 6 h+ gets two breaks and a lunch.</p>
        {error && <p className="error">{error}</p>}
        <button className="primary">Create shift</button>
      </form>
    </Dialog>
  )
}
