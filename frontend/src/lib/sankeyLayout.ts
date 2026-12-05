/** Shared helpers for readable Sankey layouts when stage volumes are heavily skewed. */

export const DEPTH_ORDER = [
  'applied',
  'recruiter_screen',
  'interview',
  'final_interview',
  'offer',
  'accepted',
  'declined',
  'rejected',
  'active',
] as const

/** Top → bottom within a column: exits first, pipeline next, still-active last. */
export const VERTICAL_ORDER = [
  'rejected',
  'declined',
  'accepted',
  'offer',
  'final_interview',
  'interview',
  'recruiter_screen',
  'applied',
  'active',
] as const

/** Soften extreme ratios so mid-funnel and Accepted stay visible next to Rejected/Active. */
export const VALUE_COMPRESS_EXPONENT = 0.42

export const MIN_NODE_HEIGHT = 32
export const MIN_LINK_WIDTH = 3.5
export const DEFAULT_NODE_PADDING = 20
export const DEFAULT_NODE_WIDTH = 18
/** Leave a little air at the top/bottom of each column after packing. */
export const COLUMN_EDGE_PAD = 4
/** Solo mid-funnel stages grow toward this fraction of chart height. */
export const SOLO_TARGET_FRACTION = 0.4

export function depthRank(name: string): number {
  const i = (DEPTH_ORDER as readonly string[]).indexOf(name)
  return i === -1 ? DEPTH_ORDER.length : i
}

export function verticalRank(name: string): number {
  const i = (VERTICAL_ORDER as readonly string[]).indexOf(name)
  return i === -1 ? VERTICAL_ORDER.length : i
}

export function compressValue(value: number, exponent = VALUE_COMPRESS_EXPONENT): number {
  return Math.pow(Math.max(0, value), exponent)
}

export interface IndexedLink {
  source: number
  target: number
  value: number
}

export interface NamedNode {
  name: string
}

/** Drop back-edges (cycles) and remap surviving nodes/links to a dense index space. */
export function filterForwardGraph(
  nodes: NamedNode[],
  links: IndexedLink[],
): { nodes: NamedNode[]; links: IndexedLink[] } {
  const forward = links.filter(
    (l) => depthRank(nodes[l.source].name) < depthRank(nodes[l.target].name),
  )
  const used = new Set(forward.flatMap((l) => [l.source, l.target]))
  const remap = new Map<number, number>()
  const nextNodes = nodes
    .map((n, i) => ({ n, i }))
    .filter(({ i }) => used.has(i))
    .map(({ n, i }, newIdx) => {
      remap.set(i, newIdx)
      return { ...n }
    })
  const nextLinks = forward.map((l) => ({
    source: remap.get(l.source)!,
    target: remap.get(l.target)!,
    value: l.value,
  }))
  return { nodes: nextNodes, links: nextLinks }
}

export interface LayoutNode {
  name: string
  x0?: number
  x1?: number
  y0?: number
  y1?: number
  value?: number
  sourceLinks?: LayoutLink[]
  targetLinks?: LayoutLink[]
}

export interface LayoutLink {
  value: number
  width?: number
  y0?: number
  y1?: number
  source: LayoutNode | number
  target: LayoutNode | number
  /** True count for labels/tooltips when `value` was compressed for layout. */
  actualValue?: number
}

/**
 * Re-pack each column:
 * - multi-node columns fill the chart (with a height floor) so Accepted stays visible
 * - solo mid-funnel columns grow to a readable band in the vertical middle, not a thin strip
 */
export function rebalanceColumns(
  nodes: LayoutNode[],
  innerTop: number,
  innerBottom: number,
  minHeight = MIN_NODE_HEIGHT,
  minGap = 16,
  edgePad = COLUMN_EDGE_PAD,
): void {
  const columns = new Map<number, LayoutNode[]>()
  for (const node of nodes) {
    const key = Math.round(node.x0 ?? 0)
    const col = columns.get(key)
    if (col) col.push(node)
    else columns.set(key, [node])
  }

  const leftEdge = Math.min(...nodes.map((n) => n.x0 ?? 0))
  const fullSpan = Math.max(1, innerBottom - innerTop)
  const span = Math.max(1, fullSpan - edgePad * 2)
  for (const col of columns.values()) {
    col.sort((a, b) => verticalRank(a.name) - verticalRank(b.name) || (a.y0 ?? 0) - (b.y0 ?? 0))
    const natural = col.map((n) => Math.max(minHeight, (n.y1 ?? 0) - (n.y0 ?? 0)))

    if (col.length === 1) {
      const node = col[0]
      const isLeftmost = Math.abs((node.x0 ?? 0) - leftEdge) < 1
      if (isLeftmost) {
        // Applied (or whatever starts the funnel) spans the chart so exit ribbons can fan cleanly.
        node.y0 = innerTop + edgePad
        node.y1 = innerBottom - edgePad
        continue
      }
      // Park mid-funnel stages in a readable band at chart center (not crushed low by Active).
      const target = Math.min(
        span * SOLO_TARGET_FRACTION,
        Math.max(minHeight, natural[0] * 2.8, span * 0.24),
      )
      const mid = innerTop + fullSpan / 2
      node.y0 = mid - target / 2
      node.y1 = mid + target / 2
      continue
    }

    const gaps = col.length - 1
    const gapBudget = gaps * minGap
    const body = Math.max(span - gapBudget, col.length * minHeight)
    // Boost very small terminals (Accepted) so they don't vanish beside Rejected/Active.
    const weights = natural.map((w, i) => (col[i].name === 'accepted' ? Math.max(w, body * 0.12) : w))
    const weightSum = weights.reduce((a, b) => a + b, 0) || 1
    let heights = weights.map((w) => Math.max(minHeight, (w / weightSum) * body))
    let heightSum = heights.reduce((a, b) => a + b, 0)
    if (heightSum > body) {
      const shrinkable = heights.map((h) => h - minHeight)
      const extra = heightSum - body
      const shrinkSum = shrinkable.reduce((a, b) => a + b, 0) || 1
      heights = heights.map((h, i) => h - (shrinkable[i] / shrinkSum) * extra)
      heightSum = heights.reduce((a, b) => a + b, 0)
    }
    const gap = (span - heightSum) / gaps
    let y = innerTop + edgePad
    col.forEach((node, i) => {
      const h = heights[i]
      node.y0 = y
      node.y1 = y + h
      y = node.y1 + gap
    })
  }
}

/** Order links top→bottom by the other end to cut down ribbon crossings. */
export function sortLinksForLessCrossing(nodes: LayoutNode[]): void {
  for (const node of nodes) {
    node.sourceLinks?.sort(
      (a, b) => ((a.target as LayoutNode).y0 ?? 0) - ((b.target as LayoutNode).y0 ?? 0),
    )
    node.targetLinks?.sort(
      (a, b) => ((a.source as LayoutNode).y0 ?? 0) - ((b.source as LayoutNode).y0 ?? 0),
    )
  }
}

/** Shrink link ribbons that no longer fit inside a rebalanced node. */
export function fitLinkWidthsToNodes(nodes: LayoutNode[]): void {
  for (const node of nodes) {
    const height = Math.max(1, (node.y1 ?? 0) - (node.y0 ?? 0))
    for (const links of [node.sourceLinks ?? [], node.targetLinks ?? []]) {
      const total = links.reduce((sum, l) => sum + (l.width ?? 0), 0)
      if (total <= height || total <= 0) continue
      const scale = height / total
      for (const link of links) link.width = (link.width ?? 0) * scale
    }
  }
}

/** Center each node's link bundles inside its (possibly expanded) bar. */
export function centerLinkBundles(nodes: LayoutNode[]): void {
  fitLinkWidthsToNodes(nodes)
  for (const node of nodes) {
    const y0 = node.y0 ?? 0
    const height = (node.y1 ?? 0) - y0
    const outs = node.sourceLinks ?? []
    const ins = node.targetLinks ?? []
    const outW = outs.reduce((sum, l) => sum + (l.width ?? 0), 0)
    const inW = ins.reduce((sum, l) => sum + (l.width ?? 0), 0)

    let y = y0 + Math.max(0, (height - outW) / 2)
    for (const link of outs) {
      const w = link.width ?? 0
      link.y0 = y + w / 2
      y += w
    }

    y = y0 + Math.max(0, (height - inW) / 2)
    for (const link of ins) {
      const w = link.width ?? 0
      link.y1 = y + w / 2
      y += w
    }
  }
}

export interface SankeyLabel {
  text: string
  x: number
  y: number
  anchor: 'start' | 'middle' | 'end'
}

/** Place labels beside edge columns; float mid-stage labels above their nodes. */
export function placeNodeLabels(
  nodes: LayoutNode[],
  names: Record<string, string>,
  fontSize: number,
  pad = 8,
): SankeyLabel[] {
  if (!nodes.length) return []
  const leftEdge = Math.min(...nodes.map((n) => n.x0 ?? 0))
  const rightEdge = Math.max(...nodes.map((n) => n.x1 ?? 0))
  const labels: SankeyLabel[] = nodes.map((node) => {
    const atLeft = Math.abs((node.x0 ?? 0) - leftEdge) < 1
    const atRight = Math.abs((node.x1 ?? 0) - rightEdge) < 1
    const value = node.value ?? 0
    const text = `${names[node.name] ?? node.name} (${value})`
    const midY = ((node.y0 ?? 0) + (node.y1 ?? 0)) / 2
    if (atRight) {
      return { text, x: (node.x1 ?? 0) + pad, y: midY, anchor: 'start' as const }
    }
    if (atLeft) {
      return { text, x: (node.x0 ?? 0) - pad, y: midY, anchor: 'end' as const }
    }
    // Mid columns: sit clearly above the bar so labels stay out of the flow ribbons.
    return {
      text,
      x: ((node.x0 ?? 0) + (node.x1 ?? 0)) / 2,
      y: (node.y0 ?? 0) - fontSize * 1.25,
      anchor: 'middle' as const,
    }
  })

  const minGap = fontSize + 4
  // Edge labels share an x column and need vertical spacing. Mid-stage labels
  // sit above different columns — leave them on one baseline so they stay clear of bars.
  const collide = (side: Exclude<SankeyLabel['anchor'], 'middle'>) => {
    const group = labels.filter((label) => label.anchor === side).sort((a, b) => a.y - b.y)
    for (let i = 1; i < group.length; i++) {
      if (group[i].y - group[i - 1].y < minGap) group[i].y = group[i - 1].y + minGap
    }
    for (let i = group.length - 2; i >= 0; i--) {
      if (group[i + 1].y - group[i].y < minGap) group[i].y = group[i + 1].y - minGap
    }
  }
  collide('start')
  collide('end')

  return labels
}

/** True node totals from uncompressed link values (incoming wins when present). */
export function actualNodeValues(
  nodes: LayoutNode[],
  links: LayoutLink[],
): Map<LayoutNode, number> {
  const incoming = new Map<LayoutNode, number>()
  const outgoing = new Map<LayoutNode, number>()
  for (const link of links) {
    const actual = link.actualValue ?? link.value
    const source = link.source as LayoutNode
    const target = link.target as LayoutNode
    outgoing.set(source, (outgoing.get(source) ?? 0) + actual)
    incoming.set(target, (incoming.get(target) ?? 0) + actual)
  }
  const values = new Map<LayoutNode, number>()
  for (const node of nodes) {
    const inn = incoming.get(node) ?? 0
    const out = outgoing.get(node) ?? 0
    values.set(node, inn > 0 ? inn : out)
  }
  return values
}
