import { useState } from 'react'
import type { ReactNode } from 'react'
import { useOshCtx } from './context'

interface OshTooltipProps {
  title: string
  body: string
  children: ReactNode
  /** Preferred placement. Default: 'top' */
  placement?: 'top' | 'bottom'
}

/**
 * Wrap any element to show a contextual tooltip on hover.
 * The tooltip style matches the OSH panel chrome.
 */
export function OshTooltip({
  title,
  body,
  children,
  placement = 'top',
}: OshTooltipProps) {
  const [visible, setVisible] = useState(false)
  useOshCtx() // ensure we're inside OshProvider

  const above = placement === 'top'

  return (
    <span
      style={{ position: 'relative', display: 'inline-flex' }}
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
      onFocus={() => setVisible(true)}
      onBlur={() => setVisible(false)}
    >
      {children}

      {visible && (
        <span
          role="tooltip"
          style={{
            position: 'absolute',
            ...(above
              ? { bottom: 'calc(100% + 8px)', top: 'auto' }
              : { top: 'calc(100% + 8px)', bottom: 'auto' }),
            left: 0,
            width: 240,
            background: '#1e293b',
            color: '#fff',
            borderRadius: 8,
            padding: '10px 13px',
            boxShadow: '0 8px 28px rgba(0,0,0,0.22)',
            zIndex: 9999,
            pointerEvents: 'none',
            fontFamily: 'system-ui, -apple-system, sans-serif',
          }}
        >
          <div
            style={{
              fontWeight: 600,
              fontSize: 12,
              marginBottom: 5,
              color: '#fff',
            }}
          >
            {title}
          </div>
          <div
            style={{
              fontSize: 11.5,
              color: '#94a3b8',
              lineHeight: 1.55,
            }}
          >
            {body}
          </div>
          {/* Arrow */}
          <div
            aria-hidden="true"
            style={{
              position: 'absolute',
              ...(above
                ? { top: '100%', borderTopColor: '#1e293b', borderBottomColor: 'transparent' }
                : { bottom: '100%', borderBottomColor: '#1e293b', borderTopColor: 'transparent' }),
              left: 16,
              border: '5px solid transparent',
            }}
          />
        </span>
      )}
    </span>
  )
}
