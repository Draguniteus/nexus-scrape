import { useState } from 'react';
import type { SeedEntity, EntityType } from '@/types/nexus';
import { useJobStore } from '@/stores/useJobStore';
import { useSettingsStore } from '@/stores/useSettingsStore';

export function SeedForm() {
  const [seedType, setSeedType] = useState<EntityType>('COMPANY');
  const [name, setName] = useState('');
  const [jurisdiction, setJurisdiction] = useState('');
  const [email, setEmail] = useState('');
  const [domain, setDomain] = useState('');
  const [address, setAddress] = useState('');
  const [blockchain, setBlockchain] = useState('ethereum');
  const [hash, setHash] = useState('');
  const [hashType, setHashType] = useState('SHA256');

  const { startJob, isStarting, error } = useJobStore();
  const { maxDepth, maxNodes } = useSettingsStore();

  const buildSeed = (): SeedEntity => {
    switch (seedType) {
      case 'COMPANY':
        return { type: 'COMPANY', name: name.trim(), jurisdiction: jurisdiction.trim() || undefined };
      case 'PERSON':
        return { type: 'PERSON', name: name.trim(), email: email.trim() || undefined };
      case 'EMAIL':
        return { type: 'EMAIL', email: name.trim() };
      case 'DOMAIN':
        return { type: 'DOMAIN', domain: name.trim() };
      case 'CRYPTO_WALLET':
        return { type: 'CRYPTO_WALLET', address: address.trim() || name.trim(), blockchain: blockchain.trim() || 'ethereum' };
      case 'DOCUMENT_HASH':
        return { type: 'DOCUMENT_HASH', hash: hash.trim() || name.trim(), hash_type: hashType.trim() };
      case 'IP_ADDRESS':
        return { type: 'IP_ADDRESS', name: name.trim() } as SeedEntity & { name: string };
      case 'PHONE_NUMBER':
        return { type: 'PHONE_NUMBER', name: name.trim() } as SeedEntity & { name: string };
      default:
        return { type: 'COMPANY', name: name.trim() };
    }
  };

  const isValid = () => {
    if (!name.trim() && !address.trim() && !hash.trim()) return false;
    if (seedType === 'EMAIL' && !name.includes('@')) return false;
    return true;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isValid()) return;
    try {
      await startJob(buildSeed(), maxDepth, maxNodes);
      setName('');
      setAddress('');
      setHash('');
      setEmail('');
      setJurisdiction('');
    } catch {
      /* error is tracked in store */
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-3 p-3 bg-slate-900 rounded-lg border border-slate-700">
      <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Start Investigation</div>

      <div className="flex flex-col gap-1">
        <label className="text-xs text-slate-400">Seed Type</label>
        <select
          value={seedType}
          onChange={(e) => setSeedType(e.target.value as EntityType)}
          className="bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
        >
          {(['COMPANY', 'PERSON', 'EMAIL', 'DOMAIN', 'CRYPTO_WALLET', 'DOCUMENT_HASH', 'IP_ADDRESS', 'PHONE_NUMBER'] as EntityType[]).map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
      </div>

      {(seedType === 'COMPANY' || seedType === 'PERSON') && (
        <div className="flex flex-col gap-1">
          <label className="text-xs text-slate-400">Name</label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={seedType === 'COMPANY' ? 'Apple Inc.' : 'John Doe'}
            className="bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500"
          />
        </div>
      )}

      {seedType === 'COMPANY' && (
        <div className="flex flex-col gap-1">
          <label className="text-xs text-slate-400">Jurisdiction</label>
          <input
            type="text"
            value={jurisdiction}
            onChange={(e) => setJurisdiction(e.target.value)}
            placeholder="Delaware, US"
            className="bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500"
          />
        </div>
      )}

      {seedType === 'PERSON' && (
        <div className="flex flex-col gap-1">
          <label className="text-xs text-slate-400">Email (optional)</label>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="john@example.com"
            className="bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500"
          />
        </div>
      )}

      {(seedType === 'EMAIL' || seedType === 'DOMAIN' || seedType === 'IP_ADDRESS' || seedType === 'PHONE_NUMBER') && (
        <div className="flex flex-col gap-1">
          <label className="text-xs text-slate-400">
            {seedType === 'EMAIL' ? 'Email' : seedType === 'DOMAIN' ? 'Domain' : seedType === 'IP_ADDRESS' ? 'IP Address' : 'Phone Number'}
          </label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={
              seedType === 'EMAIL' ? 'test@example.com' :
              seedType === 'DOMAIN' ? 'example.com' :
              seedType === 'IP_ADDRESS' ? '1.2.3.4' : '+1-555-000-0000'
            }
            className="bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500"
          />
        </div>
      )}

      {seedType === 'CRYPTO_WALLET' && (
        <>
          <div className="flex flex-col gap-1">
            <label className="text-xs text-slate-400">Address</label>
            <input
              type="text"
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              placeholder="0x..."
              className="bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-xs text-slate-400">Blockchain</label>
            <select
              value={blockchain}
              onChange={(e) => setBlockchain(e.target.value)}
              className="bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
            >
              {['ethereum', 'bitcoin', 'solana', 'polygon'].map((b) => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
          </div>
        </>
      )}

      {seedType === 'DOCUMENT_HASH' && (
        <>
          <div className="flex flex-col gap-1">
            <label className="text-xs text-slate-400">Hash</label>
            <input
              type="text"
              value={hash}
              onChange={(e) => setHash(e.target.value)}
              placeholder="sha256:..."
              className="bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-xs text-slate-400">Hash Type</label>
            <select
              value={hashType}
              onChange={(e) => setHashType(e.target.value)}
              className="bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
            >
              {['SHA256', 'MD5', 'SHA1', 'SHA512'].map((h) => (
                <option key={h} value={h}>{h}</option>
              ))}
            </select>
          </div>
        </>
      )}

      {error && (
        <div className="px-2 py-1.5 bg-red-900/40 border border-red-800 rounded text-xs text-red-300">{error}</div>
      )}

      <button
        type="submit"
        disabled={!isValid() || isStarting}
        className="mt-1 px-3 py-2 bg-indigo-700 hover:bg-indigo-600 disabled:bg-slate-700 disabled:text-slate-500 rounded text-xs text-slate-100 font-medium transition-colors"
      >
        {isStarting ? 'Starting…' : 'Start Pivot'}
      </button>
    </form>
  );
}
