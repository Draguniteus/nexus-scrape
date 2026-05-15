// ─── Entity Types ────────────────────────────────────────────────────────────────

export type EntityType =
  | 'COMPANY'
  | 'PERSON'
  | 'EMAIL'
  | 'DOMAIN'
  | 'CRYPTO_WALLET'
  | 'DOCUMENT_HASH'
  | 'IP_ADDRESS'
  | 'PHONE_NUMBER';

export type RelationshipType =
  | 'OWNS'
  | 'EMPLOYS'
  | 'CONTRACTS'
  | 'SUBSIDIARY'
  | 'BOARD_MEMBER'
  | 'SHAREHOLDER'
  | 'PARTNER'
  | 'FAMILY'
  | 'SANCTIONED'
  | 'PEP'
  | 'ADVERSE_MEDIA'
  | 'IDENTIFIES'
  | 'HOSTS'
  | 'REGISTERED'
  | 'FILED'
  | 'DONATED'
  | 'GRANTED'
  | 'OTHER';

export type RiskSignal =
  | 'OFAC_SANCTIONS'
  | 'EU_SANCTIONS'
  | 'UN_SANCTIONS'
  | 'UK_SANCTIONS'
  | 'PEP'
  | 'ADVERSE_MEDIA'
  | 'CRIMINAL'
  | 'LEGAL_DISPUTE'
  | 'HIGH_RISK_INDUSTRY'
  | 'GOVT_ROLE'
  | 'CONFLICT_OF_INTEREST'
  | 'UNVERIFIABLE';

export type JobStatus = 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'CANCELLED';

// ─── Entities & Relationships ─────────────────────────────────────────────────

export interface Entity {
  id: string;
  type: EntityType;
  name: string;
  aliases: string[];
  source: string;
  source_id: string | null;
  risk_score: number;
  confidence: number;
  sanctions_flag: boolean;
  pep_flag: boolean;
  risk_signals: RiskSignal[];
  properties: Record<string, unknown>;
  inception_date?: string;
  dissolution_date?: string;
  created_at: string;
  updated_at: string;
}

export interface Relationship {
  id: string;
  source_id: string;
  target_id: string;
  relationship_type: RelationshipType;
  strength: number;
  evidence: string;
  temporal?: {
    start_date?: string;
    end_date?: string;
  };
  source: string;
}

export interface RiskFactor {
  signal: RiskSignal;
  weight: number;
  description: string;
  source?: string;
  raw_value?: unknown;
}

export interface RiskScore {
  entity_id: string;
  overall_score: number;
  confidence: number;
  factors: RiskFactor[];
  conflict_of_interest: boolean;
  conflict_details?: string;
}

// ─── Seed Types ────────────────────────────────────────────────────────────────

export type SeedType = EntityType;

export interface SeedCompany {
  type: 'COMPANY';
  name: string;
  jurisdiction?: string;
  registration_number?: string;
}

export interface SeedPerson {
  type: 'PERSON';
  name: string;
  email?: string;
  country?: string;
}

export interface SeedEmail {
  type: 'EMAIL';
  email: string;
}

export interface SeedDomain {
  type: 'DOMAIN';
  domain: string;
}

export interface SeedCryptoWallet {
  type: 'CRYPTO_WALLET';
  address: string;
  blockchain?: string;
}

export interface SeedDocumentHash {
  type: 'DOCUMENT_HASH';
  hash: string;
  hash_type?: string;
}

export type SeedEntity =
  | SeedCompany
  | SeedPerson
  | SeedEmail
  | SeedDomain
  | SeedCryptoWallet
  | SeedDocumentHash;

// ─── Graph Data (force-graph format) ─────────────────────────────────────────

export interface GraphNode {
  id: string;
  name: string;
  type: EntityType;
  risk_score: number;
  val: number; // node size scalar
  color: string;
  source?: string;
}

export interface GraphLink {
  source: string;
  target: string;
  relationship_type: RelationshipType;
  strength: number;
  color?: string;
}

export interface GraphData {
  nodes: GraphNode[];
  links: GraphLink[];
}

// ─── WebSocket Events ─────────────────────────────────────────────────────────

export type WSEventType =
  | 'PIVOT_STARTED'
  | 'NODE_DISCOVERED'
  | 'RELATIONSHIP_DISCOVERED'
  | 'RISK_UPDATED'
  | 'PROGRESS'
  | 'PIVOT_COMPLETED'
  | 'PIVOT_FAILED';

export interface WSGraphEvent {
  event: WSEventType;
  job_id: string;
  payload: Record<string, unknown>;
  timestamp: string;
}

// ─── Job Types ─────────────────────────────────────────────────────────────────────

export interface PivotJob {
  job_id: string;
  status: JobStatus;
  message?: string;
  nodes_discovered?: number;
  relationships_discovered?: number;
  errors?: string[];
  created_at?: string;
  started_at?: string;
  completed_at?: string;
}

// ─── API Shapes ───────────────────────────────────────────────────────────────

export interface TimelineEntry {
  entity: string;
  relationship: string;
  start_date?: string;
  end_date?: string;
  strength: number;
  evidence: string;
}

export interface RiskPath {
  path: unknown[];
  risk_score: number;
  name: string;
}

// ─── Entity Colors ─────────────────────────────────────────────────────────────

export const ENTITY_COLORS: Record<EntityType, string> = {
  COMPANY: '#3b82f6',
  PERSON: '#a855f7',
  EMAIL: '#f97316',
  DOMAIN: '#22c55e',
  CRYPTO_WALLET: '#eab308',
  DOCUMENT_HASH: '#6b7280',
  IP_ADDRESS: '#ef4444',
  PHONE_NUMBER: '#ec4899',
};

export const LINK_COLOR = '#334155';
export const LINK_HIGHLIGHT_COLOR = '#6366f1';
