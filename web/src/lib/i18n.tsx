import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import type { Text } from './analysis'

export type Lang = 'en' | 'fr'
type Value = {
  lang: Lang
  setLang: (lang: Lang) => void
  /** Pick the current language. */
  t: (text: Text) => string
  /** Numbers and shares in the current language: num(5.4, 1) and pct(0.7). */
  num: (value: number, digits?: number) => string
  pct: (share: number) => string
}
const Context = createContext<Value | null>(null)

const SAVED = 'chosen-lang'

/** English, unless the link asks for French or the visitor picked it before. */
function initial(): Lang {
  const asked = new URLSearchParams(location.search).get('lang')
  if (asked === 'en' || asked === 'fr') return asked
  try {
    const saved = localStorage.getItem(SAVED)
    if (saved === 'en' || saved === 'fr') return saved
  } catch { /* storage can be blocked */ }
  return 'en'
}

export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(initial)
  useEffect(() => {
    document.documentElement.lang = lang
    document.title = lang === 'fr'
      ? 'Space Retail : ce que font vos clients en rayon'
      : 'Space Retail: what shoppers do in your store'
  }, [lang])
  const value = useMemo<Value>(() => ({
    lang,
    setLang: (next) => {
      setLang(next)
      try { localStorage.setItem(SAVED, next) } catch { /* storage can be blocked */ }
    },
    t: (text) => text[lang],
    num: (v, digits = 0) =>
      new Intl.NumberFormat(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v),
    pct: (v) => new Intl.NumberFormat(lang, { style: 'percent', maximumFractionDigits: 0 }).format(v),
  }), [lang])
  return <Context.Provider value={value}>{children}</Context.Provider>
}

export function useLang(): Value {
  const value = useContext(Context)
  if (!value) throw new Error('useLang needs LangProvider')
  return value
}
