import fs from 'node:fs';
import path from 'node:path';

export function readData<T>(name: string, fallback: T): T {
  const file = path.join(process.cwd(), 'src', 'data', `${name}.json`);
  if (!fs.existsSync(file)) return fallback;
  return JSON.parse(fs.readFileSync(file, 'utf-8')) as T;
}

let cachedActors: Record<string, string> | null = null;
export function actorName(id?: string | null): string {
  if (!id) return '';
  if (!cachedActors) cachedActors = readData<Record<string, string>>('actors', {});
  return cachedActors[id] ?? id;
}

export interface ProofEntry {
  image: string;
  page?: number;
  pdf_url?: string;
  pdf_sha256?: string;
  pdf_file?: string;
  width?: number;
  height?: number;
  matched?: string;
}

let cachedProofs: Record<string, ProofEntry> | null = null;
export function proofFor(id?: string | null): ProofEntry | undefined {
  if (!id) return undefined;
  if (!cachedProofs) cachedProofs = readData<Record<string, ProofEntry>>('proofs', {});
  return cachedProofs[id];
}

export function formatEsNumber(value: unknown): string {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return new Intl.NumberFormat('es-ES', { maximumFractionDigits: 2 }).format(value);
  }
  if (typeof value === 'string' && value.trim() !== '' && !Number.isNaN(Number(value))) {
    return new Intl.NumberFormat('es-ES', { maximumFractionDigits: 2 }).format(Number(value));
  }
  return String(value ?? '');
}

export function statusForm(value?: string): 'solid' | 'dashed' | 'half' | 'struck' {
  if (value === 'sin_datos' || value === 'no_evaluable') return 'dashed';
  if (value === 'parcial' || value === 'cumplido_fuera_de_plazo' || value === 'dato_obsoleto') return 'half';
  if (value === 'incumplido' || value === 'retirado') return 'struck';
  return 'solid';
}

const PARTY_COLORS: Record<string, string> = {
  psoe: '#d92d20',
  pp: '#1a63e8',
  vox: '#55a630',
  cc: '#e0a81e',
  'frente-amplio': '#c4246f',
  pnv: '#1b8048',
  'eh-bildu': '#7eb81d',
  junts: '#00a3b5',
  erc: '#e09112',
  compromis: '#df5b1c',
  'adelante-andalucia': '#1a8f5c',
  bng: '#2e8bc0',
  upn: '#6b7280',
};

export function partyColor(id?: string | null): string {
  if (!id) return '#14171c';
  return PARTY_COLORS[id] ?? '#14171c';
}

export interface SnapshotPayload {
  texto?: string;
  texto_recortado?: boolean;
  cita?: string;
  localizador?: string;
  inicio?: number;
  fin?: number;
  url?: string;
  publicador?: string;
  nivel?: string;
  consultado?: string;
  sha256?: string;
  instantanea?: string;
  rol?: string;
}

export interface PartyActor {
  id: string;
  name: string;
  short: string;
  territory_id: string;
}

export interface PartyVoteRow {
  party_actor_id: string;
  grupo: string;
  si: number;
  no: number;
  abstencion: number;
  no_vota: number;
  sentido: 'a_favor' | 'en_contra' | 'abstencion' | 'dividido' | 'ausente';
}

export interface TimelineEntry {
  fecha: string;
  titulo: string;
  tipo: string;
  estado: string;
  topic?: string[];
  attribution?: { issued_by_actor_id?: string; party_actor_id?: string; executed_by_actor_id?: string | null };
  chamber?: string;
  expediente?: string;
  resultado?: string;
  totales?: { si: number; no: number; abstencion: number; no_vota: number };
  por_partido?: PartyVoteRow[];
  related_commitments?: string[];
  source?: { url?: string; publisher?: string; sha256?: string; snapshot?: string };
  highlight?: { quote?: string; locator?: string; evidence_role?: string };
  _snapshot?: SnapshotPayload;
  caveats?: string;
  id?: string;
}

export interface Timeline {
  schema_version: number;
  corte: string;
  t0_verificada: boolean;
  entradas: TimelineEntry[];
  votacion: TimelineEntry | null;
  mensaje_t0: string;
  mensaje_votacion: string;
  nota: string;
}

export interface EvidenceRecord {
  id?: string;
  status?: string;
  claim?: string;
  promise?: string;
  promise_id?: string;
  source_section?: string;
  indicator_id?: string;
  periodo?: string;
  release_date?: string;
  vintage?: string;
  valor?: unknown;
  nombre?: string;
  definicion?: string;
  unidad?: string;
  date?: string;
  attribution?: { issued_by_actor_id?: string; party_actor_id?: string; executed_by_actor_id?: string | null };
  metric?: string;
  rule?: { indicator_id?: string; operator?: string; threshold?: unknown; deadline?: string };
  status_detail?: { current?: string; observation_id?: string };
  status_from?: string;
  status_to?: string;
  target?: { value?: unknown; by?: string };
  date_of_fact?: string;
  published_at?: string;
  caveats?: string;
  topic?: string[];
  source?: { url?: string; publisher?: string; tier?: string };
  highlight?: { quote?: string; locator?: string; evidence_role?: string };
  _file?: string;
  _audit?: {
    registro?: string; registro_sha256?: string; instantanea_sha256?: string;
    texto_sha256?: string; parser_version?: string; commit_artefacto?: string;
    commit_publicacion?: string; supersedes?: string | null; sucedido_por?: string | null;
    agente?: string; bead?: string; run?: string; revisor?: string;
    verificado?: string; creado?: string;
  };
  _snapshot?: SnapshotPayload;
}
