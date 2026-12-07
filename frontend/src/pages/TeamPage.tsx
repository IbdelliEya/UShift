import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import { WEEKDAYS, shortTime } from '../dates'
import type { Availability, User } from '../types'

export default function TeamPage() {
  const [team, setTeam] = useState<User[]>([])
  const [availability, setAvailability] = useState<Availability[]>([])
  const [form, setForm] = useState({ name: '', email: '', password: '', max_hours_per_week: 40 })
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const load = useCallback(async () => {
    const [t, a] = await Promise.all([
      api<User[]>('/api/team'),
      api<Availability[]>('/api/availability/team'),
    ])
    setTeam(t)
    setAvailability(a)
  }, [])

  useEffect(() => {
    load().catch((e) => setError(e.message))
  }, [load])

  async function addEmployee(e: FormEvent) {
    e.preventDefault()
    setError('')
    setMessage('')
    try {
      await api('/api/team', { method: 'POST', body: form })
      setMessage(`${form.name} was added. Share their email and password with them so they can log in.`)
      setForm({ name: '', email: '', password: '', max_hours_per_week: 40 })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add employee')
    }
  }

  async function updateHours(member: User, hours: number) {
    if (!hours || hours < 1 || hours > 60) return
    await api(`/api/team/${member.id}`, { method: 'PATCH', body: { max_hours_per_week: hours } })
    await load()
  }

  async function remove(member: User) {
    if (!confirm(`Remove ${member.name} from the team?`)) return
    await api(`/api/team/${member.id}`, { method: 'DELETE' })
    await load()
  }

  const employees = team.filter((m) => m.role === 'employee')

  return (
    <div className="grid two">
      <section className="card">
        <h2>Team</h2>
        {employees.length === 0 && <p className="muted">No employees yet. Add your first one.</p>}
        <ul className="list">
          {employees.map((m) => {
            const windows = availability.filter((a) => a.user_id === m.id)
            return (
              <li key={m.id} className="member">
                <div>
                  <strong>{m.name}</strong>
                  <div className="muted small">{m.email}</div>
                  <div className="small">
                    {windows.length === 0
                      ? 'No availability yet'
                      : windows
                          .map((w) => `${WEEKDAYS[w.weekday].slice(0, 3)} ${shortTime(w.start_time)}–${shortTime(w.end_time)}`)
                          .join(' · ')}
                  </div>
                </div>
                <div className="member-actions">
                  <label className="inline small">
                    Max h/week
                    <input
                      type="number"
                      min={1}
                      max={60}
                      defaultValue={m.max_hours_per_week}
                      onBlur={(e) => updateHours(m, Number(e.target.value))}
                    />
                  </label>
                  <button className="ghost danger" onClick={() => remove(m)}>
                    Remove
                  </button>
                </div>
              </li>
            )
          })}
        </ul>
      </section>

      <form className="card" onSubmit={addEmployee}>
        <h2>Add an employee</h2>
        <label>
          Name
          <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required minLength={2} />
        </label>
        <label>
          Email
          <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
        </label>
        <label>
          Temporary password
          <input
            type="password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            required
            minLength={8}
            autoComplete="new-password"
          />
        </label>
        <label>
          Max hours per week
          <input
            type="number"
            min={1}
            max={60}
            value={form.max_hours_per_week}
            onChange={(e) => setForm({ ...form, max_hours_per_week: Number(e.target.value) })}
          />
        </label>
        {error && <p className="error">{error}</p>}
        {message && <p className="success">{message}</p>}
        <button className="primary">Add employee</button>
      </form>
    </div>
  )
}
