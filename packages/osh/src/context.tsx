import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
} from 'react'
import type { ReactNode } from 'react'
import { useLocation } from 'react-router-dom'
import type { OshConfig, OshScreen } from './types'

interface OshCtx {
  isOpen: boolean
  open(): void
  close(): void
  toggle(): void
  currentScreen: OshScreen | undefined
  resolvedConfig: Required<OshConfig>
}

const OshContext = createContext<OshCtx | null>(null)

function matchScreen(
  content: OshConfig['content'],
  pathname: string,
): OshScreen | undefined {
  // Exact match
  if (content[pathname]) return content[pathname]

  // Walk up: try "prefix/*" then "prefix" for dynamic segments
  const segments = pathname.split('/')
  for (let i = segments.length - 1; i >= 2; i--) {
    const prefix = segments.slice(0, i).join('/')
    if (content[prefix + '/*']) return content[prefix + '/*']
    if (content[prefix]) return content[prefix]
  }

  return undefined
}

export function OshProvider({
  children,
  config,
}: {
  children: ReactNode
  config: OshConfig
}) {
  const [isOpen, setIsOpen] = useState(false)
  const { pathname } = useLocation()

  const open = useCallback(() => setIsOpen(true), [])
  const close = useCallback(() => setIsOpen(false), [])
  const toggle = useCallback(() => setIsOpen((v) => !v), [])

  const currentScreen = useMemo(
    () => matchScreen(config.content, pathname),
    [config.content, pathname],
  )

  const resolvedConfig = useMemo<Required<OshConfig>>(
    () => ({
      buttonPosition: 'bottom-right',
      accentColor: '#0f172a',
      appName: 'On Screen Help',
      ...config,
    }),
    [config],
  )

  const value = useMemo<OshCtx>(
    () => ({ isOpen, open, close, toggle, currentScreen, resolvedConfig }),
    [isOpen, open, close, toggle, currentScreen, resolvedConfig],
  )

  return <OshContext.Provider value={value}>{children}</OshContext.Provider>
}

export function useOshCtx(): OshCtx {
  const ctx = useContext(OshContext)
  if (!ctx) throw new Error('OSH: wrap your app with <OshProvider>')
  return ctx
}
