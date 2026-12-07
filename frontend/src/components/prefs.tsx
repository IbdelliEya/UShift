import { createContext, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'

export type Theme = 'system' | 'light' | 'dark'
export type TextSize = 'normal' | 'large' | 'larger'

interface Prefs {
  theme: Theme
  textSize: TextSize
  highContrast: boolean
  setTheme: (t: Theme) => void
  setTextSize: (s: TextSize) => void
  setHighContrast: (v: boolean) => void
}

const PrefsContext = createContext<Prefs | null>(null)

function read<T extends string>(key: string, fallback: T): T {
  try {
    return (localStorage.getItem(key) as T | null) ?? fallback
  } catch {
    return fallback
  }
}

function save(key: string, value: string) {
  try {
    localStorage.setItem(key, value)
  } catch {
    /* storage can be unavailable (private mode); the setting then lasts for this visit only */
  }
}

/** Display preferences: colour theme, text size and high contrast. Saved in this browser. */
export function PrefsProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(() => read('ss_theme', 'system'))
  const [textSize, setTextSize] = useState<TextSize>(() => read('ss_text', 'normal'))
  const [highContrast, setHighContrast] = useState(() => read<string>('ss_contrast', 'off') === 'on')

  useEffect(() => {
    const root = document.documentElement
    root.dataset.theme = theme
    root.dataset.text = textSize
    root.dataset.contrast = highContrast ? 'high' : 'normal'
    save('ss_theme', theme)
    save('ss_text', textSize)
    save('ss_contrast', highContrast ? 'on' : 'off')
  }, [theme, textSize, highContrast])

  return (
    <PrefsContext.Provider value={{ theme, textSize, highContrast, setTheme, setTextSize, setHighContrast }}>
      {children}
    </PrefsContext.Provider>
  )
}

export function usePrefs(): Prefs {
  const ctx = useContext(PrefsContext)
  if (!ctx) throw new Error('usePrefs must be used inside PrefsProvider')
  return ctx
}
