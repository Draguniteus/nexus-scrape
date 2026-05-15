import { create } from 'zustand';
import type { GraphData, GraphNode, GraphLink, EntityType, ENTITY_COLORS } from '@/types/nexus';
import { ENTITY_COLORS as COLORS } from '@/types/nexus';

interface GraphNodeExt extends GraphNode {
  x?: number;
  y?: number;
  vx?: number;
  vy?: number;
}

interface GraphStore {
  graphData: GraphData;
  selectedNodeId: string | null;
  hoveredNodeId: string | null;
  highlightedLinks: Set<string>;

  // actions
  setGraphData: (data: GraphData) => void;
  addNode: (node: GraphNode) => void;
  removeNode: (id: string) => void;
  addLink: (link: GraphLink) => void;
  updateNodeRisk: (id: string, riskScore: number) => void;
  setSelectedNode: (id: string | null) => void;
  setHoveredNode: (id: string | null) => void;
  highlightLinksForNode: (id: string) => void;
  clearHighlights: () => void;
  reset: () => void;
}

function nodeColor(type: EntityType): string {
  return COLORS[type] ?? '#6366f1';
}

export const useGraphStore = create<GraphStore>((set) => ({
  graphData: { nodes: [], links: [] },
  selectedNodeId: null,
  hoveredNodeId: null,
  highlightedLinks: new Set(),

  setGraphData: (data) => set({ graphData: data }),

  addNode: (node) =>
    set((s) => {
      if (s.graphData.nodes.find((n) => n.id === node.id)) return s;
      return {
        graphData: {
          ...s.graphData,
          nodes: [...s.graphData.nodes, { ...node, color: node.color || nodeColor(node.type as EntityType) }],
        },
      };
    }),

  removeNode: (id) =>
    set((s) => ({
      graphData: {
        nodes: s.graphData.nodes.filter((n) => n.id !== id),
        links: s.graphData.links.filter((l) => l.source !== id && l.target !== id),
      },
      selectedNodeId: s.selectedNodeId === id ? null : s.selectedNodeId,
    })),

  addLink: (link) =>
    set((s) => {
      const key = `${link.source}-${link.target}`;
      if (s.graphData.links.find((l) => `${l.source}-${l.target}` === key)) return s;
      return { graphData: { ...s.graphData, links: [...s.graphData.links, link] } };
    }),

  updateNodeRisk: (id, riskScore) =>
    set((s) => ({
      graphData: {
        ...s.graphData,
        nodes: s.graphData.nodes.map((n) =>
          n.id === id ? { ...n, risk_score: riskScore, val: 1 + riskScore / 20 } : n,
        ),
      },
    })),

  setSelectedNode: (id) => set({ selectedNodeId: id }),
  setHoveredNode: (id) => set({ hoveredNodeId: id }),

  highlightLinksForNode: (id) => {
    const highlightedLinks = new Set<string>();
    set((s) => {
      s.graphData.links.forEach((l) => {
        const src = typeof l.source === 'string' ? l.source : (l.source as GraphNodeExt).id;
        const tgt = typeof l.target === 'string' ? l.target : (l.target as GraphNodeExt).id;
        if (src === id || tgt === id) {
          highlightedLinks.add(`${src}-${tgt}`);
        }
      });
      return { highlightedLinks };
    });
  },

  clearHighlights: () => set({ highlightedLinks: new Set() }),

  reset: () => set({ graphData: { nodes: [], links: [] }, selectedNodeId: null, hoveredNodeId: null, highlightedLinks: new Set() }),
}));
