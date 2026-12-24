export const pages = {
  dashboard: 'Dashboard',
  intelligence: 'Threat Intelligence',
  range: 'Cyber Range',
  forensics: 'Forensics',
  phishing: 'Phishing Analysis',
  investigations: 'Investigations',
  reports: 'Reports',
  settings: 'Settings',
} as const

export type Page = keyof typeof pages

export function parseRoute(hash: string): { page: Page; id: string } {
  const [page, id] = hash.replace(/^#\/?/, '').split('/')
  if (!Object.hasOwn(pages, page)) return { page: 'dashboard', id: '' }
  return { page: page as Page, id: /^[a-zA-Z0-9-]+$/.test(id ?? '') ? id : '' }
}
