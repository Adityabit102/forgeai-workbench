const signs = {
  next: '→', back: '←', submit: '↑', down: '↓', close: '×',
  add: '+', branch: '›', menu: '≡', alert: '!', complete: '✓', wait: '',
} as const

export function Sign({ name }: { name: keyof typeof signs }) {
  return <span className={`sign sign-${name}`} aria-hidden="true">{signs[name]}</span>
}

export function FileMark({ name }: { name: string }) {
  const extension = name.split('.').at(-1)?.slice(0, 4).toUpperCase() || 'FILE'
  return <span className="file-mark" aria-hidden="true">{extension}</span>
}
