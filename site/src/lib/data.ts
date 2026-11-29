import fs from 'node:fs';

export function readData<T>(name: string, fallback: T): T {
  const url = new URL(`../data/${name}.json`, import.meta.url);
  if (!fs.existsSync(url)) return fallback;
  return JSON.parse(fs.readFileSync(url, 'utf-8')) as T;
}

export interface EvidenceRecord {
  id?: string;
  status?: string;
  claim?: string;
  promise?: string;
  nombre?: string;
  topic?: string[];
  source?: { url?: string; publisher?: string; tier?: string };
  highlight?: { quote?: string; locator?: string; evidence_role?: string };
  _file?: string;
  _snapshot?: {
    texto?: string;
    cita?: string;
    localizador?: string;
    inicio?: number;
    fin?: number;
    url?: string;
    publicador?: string;
    sha256?: string;
    instantanea?: string;
    rol?: string;
  };
}
