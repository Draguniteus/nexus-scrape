import { useCallback, useEffect, useRef, useState } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import type { GraphData, GraphNode, GraphLink } from '@/types/nexus';
import { useGraphStore } from '@/stores/useGraphStore';
import { ENTITY_COLORS, LINK_COLOR, LINK_HIGHLIGHT_COLOR } from '@/types/nexus';

interface GraphCanvasProps {
  width?: number;
  height?: number;
}

export function GraphCanvas({ width = 800, height = 600 }: GraphCanvasProps) {
  const { graphData, selectedNodeId, hoveredNodeId, highlightedLinks, setSelectedNode, setHoveredNode, highlightLinksForNode, clearHighlights } = useGraphStore();
  const fgRef = useRef<ReturnType<typeof ForceGraph2D> | null>(null);
  const [hoveredLink, setHoveredLink] = useState<string | null>(null);

  const handleNodeClick = useCallback((node: object) => {
    const n = node as GraphNode;
    setSelectedNode(n.id === selectedNodeId ? null : n.id);
    highlightLinksForNode(n.id);
  }, [selectedNodeId, setSelectedNode, highlightLinksForNode]);

  const handleNodeHover = useCallback((node: object | null) => {
    const n = node as GraphNode | null;
    setHoveredNode(n?.id ?? null);
  }, [setHoveredNode]);

  const handleBackgroundClick = useCallback(() => {
    setSelectedNode(null);
    clearHighlights();
  }, [setSelectedNode, clearHighlights]);

  const nodeCanvasObject = useCallback((node: object, ctx: CanvasRenderingContext2D, globalScale: number) => {
    const n = node as GraphNode & { x?: number; y?: number };
    if (n.x == null || n.y == null) return;

    const isSelected = n.id === selectedNodeId;
    const isHovered = n.id === hoveredNodeId;
    const size = Math.max(4, (n.val ?? 1) * 4);
    const color = n.color ?? ENTITY_COLORS[n.type as keyof typeof ENTITY_COLORS] ?? '#6366f1';

    // Outer glow for selected/hovered
    if (isSelected || isHovered) {
      ctx.beginPath();
      ctx.arc(n.x, n.y, size + 5, 0, 2 * Math.PI);
      ctx.fillStyle = `${color}44`;
      ctx.fill();
    }

    // Node circle
    ctx.beginPath();
    ctx.arc(n.x, n.y, size, 0, 2 * Math.PI);
    ctx.fillStyle = color;
    ctx.fill();

    // Risk ring (high risk = red ring)
    if (n.risk_score >= 75) {
      ctx.beginPath();
      ctx.arc(n.x, n.y, size + 2, 0, 2 * Math.PI);
      ctx.strokeStyle = '#ef4444';
      ctx.lineWidth = 1.5;
      ctx.stroke();
    } else if (n.risk_score >= 50) {
      ctx.beginPath();
      ctx.arc(n.x, n.y, size + 2, 0, 2 * Math.PI);
      ctx.strokeStyle = '#f97316';
      ctx.lineWidth = 1;
      ctx.stroke();
    }

    // Label
    if (globalScale >= 0.8) {
      const label = n.name.length > 20 ? n.name.slice(0, 18) + '…' : n.name;
      ctx.font = `${10 / globalScale}px sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      ctx.fillStyle = '#e2e8f0';
      ctx.fillText(label, n.x, n.y + size + 2);
    }
  }, [selectedNodeId, hoveredNodeId]);

  const linkCanvasObject = useCallback((link: object, ctx: CanvasRenderingContext2D) => {
    const l = link as GraphLink & { source: GraphNode & { x?: number; y?: number }; target: GraphNode & { x?: number; y?: number }; __indexColor?: string };
    if (l.source.x == null || l.source.y == null || l.target.x == null || l.target.y == null) return;

    const key = `${l.source.id}-${l.target.id}`;
    const isHL = highlightedLinks.has(key) || key === hoveredLink;

    ctx.beginPath();
    ctx.moveTo(l.source.x, l.source.y);
    ctx.lineTo(l.target.x, l.target.y);
    ctx.strokeStyle = isHL ? LINK_HIGHLIGHT_COLOR : LINK_COLOR;
    ctx.lineWidth = isHL ? 2 : 1;
    ctx.stroke();
  }, [highlightedLinks, hoveredLink]);

  useEffect(() => {
    if (selectedNodeId && fgRef.current) {
      const node = graphData.nodes.find((n) => n.id === selectedNodeId);
      if (node) {
        const n = node as GraphNode & { x?: number; y?: number };
        if (n.x != null && n.y != null) {
          fgRef.current.centerAt(n.x, n.y, 500);
        }
      }
    }
  }, [selectedNodeId, graphData.nodes]);

  return (
    <div className="relative w-full h-full bg-slate-950 rounded-lg overflow-hidden">
      <ForceGraph2D
        ref={fgRef}
        graphData={graphData as GraphData}
        width={width}
        height={height}
        backgroundColor="#0b1120"
        nodeCanvasObject={nodeCanvasObject as (node: object, ctx: CanvasRenderingContext2D, globalScale: number) => void}
        linkCanvasObject={linkCanvasObject as (link: object, ctx: CanvasRenderingContext2D) => void}
        onNodeClick={handleNodeClick}
        onNodeHover={handleNodeHover}
        onBackgroundClick={handleBackgroundClick}
        enableNodeDrag={true}
        enableZoomInteraction={true}
        enablePanInteraction={true}
        cooldownTicks={100}
        d3AlphaDecay={0.02}
        d3VelocityDecay={0.3}
      />
      {graphData.nodes.length === 0 && (
        <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
          <p className="text-slate-500 text-sm">Start a pivot job to see the graph</p>
        </div>
      )}
    </div>
  );
}
