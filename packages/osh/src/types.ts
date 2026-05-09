export interface OshTip {
  title: string
  body: string
}

export interface OshScreen {
  title: string
  summary: string
  tips: OshTip[]
  docsUrl?: string
}

/** Keys are route paths: "/dashboard", "/menu/intake", "/invoices/*" (wildcard for dynamic segments) */
export type OshContent = Record<string, OshScreen>

export interface OshConfig {
  content: OshContent
  /** Position of the floating help button. Default: 'bottom-right' */
  buttonPosition?: 'bottom-right' | 'bottom-left'
  /** CSS color for the panel header and button background. Default: '#0f172a' */
  accentColor?: string
  /** App name shown in the panel footer. Default: 'On Screen Help' */
  appName?: string
}
