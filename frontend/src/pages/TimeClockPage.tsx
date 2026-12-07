import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { useToast } from '../components/toast'
import { formatDateTime, sinceText } from '../dates'
import type { MyTime, TeamHours, User } from '../types'

function worked(from: string, to: string | null, breakMinutes: number): string {
  const ms = (to ? new Date(to) : new Date()).getTime() - new Date(from).getTime()
  const minutes = Math.max(0, Math.round(ms / 60000) - breakMinutes)
  return `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, '0')}`
}

export default function TimeClockPage({ user }: { user: User }) {
  const toast = useToast()
  const [mine, setMine] = useState<MyTime | null>(null)
  const [team, setTeam] = useState<TeamHours[]>([])
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    setMine(await api<MyTime>('/api/timeclock/me'))
    if (user.role === 'manager') setTeam(await api<TeamHours[]>('/api/timeclock/team'))
  }, [user.role])

  useEffect(() => {
    const first = setTimeout(() => load().catch(() => {}), 0)
    const timer = setInterval(() => load().catch(() => {}), 30000)
    return () => {
      clearTimeout(first)
      clearInterval(timer)
    }
  }, [load])

  async function act(path: string, done: string) {
    setBusy(true)
    try {
      await api(`/api/timeclock/${path}`, { method: 'POST' })
      toast(done)
      await load()
    } catch (e) {
      toast(e instanceof Error ? e.message : 'Something went wrong', 'error')
    } finally {
      setBusy(false)
    }
  }

  const clockedIn = Boolean(mine?.open_entry)
  const onBreak = Boolean(mine?.on_break_since)

  return (
    <div className="grid two">
      <section className="card">
        <h2>My hours</h2>
        <div className="clock-row" aria-live="polite">
          <span className={`dot ${onBreak ? 'break' : clockedIn ? 'on' : ''}`}>
            {onBreak ? `On break (${sinceText(mine!.on_break_since!)})` : clockedIn ? 'Clocked in' : 'Clocked out'}
          </span>
          <div className="actions">
            {!clockedIn && (
              <button className="primary small-btn" disabled={busy} onClick={() => act('clock-in', 'Clocked in')}>
                Clock in
              </button>
            )}
            {clockedIn && !onBreak && (
              <>
                <button className="secondary small-btn" disabled={busy} onClick={() => act('break-start', 'Break started')}>
                  Start break
                </button>
                <button className="primary danger small-btn" disabled={busy} onClick={() => act('clock-out', 'Clocked out')}>
                  Clock out
                </button>
              </>
            )}
            {onBreak && (
              <button className="primary small-btn" disabled={busy} onClick={() => act('break-end', 'Break ended')}>
                End break
              </button>
            )}
          </div>
        </div>
        <p className="big">{mine?.hours_this_week ?? 0} h</p>
        <p className="muted small">worked this week, breaks not counted</p>

        <h3>Recent entries</h3>
        <table>
          <thead>
            <tr>
              <th scope="col">Clock in</th>
              <th scope="col" className="num">Breaks</th>
              <th scope="col" className="num">Worked</th>
            </tr>
          </thead>
          <tbody>
            {mine?.entries.length === 0 && (
              <tr>
                <td colSpan={3} className="muted small">
                  No entries this week.
                </td>
              </tr>
            )}
            {mine?.entries.map((e) => (
              <tr key={e.id}>
                <td>{formatDateTime(e.clock_in)}</td>
                <td className="num">{e.break_minutes} min</td>
                <td className="num">{e.clock_out ? worked(e.clock_in, e.clock_out, e.break_minutes) : 'in progress'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {user.role === 'manager' && (
        <section className="card">
          <h2>Team this week</h2>
          <table>
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Now</th>
                <th scope="col" className="num">Hours</th>
              </tr>
            </thead>
            <tbody>
              {team.map((row) => (
                <tr key={row.user_id}>
                  <td>{row.name}</td>
                  <td>
                    {row.on_break ? (
                      <span className="dot break">On break</span>
                    ) : row.clocked_in ? (
                      <span className="dot on">Working</span>
                    ) : (
                      <span className="dot">Off</span>
                    )}
                  </td>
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
