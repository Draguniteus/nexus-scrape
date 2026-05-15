import { useEffect, useRef, useState, useCallback } from 'react';
import { WSClient } from '@/lib/ws';
import type { WSGraphEvent, Entity, GraphLink } from '@/types/nexus';
import { useGraphStore } from '@/stores/useGraphStore';

interface UseWebSocketOptions {
  jobId: string | null;
  enabled?: boolean;
}

export function useWebSocket({ jobId, enabled = true }: UseWebSocketOptions) {
  const clientRef = useRef<WSClient | null>(null);
  const [status, setStatus] = useState<'connecting' | 'connected' | 'disconnected' | 'error'>('disconnected');

  const { addNode, addLink, updateNodeRisk } = useGraphStore();

  const handleEvent = useCallback((event: WSGraphEvent) => {
    const payload = event.payload as Record<string, unknown>;

    switch (event.event) {
      case 'NODE_DISCOVERED': {
        const entity = payload.entity as Entity;
        if (!entity?.id) break;
        addNode({
          id: entity.id,
          name: entity.name,
          type: entity.type,
          risk_score: entity.risk_score ?? 0,
          val: 1 + (entity.risk_score ?? 0) / 20,
          color: entity.properties?.color as string ?? '#6366f1',
          source: entity.source,
        });
        break;
      }
      case 'RELATIONSHIP_DISCOVERED': {
        const rel = payload.relationship as GraphLink & { source_id?: string; target_id?: string };
        if (!rel?.source_id || !rel?.target_id) break;
        addLink({
          source: rel.source_id,
          target: rel.target_id,
          relationship_type: rel.relationship_type,
          strength: rel.strength ?? 0.5,
        });
        break;
      }
      case 'RISK_UPDATED': {
        const entityId = payload.entity_id as string;
        const riskScore = payload.risk_score as number;
        if (entityId && riskScore !== undefined) {
          updateNodeRisk(entityId, riskScore);
        }
        break;
      }
    }
  }, [addNode, addLink, updateNodeRisk]);

  useEffect(() => {
    if (!enabled || !jobId) return;

    const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;
    const client = new WSClient(wsUrl, jobId);
    clientRef.current = client;

    const unsub = client.on(handleEvent);
    client.connect();

    const pollStatus = setInterval(() => {
      setStatus(client.status);
    }, 500);

    return () => {
      unsub();
      client.disconnect();
      clearInterval(pollStatus);
      clientRef.current = null;
      setStatus('disconnected');
    };
  }, [jobId, enabled, handleEvent]);

  return { status };
}
