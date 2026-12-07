import { useState } from 'react'
import { useAuth } from './auth'
import AuthPage from './pages/AuthPage'
import AvailabilityPage from './pages/AvailabilityPage'
import ChatPage from './pages/ChatPage'
import SchedulePage from './pages/SchedulePage'
import TeamPage from './pages/TeamPage'
import TimeClockPage from './pages/TimeClockPage'

type Tab = 'schedule' | 'team' | 'availability' | 'timeclock' | 'chat'

const TABS: { id: Tab; label: string; managerOnly?: boolean; employeeOnly?: boolean }[] = [
  { id: 'schedule', label: 'Schedule' },
  { id: 'team', label: 'Team', managerOnly: true },
  { id: 'availability', label: 'My availability', employeeOnly: true },
  { id: 'timeclock', label: 'Time clock' },
  { id: 'chat', label: 'Team chat' },
]

export default function App() {
  const { user, loading, logout } = useAuth()
  const [tab, setTab] = useState<Tab>('schedule')

  if (loading) return <div className="center muted">Loading…</div>
  if (!user) return <AuthPage />

  const isManager = user.role === 'manager'
  const tabs = TABS.filter((t) => (isManager ? !t.employeeOnly : !t.managerOnly))

  return (
    <div className="layout">
      <header className="topbar">
        <div className="brand">
          <img src="/favicon.svg" alt="" width={28} height={28} />
          <span>ShiftSync</span>
        </div>
        <nav className="tabs">
          {tabs.map((t) => (
            <button key={t.id} className={tab === t.id ? 'tab active' : 'tab'} onClick={() => setTab(t.id)}>
              {t.label}
            </button>
          ))}
        </nav>
        <div className="user">
          <span>
            {user.name} <span className="badge">{user.role}</span>
          </span>
          <button className="ghost" onClick={logout}>
            Log out
          </button>
        </div>
      </header>

      <main className="content">
        {tab === 'schedule' && <SchedulePage user={user} />}
        {tab === 'team' && isManager && <TeamPage />}
        {tab === 'availability' && <AvailabilityPage />}
        {tab === 'timeclock' && <TimeClockPage user={user} />}
        {tab === 'chat' && <ChatPage user={user} />}
      </main>
    </div>
  )
}
