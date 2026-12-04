import { useEffect, useRef } from 'react'
import { select } from 'd3-selection'
import { sankey, sankeyLinkHorizontal, SankeyNode as D3SankeyNode, SankeyLink as D3SankeyLink } from 'd3-sankey'
import type { SankeyData } from '../api/client'
import {
  DEFAULT_NODE_PADDING,
  DEFAULT_NODE_WIDTH,
  MIN_LINK_WIDTH,
  actualNodeValues,
  centerLinkBundles,
  compressValue,
  filterForwardGraph,
  placeNodeLabels,
  rebalanceColumns,
  sortLinksForLessCrossing,
  verticalRank,
  type LayoutLink,
  type LayoutNode,
} from '../lib/sankeyLayout'

export const STATUS_COLORS: Record<string, string> = {
  active: '#475569',
  applied: '#60a5fa',
  recruiter_screen: '#a78bfa',
  interview: '#f59e0b',
  final_interview: '#fb923c',
  offer: '#34d399',
  accepted: '#3DDC97',
  declined: '#C47A5A',
  rejected: '#f87171',
}

export const STATUS_LABELS: Record<string, string> = {
  active: 'Active',
  applied: 'Applied',
  recruiter_screen: 'Recruiter Screen',
  interview: 'Interview',
  final_interview: 'Final Interview',
  offer: 'Offer',
  accepted: 'Accepted',
  declined: 'Declined',
  rejected: 'Rejected',
}

/** Pointer or focus position (viewport px) plus the text to show in a tooltip. */
export interface SankeyHover {
  text: string
  x: number
  y: number
}

interface Props {
  data: SankeyData
  width?: number
  height?: number
  /** Overrides for the built-in status colors. */
  colors?: Record<string, string>
  labelColor?: string
  labels?: Record<string, string>
  fontSize?: number
  linkOpacity?: number
  /** Left-hand space reserved for Applied / early-stage labels. */
  leftLabelSpace?: number
  /** Right-hand space reserved for terminal node labels. */
  labelSpace?: number
  /** When set, nodes become keyboard focusable and report hover/focus. */
  onHover?: (hover: SankeyHover | null) => void
}

function hoverAt(event: Event, text: string): SankeyHover {
  if (event instanceof MouseEvent) return { text, x: event.clientX, y: event.clientY }
  const box = (event.currentTarget as Element).getBoundingClientRect()
  return { text, x: box.left + box.width / 2, y: box.top }
}

export default function ApplicationJourneySankey({
  data,
  width = 700,
  height = 340,
  colors,
  labelColor = '#e2e8f0',
  labels,
  fontSize = 12,
  linkOpacity = 0.45,
  leftLabelSpace = 118,
  labelSpace = 140,
  onHover,
}: Props) {
  const svgRef = useRef<SVGSVGElement>(null)
  const onHoverRef = useRef(onHover)
  onHoverRef.current = onHover
  const palette = colors ? { ...STATUS_COLORS, ...colors } : STATUS_COLORS
  const paletteKey = JSON.stringify(palette)
  const names = labels ? { ...STATUS_LABELS, ...labels } : STATUS_LABELS
  const namesKey = JSON.stringify(names)

  useEffect(() => {
    if (!svgRef.current || !data.nodes.length) return
    const svg = select(svgRef.current)
    svg.selectAll('*').remove()

    // Extra top pad so mid-column labels can sit above their bars.
    const margin = { top: 28, right: labelSpace, bottom: 12, left: leftLabelSpace }
    const innerW = Math.max(40, width - margin.left - margin.right)
    const innerH = Math.max(40, height - margin.top - margin.bottom)

    const g = svg.append('g').attr('transform', `translate(${margin.left},${margin.top})`)

    type N = D3SankeyNode<{ name: string }, { actualValue?: number }>
    type L = D3SankeyLink<{ name: string }, { actualValue?: number }>

    const { nodes: filteredNodes, links: forwardLinks } = filterForwardGraph(data.nodes, data.links)
    if (!filteredNodes.length) return

    const layoutLinks = forwardLinks.map((l) => ({
      source: l.source,
      target: l.target,
      value: compressValue(l.value),
      actualValue: l.value,
    }))

    const layout = sankey<{ name: string }, { actualValue?: number }>()
      .nodeWidth(DEFAULT_NODE_WIDTH)
      .nodePadding(DEFAULT_NODE_PADDING)
      .nodeSort((a, b) => verticalRank(a.name) - verticalRank(b.name))
      .extent([[0, 0], [innerW, innerH]])

    const graph = layout({
      nodes: filteredNodes.map((n) => ({ ...n })),
      links: layoutLinks,
    })

    rebalanceColumns(graph.nodes as LayoutNode[], 0, innerH)
    sortLinksForLessCrossing(graph.nodes as LayoutNode[])
    centerLinkBundles(graph.nodes as LayoutNode[])

    const totals = actualNodeValues(graph.nodes as LayoutNode[], graph.links as LayoutLink[])
    for (const node of graph.nodes) {
      node.value = totals.get(node as LayoutNode) ?? node.value
    }

    // Paint thick exit bands first so the thinner success path stays on top.
    const orderedLinks = [...(graph.links as L[])].sort(
      (a, b) => (b.width ?? 0) - (a.width ?? 0),
    )

    g.append('g')
      .attr('class', 'sankey-links')
      .selectAll('path')
      .data(orderedLinks)
      .join('path')
      .attr('d', sankeyLinkHorizontal())
      .attr('fill', 'none')
      .attr('stroke', (d) => palette[(d.source as N).name] ?? '#cbd5e1')
      .attr('stroke-width', (d) => Math.max(MIN_LINK_WIDTH, d.width ?? 1))
      .attr('stroke-linecap', 'butt')
      .attr('opacity', (d) => {
        // Thin success-path ribbons need more ink than the big Rejected/Active bands.
        const w = d.width ?? 1
        if (w < 24) return Math.min(0.92, linkOpacity + 0.32)
        if (w > 70) return Math.max(0.22, linkOpacity - 0.28)
        return linkOpacity
      })
      .on('pointerenter', (event, d) => {
        const from = names[(d.source as N).name] ?? (d.source as N).name
        const to = names[(d.target as N).name] ?? (d.target as N).name
        const count = d.actualValue ?? d.value
        onHoverRef.current?.(hoverAt(event, `${from} to ${to}: ${count}`))
      })
      .on('pointerleave', () => onHoverRef.current?.(null))

    const node = g.append('g')
      .attr('class', 'sankey-nodes')
      .selectAll('g')
      .data(graph.nodes as N[])
      .join('g')

    if (onHoverRef.current) {
      const describe = (d: N) => `${names[d.name] ?? d.name}: ${d.value ?? 0}`
      node
        .attr('class', 'sankey-node')
        .attr('tabindex', 0)
        .attr('role', 'img')
        .attr('aria-label', (d) => describe(d))
        .on('pointerenter focus', (event, d) => onHoverRef.current?.(hoverAt(event, describe(d))))
        .on('pointerleave blur', () => onHoverRef.current?.(null))
    }

    node.append('rect')
      .attr('x', (d) => d.x0 ?? 0)
      .attr('y', (d) => d.y0 ?? 0)
      .attr('width', (d) => (d.x1 ?? 0) - (d.x0 ?? 0))
      .attr('height', (d) => Math.max(1, (d.y1 ?? 0) - (d.y0 ?? 0)))
      .attr('fill', (d) => palette[d.name] ?? '#94a3b8')
      .attr('rx', 3)

    const labelData = placeNodeLabels(graph.nodes as LayoutNode[], names, fontSize)
    g.append('g')
      .attr('class', 'sankey-labels')
      .selectAll('text')
      .data(labelData)
      .join('text')
      .attr('x', (d) => d.x)
      .attr('y', (d) => d.y)
      .attr('dy', '0.35em')
      .attr('text-anchor', (d) => d.anchor)
      .attr('font-size', fontSize)
      .attr('font-weight', 500)
      .attr('fill', labelColor)
      .text((d) => d.text)
  }, [
    data,
    width,
    height,
    paletteKey,
    namesKey,
    labelColor,
    leftLabelSpace,
    labelSpace,
    fontSize,
    linkOpacity,
  ])

  if (!data.nodes.length) {
    return (
      <div className="flex items-center justify-center h-32 text-slate-500 text-sm">
        No journey data yet — status changes will appear here.
      </div>
    )
  }

  return (
    <svg
      ref={svgRef}
      width={width}
      height={height}
      className="w-full"
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="xMidYMid meet"
    />
  )
}
