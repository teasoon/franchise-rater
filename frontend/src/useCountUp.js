import { useEffect, useRef, useState } from 'react'

function prefersReducedMotion() {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

const SKIP_ANIMATION =
  typeof import.meta !== 'undefined' &&
  (import.meta.env?.MODE === 'test' ||
    prefersReducedMotion() ||
    typeof requestAnimationFrame !== 'function')

/**
 * Animate a number from its previous value to `target`.
 * Falls back to the final value when animation is unavailable or reduced.
 */
export default function useCountUp(target, duration = 750) {
  const [value, setValue] = useState(() => {
    if (target == null) return null
    return SKIP_ANIMATION ? target : 0
  })
  const fromRef = useRef(SKIP_ANIMATION ? (target ?? 0) : 0)
  const frameRef = useRef(0)

  useEffect(() => {
    if (target == null || Number.isNaN(target)) {
      setValue(null)
      return undefined
    }
    if (SKIP_ANIMATION) {
      fromRef.current = target
      setValue(target)
      return undefined
    }

    const from = fromRef.current
    const start = typeof performance !== 'undefined' ? performance.now() : Date.now()

    const step = (now) => {
      const t = Math.min(1, (now - start) / duration)
      const eased = 1 - Math.pow(1 - t, 3)
      setValue(from + (target - from) * eased)
      if (t < 1) {
        frameRef.current = requestAnimationFrame(step)
      } else {
        fromRef.current = target
        setValue(target)
      }
    }

    frameRef.current = requestAnimationFrame(step)
    return () => cancelAnimationFrame(frameRef.current)
  }, [target, duration])

  return value
}
