export const devices = ['Workstation', 'Server', 'Router', 'Switch', 'Firewall'] as const
export const services = ['Web', 'Files', 'Mail', 'Identity']
export type Kind = typeof devices[number]
export interface Device {
  id: string; kind: Kind; name: string; address: string; segment: string; services: string[]
  blocked?: string[]; os: string; isolated: boolean; hardened: boolean; policy: string; x: number; y: number
}
export interface Edge { a: string; b: string }
export interface Topology { nodes: Device[]; edges: Edge[] }
export interface Lab { name: string; revision: number; topology: Topology }

export function device(kind: Kind, nodes: Device[]): Device {
  let n = 1
  while (nodes.some(node => node.address.split('/')[0] === '10.40.1.' + n)) n++
  const i = nodes.length
  return {
    id: crypto.randomUUID(), kind, name: kind + ' ' + n, address: '10.40.1.' + n + '/24',
    segment: 'Office', services: kind === 'Server' ? ['Files', 'Identity'] : [],
    os: kind === 'Workstation' ? 'Windows' : kind === 'Server' ? 'Linux' : 'Appliance',
    isolated: false, hardened: false, policy: 'Allow', x: 100 + (i % 5) * 200, y: 80 + (Math.floor(i / 5) % 4) * 110,
  }
}

export function starter(): Lab {
  const nodes: Device[] = []
  const edges: Edge[] = []
  for (const kind of ['Workstation', 'Switch', 'Firewall', 'Server'] as Kind[]) {
    const next = device(kind, nodes)
    next.x = 110 + nodes.length * 260
    next.y = 245
    if (kind === 'Server') { next.segment = 'Restricted'; next.address = '10.40.2.10/24' }
    if (nodes.length) edges.push({ a: nodes.at(-1)!.id, b: next.id })
    nodes.push(next)
  }
  return { name: 'Office training network', revision: 0, topology: { nodes, edges } }
}
