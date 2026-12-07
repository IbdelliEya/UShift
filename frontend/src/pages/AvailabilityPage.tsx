import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import { WEEKDAYS, shortTime } from '../dates'
import type { Availability } from '../types'

export default function AvailabilityPage() {
  const [windows, setWindows] = useState<Availability[]>([])
  const [form, setForm] = useState({ weekday: 0, start_time: '09:00', end_time: '17:00' })
  const [error, setError] = useState('')

  const load = useCallback(async () => setWindows(await api<Availability[]>('/api/availability/me')), [])

  useEffect(() => {
    load().catch((e) => setError(e.message))
  }, [load])

  async function add(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      await api('/api/availability/me', { method: 'POST', body: form })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save')
    }
  }

  async function remove(id: number) {
    await api(`/api/availability/me/${id}`, { method: 'DELETE' })
    await load()
  }

  return (
    <div className="grid two">
      <section className="card">
        <h2>When can you work?</h2>
        <p className="muted">Your manager's automatic scheduling only gives you shifts inside these times.</p>
        {WEEKDAYS.map((day, i) => {
          const mine = windows.filter((w) => w.weekday === i)
          return (
            <div key={day} className="day-row">
              <span className="day-name">{day}</span>
              <div className="chips">
                {mine.length === 0 && <span className="muted small">Not available</span>}
                {mine.map((w) => (
                  <span key={w.id} className="chip">
                    {shortTime(w.start_time)}–{shortTime(w.end_time)}
                    <button className="chip-x" aria-label="Remove" onClick={() => remove(w.id)}>
                      ×
                    </button>
                  </span>
                ))}
              </div>
            </div>
          )
        })}
      </section>

      <form className="card" onSubmit={add}>
        <h2>Add a time window</h2>
        <label>
          Day
          <select value={form.weekday} onChange={(e) => setForm({ ...form, weekday: Number(e.target.value) })}>
            {WEEKDAYS.map((d, i) => (
              <option key={d} value={i}>
                {d}
              </option>
            ))}
          </select>
        </label>
        <div className="row">
          <label>
            From
            <input type="time" value={form.start_time} onChange={(e) => setForm({ ...form, start_time: e.target.value })} required />
          </label>
          <label>
            To
            <input type="time" value={form.end_time} onChange={(e) => setForm({ ...form, end_time: e.target.value })} required />
          </label>
        </div>
        {error && <p className="error">{error}</p>}
        <button className="primary">Add</button>
      </form>
    </div>
  )
}
