import type { CSSProperties } from 'react'
import { useOshCtx } from './context'

interface OshButtonProps {
  /** Override the fixed position; useful if you want to embed the button inline */
  style?: CSSProperties
  className?: string
}

export function OshButton({ style, className }: OshButtonProps) {
  const { toggle, isOpen, resolvedConfig } = useOshCtx()

  const pos: CSSProperties =
    resolvedConfig.buttonPosition === 'bottom-left'
      ? { bottom: 24, left: 24 }
      : { bottom: 24, right: 24 }

  const base: CSSProperties = {
    position: 'fixed',
    zIndex: 9000,
    width: 40,
    height: 40,
    borderRadius: '50%',
    border: '2px solid rgba(255,255,255,0.15)',
    cursor: 'pointer',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    background: resolvedConfig.accentColor,
    color: '#fff',
    fontSize: 18,
    fontWeight: 700,
    fontFamily: 'system-ui, sans-serif',
    lineHeight: 1,
    boxShadow: '0 4px 14px rgba(0,0,0,0.3)',
    transition: 'transform 0.15s ease, box-shadow 0.15s ease',
    userSelect: 'none',
    ...pos,
    ...style,
  }

  return (
    <button
      onClick={toggle}
      aria-label={isOpen ? 'Close help panel' : 'Open help panel'}
      title="On Screen Help (press ? to toggle)"
      style={base}
      className={className}
      onMouseEnter={(e) => {
        const el = e.currentTarget as HTMLButtonElement
        el.style.transform = 'scale(1.12)'
        el.style.boxShadow = '0 6px 20px rgba(0,0,0,0.35)'
      }}
      onMouseLeave={(e) => {
        const el = e.currentTarget as HTMLButtonElement
        el.style.transform = 'scale(1)'
        el.style.boxShadow = '0 4px 14px rgba(0,0,0,0.3)'
      }}
    >
      {isOpen ? '×' : '?'}
    </button>
  )
}
