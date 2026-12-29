import { useEffect } from 'react'

export const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/** Adds .is-in to every [data-rise] and .shutter element once it enters the screen. */
export function useReveal() {
  useEffect(() => {
    const seen = new IntersectionObserver((entries) => {
      for (const e of entries) if (e.isIntersecting) {
        e.target.classList.add('is-in')
        seen.unobserve(e.target)
      }
    }, { rootMargin: '0px 0px -8% 0px' })
    const watch = () => document.querySelectorAll('[data-rise]:not(.is-in), .shutter:not(.is-in)')
      .forEach((el) => seen.observe(el))
    watch()
    const added = new MutationObserver(watch) // sections that render after their data arrives
    added.observe(document.body, { childList: true, subtree: true })
    return () => { seen.disconnect(); added.disconnect() }
  }, [])
}
