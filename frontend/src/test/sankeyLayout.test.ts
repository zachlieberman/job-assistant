import { describe, expect, it } from 'vitest'
import {
  actualNodeValues,
  centerLinkBundles,
  compressValue,
  filterForwardGraph,
  placeNodeLabels,
  rebalanceColumns,
  type LayoutLink,
  type LayoutNode,
} from '../lib/sankeyLayout'

describe('compressValue', () => {
  it('shrinks the gap between huge and tiny stages', () => {
    const rejected = compressValue(130)
    const accepted = compressValue(1)
    expect(rejected / accepted).toBeLessThan(20)
    expect(rejected / accepted).toBeCloseTo(Math.pow(130, 0.42), 5)
  })
})

describe('filterForwardGraph', () => {
  it('drops back-edges and remaps dense indices', () => {
    const { nodes, links } = filterForwardGraph(
      [{ name: 'applied' }, { name: 'recruiter_screen' }, { name: 'rejected' }],
      [
        { source: 0, target: 1, value: 5 },
        { source: 1, target: 0, value: 2 },
        { source: 1, target: 2, value: 3 },
      ],
    )
    expect(nodes.map((n) => n.name)).toEqual(['applied', 'recruiter_screen', 'rejected'])
    expect(links).toEqual([
      { source: 0, target: 1, value: 5 },
      { source: 1, target: 2, value: 3 },
    ])
  })
})

describe('rebalanceColumns', () => {
  it('gives tiny nodes a readable height and fills the column', () => {
    const nodes: LayoutNode[] = [
      { name: 'rejected', x0: 100, x1: 116, y0: 0, y1: 200 },
      { name: 'accepted', x0: 100, x1: 116, y0: 210, y1: 212 },
      { name: 'active', x0: 100, x1: 116, y0: 220, y1: 320 },
    ]
    rebalanceColumns(nodes, 0, 400, 32, 16, 4)
    const heights = nodes.map((n) => (n.y1 ?? 0) - (n.y0 ?? 0))
    expect(Math.min(...heights)).toBeGreaterThanOrEqual(32)
    expect(nodes[0].y0).toBeGreaterThanOrEqual(0)
    expect(nodes[2].y1).toBeLessThanOrEqual(400)
    expect(nodes[1].y0).toBeGreaterThan(nodes[0].y1!)
    expect(nodes[2].y0).toBeGreaterThan(nodes[1].y1!)
    // Column should consume nearly the full height (edge pads only).
    expect(nodes[2].y1! - nodes[0].y0!).toBeGreaterThan(350)
  })

  it('grows a solo mid-funnel node into a centered readable band', () => {
    const nodes: LayoutNode[] = [
      { name: 'applied', x0: 0, x1: 16, y0: 0, y1: 400 },
      { name: 'recruiter_screen', x0: 50, x1: 66, y0: 300, y1: 330 },
    ]
    rebalanceColumns(nodes, 0, 400, 28, 16, 4)
    const midNode = nodes[1]
    const h = (midNode.y1 ?? 0) - (midNode.y0 ?? 0)
    const mid = ((midNode.y0 ?? 0) + (midNode.y1 ?? 0)) / 2
    expect(h).toBeGreaterThan(90)
    expect(h).toBeLessThanOrEqual(160)
    expect(mid).toBeCloseTo(200, 0)
  })

  it('lets the leftmost Applied node fill the chart height', () => {
    const nodes: LayoutNode[] = [
      { name: 'applied', x0: 0, x1: 16, y0: 100, y1: 140 },
    ]
    rebalanceColumns(nodes, 0, 400, 28, 16, 4)
    expect(nodes[0].y0).toBe(4)
    expect(nodes[0].y1).toBe(396)
  })
})

describe('centerLinkBundles', () => {
  it('centers outgoing and incoming stacks inside tall nodes', () => {
    const out: LayoutLink = { value: 4, width: 20, source: 0, target: 1 }
    const inn: LayoutLink = { value: 4, width: 20, source: 0, target: 1 }
    const node: LayoutNode = {
      name: 'applied',
      y0: 0,
      y1: 100,
      sourceLinks: [out],
      targetLinks: [inn],
    }
    out.source = node
    inn.target = node
    centerLinkBundles([node])
    expect(out.y0).toBe(50)
    expect(inn.y1).toBe(50)
  })

  it('scales link widths down when they exceed the node height', () => {
    const a: LayoutLink = { value: 10, width: 80, source: 0, target: 1 }
    const b: LayoutLink = { value: 10, width: 80, source: 0, target: 1 }
    const node: LayoutNode = {
      name: 'applied',
      y0: 0,
      y1: 100,
      sourceLinks: [a, b],
      targetLinks: [],
    }
    a.source = node
    b.source = node
    centerLinkBundles([node])
    expect((a.width ?? 0) + (b.width ?? 0)).toBeCloseTo(100, 5)
    expect(a.y0).toBeGreaterThan(0)
  })
})

describe('placeNodeLabels', () => {
  it('labels edges beside bars and mid stages above their nodes', () => {
    const nodes: LayoutNode[] = [
      { name: 'applied', x0: 0, x1: 16, y0: 0, y1: 80, value: 40 },
      { name: 'interview', x0: 100, x1: 116, y0: 20, y1: 60, value: 10 },
      { name: 'rejected', x0: 200, x1: 216, y0: 0, y1: 40, value: 20 },
      { name: 'active', x0: 200, x1: 216, y0: 42, y1: 80, value: 20 },
    ]
    const labels = placeNodeLabels(
      nodes,
      { applied: 'Applied', interview: 'Interview', rejected: 'Rejected', active: 'Active' },
      13,
    )
    expect(labels[0].anchor).toBe('end')
    expect(labels[1].anchor).toBe('middle')
    expect(labels[1].y).toBeLessThan(nodes[1].y0!)
    expect(labels[2].anchor).toBe('start')
    expect(labels[3].anchor).toBe('start')
    expect(Math.abs(labels[3].y - labels[2].y)).toBeGreaterThanOrEqual(17)
  })
})

describe('actualNodeValues', () => {
  it('uses uncompressed link totals for labels', () => {
    const applied: LayoutNode = { name: 'applied' }
    const rejected: LayoutNode = { name: 'rejected' }
    const links: LayoutLink[] = [
      { source: applied, target: rejected, value: Math.sqrt(130), actualValue: 130 },
    ]
    const values = actualNodeValues([applied, rejected], links)
    expect(values.get(applied)).toBe(130)
    expect(values.get(rejected)).toBe(130)
  })
})
