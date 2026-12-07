import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import { addDays, formatDay, isoDate, mondayOf, parseDate, shortTime, weekDays } from '../dates'
import type { ScheduleProposal, Shift, User } from '../types'

export default function SchedulePage({ user }: { user: User }) {
  const isManager = user.role === 'manager'
  const [monday, setMonday] = useState(() => mondayOf(new Date()))
  const [shifts, setShifts] = useState<Shift[]>([])
  const [team, setTeam] = useState<User[]>([])
  const [proposal, setProposal] = useState<ScheduleProposal | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    title: 'Morning',
    date: isoDate(mondayOf(new Date())),
    start_time: '08:00',
    end_time: '14:00',
    required_staff: 1,
  })

  const week = isoDate(monday)
  const load = useCallback(async () => {
    setShifts(await api<Shift[]>(`/api/shifts?week=${week}`))
    if (isManager) setTeam(await api<User[]>('/api/team'))
  }, [week, isManager])

  useEffect(() => {
    setProposal(null)
    load().catch((e) => setError(e.message))
  }, [load])

  const names = useMemo(() => new Map(team.map((m) => [m.id, m.name])), [team])

  async function addShift(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      await api('/api/shifts', { method: 'POST', body: form })
      setProposal(null)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create shift')
    }
  }

  async function removeShift(id: number) {
    await api(`/api/shifts/${id}`, { method: 'DELETE' })
    setProposal(null)
    await load()
  }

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
      await api('/api/schedule/apply', {
        method: 'POST',
        body: { week_start: week, assignments: proposal.assignments },
      })
      setProposal(null)
      await load()
    } finally {
      setBusy(false)
    }
  }

  // While a proposal is shown, display it instead of the saved assignments.
  function staffFor(shift: Shift): string[] {
    if (proposal) {
      return proposal.assignments.filter((a) => a.shift_id === shift.id).map((a) => names.get(a.user_id) ?? '?')
    }
    return shift.assigned.map((a) => a.name)
  }

  const days = weekDays(monday)
  const unfilledTotal = proposal ? Object.values(proposal.unfilled).reduce((a, b) => a + b, 0) : 0

  return (
    <div className="stack">
      <div className="toolbar">
        <div className="week-nav">
          <button className="ghost" onClick={() => setMonday(addDays(monday, -7))}>
            ←
          </button>
          <strong>
            Week of {formatDay(monday)} – {formatDay(addDays(monday, 6))}
          </strong>
          <button className="ghost" onClick={() => setMonday(addDays(monday, 7))}>
            →
          </button>
          <button className="ghost" onClick={() => setMonday(mondayOf(new Date()))}>
            Today
          </button>
        </div>
        {isManager && (
          <div className="actions">
            <button className="primary" onClick={generate} disabled={busy || shifts.length === 0}>
              {busy ? 'Working…' : '✨ Auto-schedule this week'}
            </button>
          </div>
        )}
      </div>

      {error && <p className="error">{error}</p>}

      {proposal && (
        <div className="card proposal">
          <div>
            <strong>Proposed schedule</strong>
            <p className="small">
              {proposal.assignments.length} slots filled
              {unfilledTotal > 0 ? `, ${unfilledTotal} could not be filled (nobody available)` : ', every shift covered'}.
              Hours:{' '}
              {Object.entries(proposal.hours_by_user)
                .map(([id, h]) => `${names.get(Number(id)) ?? '?'} ${h}h`)
                .join(' · ')}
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

      <div className="week">
        {days.map((d) => {
          const dayShifts = shifts.filter((s) => s.date === isoDate(d))
          return (
            <div key={isoDate(d)} className="day">
              <div className="day-head">{formatDay(d)}</div>
              {dayShifts.length === 0 && <div className="muted small empty">—</div>}
              {dayShifts.map((s) => {
                const staff = staffFor(s)
                const missing = s.required_staff - staff.length
                return (
                  <div key={s.id} className={missing > 0 ? 'shift understaffed' : 'shift'}>
                    <div className="shift-title">
                      <span>{s.title}</span>
                      {isManager && (
                        <button className="chip-x" aria-label="Delete shift" onClick={() => removeShift(s.id)}>
                          ×
                        </button>
                      )}
                    </div>
                    <div className="small">
                      {shortTime(s.start_time)}–{shortTime(s.end_time)}
                    </div>
                    <div className="small staff">
                      {staff.length ? staff.join(', ') : 'Unassigned'}
                      {isManager && missing > 0 && <span className="missing"> · needs {missing}</span>}
                    </div>
                  </div>
                )
              })}
            </div>
          )
        })}
      </div>

      {!isManager && shifts.length === 0 && <p className="muted">You have no shifts this week.</p>}

      {isManager && (
        <form className="card" onSubmit={addShift}>
          <h2>Add a shift</h2>
          <div className="row wrap">
            <label>
              Title
              <input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required maxLength={80} />
            </label>
            <label>
              Date
              <input
                type="date"
                value={form.date}
                onChange={(e) => {
                  setForm({ ...form, date: e.target.value })
                  if (e.target.value) setMonday(mondayOf(parseDate(e.target.value)))
                }}
                required
              />
            </label>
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
          <button className="primary">Add shift</button>
        </form>
      )}
    </div>
  )
}
