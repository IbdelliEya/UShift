import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { formatDateTime } from '../dates'
import type { MyTime, TeamHours, User } from '../types'

function duration(from: string, to: string | null): string {
  const ms = (to ? new Date(to) : new Date()).getTime() - new Date(from).getTime()
  const minutes = Math.max(0, Math.round(ms / 60000))
  return `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, '0')}m`
}

export default function TimeClockPage({ user }: { user: User }) {
  const [mine, setMine] = useState<MyTime | null>(null)
  const [team, setTeam] = useState<TeamHours[]>([])
  const [error, setError] = useState('')
  const [, setTick] = useState(0)

  const load = useCallback(async () => {
    setMine(await api<MyTime>('/api/timeclock/me'))
    if (user.role === 'manager') setTeam(await api<TeamHours[]>('/api/timeclock/team'))
  }, [user.role])

  useEffect(() => {
    load().catch((e) => setError(e.message))
    const timer = setInterval(() => setTick((t) => t + 1), 30000)
    return () => clearInterval(timer)
  }, [load])

  async function toggle() {
    setError('')
    try {
      await api(mine?.open_entry ? '/api/timeclock/clock-out' : '/api/timeclock/clock-in', { method: 'POST' })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    }
  }

  const working = Boolean(mine?.open_entry)

  return (
    <div className="grid two">
      <section className="card clock">
        <h2>{working ? 'You are clocked in' : 'You are clocked out'}</h2>
        {working && mine?.open_entry && (
          <p className="big">{duration(mine.open_entry.clock_in, null)}</p>
        )}
        <button className={working ? 'primary danger big-btn' : 'primary big-btn'} onClick={toggle}>
          {working ? 'Clock out' : 'Clock in'}
        </button>
        <p className="muted">This week: {mine?.hours_this_week ?? 0} h</p>
        {error && <p className="error">{error}</p>}

        <h3>Recent entries</h3>
        <ul className="list">
          {mine?.entries.length === 0 && <li className="muted small">No entries this week.</li>}
          {mine?.entries.map((e) => (
            <li key={e.id} className="small entry">
              <span>{formatDateTime(e.clock_in)}</span>
              <span>{e.clock_out ? duration(e.clock_in, e.clock_out) : 'in progress'}</span>
            </li>
          ))}
        </ul>
      </section>

      {user.role === 'manager' && (
        <section className="card">
          <h2>Team hours this week</h2>
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Status</th>
                <th className="num">Hours</th>
              </tr>
            </thead>
            <tbody>
              {team.map((row) => (
                <tr key={row.user_id}>
                  <td>{row.name}</td>
                  <td>{row.clocked_in ? <span className="dot on">Working</span> : <span className="dot">Off</span>}</td>
                  <td className="num">{row.hours}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </div>
  )
}
