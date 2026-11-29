const stations = [0, 1, 2, 3]

export function EvidenceDepth({ active }: { active: number }) {
  return <div className="evidence-depth">
    <div className="depth-field">
      <div className="depth-grid" />
      <div className="depth-rail">
        {stations.map(index => <i key={index} className={index === active ? 'depth-station current' : 'depth-station'} />)}
        <i className="depth-trace" />
      </div>
    </div>
  </div>
}

export function bindPointerDepth(root: HTMLElement) {
  const preference = matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)')
  let active: HTMLElement | undefined
  let bounds: DOMRect | undefined

  const reset = () => {
    active?.style.removeProperty('--pointer-rx')
    active?.style.removeProperty('--pointer-ry')
    active = undefined
    bounds = undefined
  }
  const move = (event: PointerEvent) => {
    if (!preference.matches || event.pointerType !== 'mouse' || !(event.target instanceof Element)) return
    const control = event.target.closest<HTMLElement>('button:not(:disabled):not(.mobile-scrim), a[href]:not(.skip), summary')
    if (control !== active) {
      reset()
      if (!control || !root.contains(control) || control.getAttribute('aria-disabled') === 'true') return
      // Text links keep their inline layout. Controls with their own box can lift as a unit.
      if (getComputedStyle(control).display === 'inline') return
      bounds = control.getBoundingClientRect()
      if (!bounds.width || !bounds.height) return
      control.dataset.pointerDepth = ''
      active = control
    }
    if (!active || !bounds) return
    const x = Math.max(-1, Math.min(1, 2 * (event.clientX - bounds.left) / bounds.width - 1))
    const y = Math.max(-1, Math.min(1, 2 * (event.clientY - bounds.top) / bounds.height - 1))
    active.style.setProperty('--pointer-rx', `${(-y * 7).toFixed(2)}deg`)
    active.style.setProperty('--pointer-ry', `${(x * 8).toFixed(2)}deg`)
  }

  root.addEventListener('pointermove', move, { passive: true })
  root.addEventListener('pointerleave', reset)
  window.addEventListener('scroll', reset, { capture: true, passive: true })
  window.addEventListener('resize', reset)
  preference.addEventListener('change', reset)
  return () => {
    root.removeEventListener('pointermove', move)
    root.removeEventListener('pointerleave', reset)
    window.removeEventListener('scroll', reset, true)
    window.removeEventListener('resize', reset)
    preference.removeEventListener('change', reset)
    reset()
  }
}
