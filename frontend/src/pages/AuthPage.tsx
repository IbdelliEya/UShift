import { useState } from 'react'
import type { FormEvent } from 'react'
import { useAuth } from '../auth'

export default function AuthPage() {
  const { login, register } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [businessName, setBusinessName] = useState('')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (mode === 'login') await login(email, password)
      else await register(businessName, name, email, password)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth">
      <div className="auth-intro">
        <img src="/favicon.svg" alt="" width={48} height={48} />
        <h1>ShiftSync</h1>
        <p>Smart shift scheduling for small businesses: plan the week in one click, track hours and keep the team in touch.</p>
      </div>

      <form className="card auth-card" onSubmit={submit}>
        <h2>{mode === 'login' ? 'Welcome back' : 'Create your business'}</h2>

        {mode === 'register' && (
          <>
            <label>
              Business name
              <input value={businessName} onChange={(e) => setBusinessName(e.target.value)} required minLength={2} />
            </label>
            <label>
              Your name
              <input value={name} onChange={(e) => setName(e.target.value)} required minLength={2} />
            </label>
          </>
        )}
        <label>
          Email
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={mode === 'register' ? 8 : 1}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
          />
        </label>
        {mode === 'register' && <p className="hint">At least 8 characters, with letters and numbers.</p>}

        {error && <p className="error">{error}</p>}
        <button className="primary" disabled={busy}>
          {busy ? 'Please wait…' : mode === 'login' ? 'Log in' : 'Create account'}
        </button>

        <p className="switch">
          {mode === 'login' ? 'New manager?' : 'Already have an account?'}{' '}
          <button
            type="button"
            className="link"
            onClick={() => {
              setMode(mode === 'login' ? 'register' : 'login')
              setError('')
            }}
          >
            {mode === 'login' ? 'Create a business' : 'Log in'}
          </button>
        </p>
        {mode === 'login' && <p className="hint">Employees get their login from their manager.</p>}
      </form>
    </div>
  )
}
