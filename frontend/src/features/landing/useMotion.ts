import { useEffect, useRef, useState } from 'react'
import type { RefObject } from 'react'

/** True where nothing should move: the person asked for that, or the browser cannot say. */
export function useStill(): boolean {
  const [still] = useState(
    () =>
      typeof window.matchMedia !== 'function' ||
      window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  )
  return still
}

/** Whether the element is on screen, so nothing runs where nobody can see it. */
export function useOnScreen<T extends Element>(margin = '0px'): [RefObject<T>, boolean] {
  const ref = useRef<T>(null)
  const [on, setOn] = useState(() => typeof IntersectionObserver !== 'function')
  useEffect(() => {
    if (!ref.current || typeof IntersectionObserver !== 'function') return
    const watch = new IntersectionObserver(([entry]) => setOn(entry.isIntersecting), {
      rootMargin: margin,
    })
    watch.observe(ref.current)
    return () => watch.disconnect()
  }, [margin])
  return [ref, on]
}
