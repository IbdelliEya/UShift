import { useEffect, useRef, useState } from 'react'
import { usePrefs } from './prefs'
import type { TextSize, Theme } from './prefs'

/** Accessibility and display settings: theme, text size, contrast. */
export default function DisplayMenu() {
  const { theme, textSize, highContrast, setTheme, setTextSize, setHighContrast } = usePrefs()
  const [open, setOpen] = useState(false)
  const panel = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    const onClick = (e: MouseEvent) => {
      if (panel.current && !panel.current.parentElement?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onClick)
    panel.current?.querySelector<HTMLElement>('button, input')?.focus()
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onClick)
    }
  }, [open])

  const themes: { id: Theme; label: string }[] = [
    { id: 'system', label: 'Auto' },
    { id: 'light', label: 'Light' },
    { id: 'dark', label: 'Dark' },
  ]
  const sizes: { id: TextSize; label: string }[] = [
    { id: 'normal', label: 'A' },
    { id: 'large', label: 'A+' },
    { id: 'larger', label: 'A++' },
  ]

  return (
    <div className="menu-wrap">
      <button
        className="ghost icon-btn"
        aria-expanded={open}
        aria-controls="display-menu"
        onClick={() => setOpen(!open)}
        title="Display and accessibility"
      >
        <span aria-hidden="true">Aa</span>
        <span className="sr-only">Display and accessibility settings</span>
      </button>
      {open && (
        <div className="menu" id="display-menu" ref={panel} role="group" aria-label="Display settings">
          <fieldset>
            <legend>Theme</legend>
            <div className="segmented">
              {themes.map((t) => (
                <button key={t.id} aria-pressed={theme === t.id} onClick={() => setTheme(t.id)}>
                  {t.label}
                </button>
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend>Text size</legend>
            <div className="segmented">
              {sizes.map((s) => (
                <button key={s.id} aria-pressed={textSize === s.id} onClick={() => setTextSize(s.id)}>
                  {s.label}
                </button>
              ))}
            </div>
          </fieldset>
          <label className="check">
            <input type="checkbox" checked={highContrast} onChange={(e) => setHighContrast(e.target.checked)} />
            High contrast
          </label>
        </div>
      )}
    </div>
  )
}
