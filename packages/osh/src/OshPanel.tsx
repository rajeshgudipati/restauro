import { createPortal } from 'react-dom'
import { useOshCtx } from './context'

export function OshPanel() {
  const { isOpen, close, currentScreen, resolvedConfig } = useOshCtx()

  if (typeof document === 'undefined') return null

  const panel = (
    <>
      {/* Backdrop */}
      <div
        aria-hidden="true"
        onClick={close}
        style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(0,0,0,0.22)',
          zIndex: 9001,
          opacity: isOpen ? 1 : 0,
          pointerEvents: isOpen ? 'auto' : 'none',
          transition: 'opacity 0.25s ease',
        }}
      />

      {/* Slide-over panel */}
      <div
        role="dialog"
        aria-modal="true"
        aria-label="On Screen Help"
        style={{
          position: 'fixed',
          top: 0,
          right: 0,
          height: '100%',
          width: 320,
          background: '#fff',
          zIndex: 9002,
          display: 'flex',
          flexDirection: 'column',
          boxShadow: '-8px 0 40px rgba(0,0,0,0.18)',
          transform: isOpen ? 'translateX(0)' : 'translateX(100%)',
          transition: 'transform 0.3s cubic-bezier(0.4,0,0.2,1)',
          fontFamily: 'system-ui, -apple-system, sans-serif',
        }}
      >
        {/* ── Header ── */}
        <div
          style={{
            background: resolvedConfig.accentColor,
            padding: '16px 18px',
            display: 'flex',
            alignItems: 'flex-start',
            justifyContent: 'space-between',
            gap: 12,
            flexShrink: 0,
          }}
        >
          <div style={{ minWidth: 0 }}>
            <div
              style={{
                color: 'rgba(255,255,255,0.45)',
                fontSize: 10,
                fontWeight: 700,
                letterSpacing: '0.12em',
                textTransform: 'uppercase',
                marginBottom: 5,
              }}
            >
              On Screen Help
            </div>
            <div
              style={{
                color: '#fff',
                fontWeight: 600,
                fontSize: 15,
                lineHeight: 1.3,
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
            >
              {currentScreen?.title ?? 'Help'}
            </div>
          </div>
          <button
            onClick={close}
            aria-label="Close help panel"
            style={{
              flexShrink: 0,
              background: 'rgba(255,255,255,0.12)',
              border: '1px solid rgba(255,255,255,0.18)',
              color: '#fff',
              cursor: 'pointer',
              width: 28,
              height: 28,
              borderRadius: 6,
              fontSize: 20,
              lineHeight: 1,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              padding: 0,
              marginTop: 2,
            }}
          >
            ×
          </button>
        </div>

        {/* ── Body ── */}
        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            padding: '20px 18px',
          }}
        >
          {currentScreen ? (
            <>
              {/* Summary */}
              <p
                style={{
                  color: '#475569',
                  fontSize: 13,
                  lineHeight: 1.65,
                  margin: '0 0 20px',
                }}
              >
                {currentScreen.summary}
              </p>

              {/* Tips */}
              {currentScreen.tips.length > 0 && (
                <div>
                  <div
                    style={{
                      fontSize: 10,
                      fontWeight: 700,
                      letterSpacing: '0.1em',
                      textTransform: 'uppercase',
                      color: '#94a3b8',
                      marginBottom: 10,
                    }}
                  >
                    Tips &amp; Shortcuts
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {currentScreen.tips.map((tip, i) => (
                      <div
                        key={i}
                        style={{
                          background: '#f8fafc',
                          border: '1px solid #e2e8f0',
                          borderRadius: 8,
                          padding: '11px 13px',
                        }}
                      >
                        <div
                          style={{
                            fontWeight: 600,
                            fontSize: 12.5,
                            color: '#1e293b',
                            marginBottom: 4,
                          }}
                        >
                          {tip.title}
                        </div>
                        <div
                          style={{
                            fontSize: 12,
                            color: '#64748b',
                            lineHeight: 1.6,
                          }}
                        >
                          {tip.body}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Docs link */}
              {currentScreen.docsUrl && (
                <a
                  href={currentScreen.docsUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 4,
                    fontSize: 12,
                    color: resolvedConfig.accentColor,
                    fontWeight: 600,
                    textDecoration: 'none',
                    marginTop: 18,
                  }}
                >
                  Full documentation →
                </a>
              )}
            </>
          ) : (
            <div
              style={{
                color: '#94a3b8',
                fontSize: 13,
                textAlign: 'center',
                paddingTop: 48,
                lineHeight: 1.6,
              }}
            >
              <div style={{ fontSize: 36, marginBottom: 12 }}>📖</div>
              <div>No help content available for this page yet.</div>
            </div>
          )}
        </div>

        {/* ── Footer ── */}
        <div
          style={{
            borderTop: '1px solid #f1f5f9',
            padding: '10px 18px',
            display: 'flex',
            alignItems: 'center',
            gap: 7,
            flexShrink: 0,
          }}
        >
          <div
            style={{
              width: 6,
              height: 6,
              borderRadius: '50%',
              background: '#22c55e',
              flexShrink: 0,
            }}
          />
          <span style={{ fontSize: 11, color: '#94a3b8' }}>
            {resolvedConfig.appName}
          </span>
        </div>
      </div>
    </>
  )

  return createPortal(panel, document.body)
}
