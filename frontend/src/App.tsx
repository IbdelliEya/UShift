import { useEffect, useRef, useState } from 'react'
import { useAuth } from './auth'
import DisplayMenu from './components/DisplayMenu'
import AuthPage from './pages/AuthPage'
import AvailabilityPage from './pages/AvailabilityPage'
import ChatPage from './pages/ChatPage'
import SchedulePage from './pages/SchedulePage'
import TeamPage from './pages/TeamPage'
import TimeClockPage from './pages/TimeClockPage'
import TodayPage from './pages/TodayPage'

type Tab = 'today' | 'schedule' | 'team' | 'availability' | 'hours' | 'chat'

const TABS: { id: Tab; label: string; icon: string; managerOnly?: boolean; employeeOnly?: boolean }[] = [
  { id: 'today', label: 'Today', icon: '◉' },
  { id: 'schedule', label: 'Schedule', icon: '▦' },
  { id: 'team', label: 'Team', icon: '☺', managerOnly: true },
  { id: 'availability', label: 'Availability', icon: '◷', employeeOnly: true },
  { id: 'hours', label: 'Hours', icon: '⧗' },
  { id: 'chat', label: 'Chat', icon: '✉' },
]

export default function App() {
  const { user, loading, logout } = useAuth()
  const [tab, setTab] = useState<Tab>('today')
  const heading = useRef<HTMLHeadingElement | null>(null)

  // Move focus to the page title when the page changes, so screen readers announce it.
  useEffect(() => {
    heading.current?.focus()
  }, [tab])

  if (loading) return <div className="center muted">Loading…</div>
  if (!user) return <AuthPage />

  const isManager = user.role === 'manager'
  const tabs = TABS.filter((t) => (isManager ? !t.employeeOnly : !t.managerOnly))
  const current = tabs.find((t) => t.id === tab) ?? tabs[0]

  return (
    <div className="shell">
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <aside className="sidebar">
        <div className="brand">
          <img src="/favicon.svg" alt="" width={30} height={30} />
          <span>ShiftSync</span>
        </div>
        <nav aria-label="Main">
          <ul className="nav">
            {tabs.map((t) => (
              <li key={t.id}>
                <button
                  className={tab === t.id ? 'nav-item active' : 'nav-item'}
                  aria-current={tab === t.id ? 'page' : undefined}
                  onClick={() => setTab(t.id)}
                >
                  <span className="nav-icon" aria-hidden="true">
                    {t.icon}
                  </span>
                  <span>{t.label}</span>
                </button>
              </li>
            ))}
          </ul>
        </nav>
        <div className="sidebar-foot">
          <div className="avatar" aria-hidden="true">
            {user.name
              .split(' ')
              .map((p) => p[0])
              .slice(0, 2)
              .join('')}
          </div>
          <div className="who">
            <strong>{user.name}</strong>
            <span className="badge">{user.role}</span>
          </div>
        </div>
      </aside>

      <div className="main-col">
        <header className="topbar">
          <h1 ref={heading} tabIndex={-1}>
            {current.label}
          </h1>
          <div className="top-actions">
            <DisplayMenu />
            <button className="ghost" onClick={logout}>
              Log out
            </button>
          </div>
        </header>

        <main id="main" className="content">
          {current.id === 'today' && <TodayPage user={user} onOpenSchedule={() => setTab('schedule')} />}
          {current.id === 'schedule' && <SchedulePage user={user} />}
          {current.id === 'team' && <TeamPage />}
          {current.id === 'availability' && <AvailabilityPage />}
          {current.id === 'hours' && <TimeClockPage user={user} />}
          {current.id === 'chat' && <ChatPage user={user} />}
        </main>
      </div>
    </div>
  )
}
