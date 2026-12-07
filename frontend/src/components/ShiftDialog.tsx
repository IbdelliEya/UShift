import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import { formatDay, fromMinutes, parseDate, shortTime, toMinutes } from '../dates'
import type { Candidate, Shift } from '../types'
import Dialog from './Dialog'
import Timeline from './Timeline'
import { useToast } from './toast'

// A manager may overrule these; a clash with another shift can't be overruled.
const OVERRIDABLE = ['Not available', 'Would go over']

/** Everything about one shift: details, who works it, their breaks, and who could cover it. */
export default function ShiftDialog({
  shift,
  onClose,
  onChanged,
}: {
  shift: Shift
  onClose: () => void
  onChanged: () => Promise<void>
}) {
  const toast = useToast()
  const [current, setCurrent] = useState(shift)
  const [candidates, setCandidates] = useState<Candidate[] | null>(null)
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState({
    title: shift.title,
    date: shift.date,
    start_time: shortTime(shift.start_time),
    end_time: shortTime(shift.end_time),
    required_staff: shift.required_staff,
  })
  const missing = current.required_staff - current.assigned.length

  async function loadCandidates() {
    setCandidates(await api<Candidate[]>(`/api/shifts/${current.id}/candidates`))
  }

  useEffect(() => {
    if (missing > 0) {
      const t = setTimeout(() => {
        api<Candidate[]>(`/api/shifts/${shift.id}/candidates`).then(setCandidates).catch(() => {})
      }, 0)
      return () => clearTimeout(t)
    }
  }, [shift.id, missing])

  async function setStaff(ids: number[], message: string) {
    try {
      const updated = await api<Shift>(`/api/shifts/${current.id}/assign`, { method: 'PUT', body: { user_ids: ids } })
      setCurrent(updated)
      toast(message)
      await onChanged()
      if (updated.required_staff > updated.assigned.length) await loadCandidates()
      else setCandidates(null)
    } catch (e) {
      toast(e instanceof Error ? e.message : 'Could not update', 'error')
    }
  }

  async function moveBreak(breakId: number, start: string) {
    try {
      await api(`/api/breaks/${breakId}`, { method: 'PATCH', body: { start_time: start } })
      const updated = (await api<Shift[]>(`/api/shifts?week=${current.date}`)).find((s) => s.id === current.id)
      if (updated) setCurrent(updated)
      toast('Break moved')
      await onChanged()
    } catch (e) {
      toast(e instanceof Error ? e.message : 'Could not move the break', 'error')
    }
  }

  async function save(e: FormEvent) {
    e.preventDefault()
    try {
      const updated = await api<Shift>(`/api/shifts/${current.id}`, { method: 'PUT', body: form })
      setCurrent(updated)
      setEditing(false)
      toast('Shift updated, breaks re-planned')
      await onChanged()
    } catch (err) {
      toast(err instanceof Error ? err.message : 'Could not save', 'error')
    }
  }

  async function remove() {
    if (!confirm(`Delete ${current.title} on ${formatDay(parseDate(current.date))}?`)) return
    await api(`/api/shifts/${current.id}`, { method: 'DELETE' })
    toast('Shift deleted')
    await onChanged()
    onClose()
  }

  const startMin = toMinutes(current.start_time)
  const endMin = toMinutes(current.end_time)
  const ids = current.assigned.map((a) => a.id)

  function breakOptions(duration: number): string[] {
    const options = []
    for (let m = startMin; m + duration <= endMin; m += 15) options.push(fromMinutes(m))
    return options
  }

  return (
    <Dialog title={`${current.title} · ${formatDay(parseDate(current.date))}`} onClose={onClose} wide>
      <div className="shift-summary">
        <span className="pill">
          {shortTime(current.start_time)}–{shortTime(current.end_time)}
        </span>
        <span className={missing > 0 ? 'pill warn' : 'pill ok'}>
          {current.assigned.length}/{current.required_staff} staffed
        </span>
        <span className="spacer" />
        <button className="ghost small-btn" onClick={() => setEditing(!editing)} aria-expanded={editing}>
          Edit shift
        </button>
        <button className="ghost danger small-btn" onClick={remove}>
          Delete
        </button>
      </div>

      {editing && (
        <form className="row wrap edit-form" onSubmit={save}>
          <label>
            Title
            <input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required maxLength={80} />
          </label>
          <label>
            Date
            <input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} required />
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
          <button className="primary">Save</button>
        </form>
      )}

      <h3>Who works this shift</h3>
      {current.assigned.length === 0 ? (
        <p className="muted">Nobody yet.</p>
      ) : (
        <>
          <Timeline
            title="Breaks for this shift"
            rows={current.assigned.map((a) => ({
              key: String(a.id),
              label: a.name,
              start: current.start_time,
              end: current.end_time,
              breaks: a.breaks,
            }))}
          />
          <ul className="people">
            {current.assigned.map((a) => (
              <li key={a.id}>
                <strong>{a.name}</strong>
                <div className="break-edit">
                  {a.breaks.length === 0 && <span className="muted small">No break (short shift)</span>}
                  {a.breaks.map((b) => {
                    const duration = toMinutes(b.end_time) - toMinutes(b.start_time)
                    return (
                      <label key={b.id} className="inline small">
                        <span className={`tag ${b.kind}`}>{b.kind === 'lunch' ? `Lunch ${duration}′` : 'Break 15′'}</span>
                        <select
                          value={shortTime(b.start_time)}
                          onChange={(e) => moveBreak(b.id, e.target.value)}
                          aria-label={`${a.name} ${b.kind} start time`}
                        >
                          {breakOptions(duration).map((o) => (
                            <option key={o}>{o}</option>
                          ))}
                        </select>
                      </label>
                    )
                  })}
                </div>
                <button
                  className="ghost danger small-btn"
                  onClick={() => setStaff(ids.filter((id) => id !== a.id), `${a.name} removed from the shift`)}
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>
          <p className="muted small">Breaks are planned automatically so the team is never all away at once. You can still move them.</p>
        </>
      )}

      <div className="card-head">
        <h3>{missing > 0 ? `Find cover (${missing} missing)` : 'Who else could work it'}</h3>
        {candidates === null && (
          <button className="ghost small-btn" onClick={loadCandidates}>
            Show suggestions
          </button>
        )}
      </div>
      {candidates && missing > 0 && !candidates.some((c) => c.eligible) && (
        <p className="cover-note">
          Nobody is free within their availability and hours. You can still assign someone below as an exception.
        </p>
      )}
      {candidates && (
        <ul className="candidates">
          {candidates.map((c) => (
            <li key={c.user_id} className={c.eligible ? 'eligible' : 'not-eligible'}>
              <div>
                <strong>{c.name}</strong>
                <span className="small muted">
                  {' '}
                  · {c.week_hours}/{c.max_hours} h this week
                </span>
                <div className="small">{c.eligible ? '✓ Available and has hours left' : c.reason}</div>
              </div>
              {c.eligible && (
                <button
                  className="primary small-btn"
                  disabled={missing <= 0}
                  onClick={() => setStaff([...ids, c.user_id], `${c.name} added to ${current.title}`)}
                >
                  Assign
                </button>
              )}
              {!c.eligible && missing > 0 && OVERRIDABLE.some((r) => c.reason.startsWith(r)) && (
                <button
                  className="ghost small-btn"
                  onClick={() => {
                    if (confirm(`${c.name}: ${c.reason}. Assign anyway?`))
                      setStaff([...ids, c.user_id], `${c.name} added as an exception`)
                  }}
                >
                  Assign anyway
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Dialog>
  )
}
