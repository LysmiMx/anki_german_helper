import React, { useEffect, useState } from 'react';
import {
  listRecipients, createRecipient, deactivateRecipient,
  listBridgeTokens, createBridgeToken,
  Recipient, BridgeTokenInfo
} from '../api/client';

export default function SettingsPage() {
  const [recipients, setRecipients] = useState<Recipient[]>([]);
  const [newName, setNewName] = useState('');
  const [newDeck, setNewDeck] = useState('');
  const [tokensByRecipient, setTokensByRecipient] = useState<Record<string, BridgeTokenInfo[]>>({});
  const [expandedRecipient, setExpandedRecipient] = useState<string | null>(null);
  const [error, setError] = useState('');

  const fetchRecipients = async () => {
    const { recipients } = await listRecipients();
    setRecipients(recipients);
  };

  useEffect(() => { fetchRecipients(); }, []);

  const handleCreate = async () => {
    if (!newName.trim()) return;
    try {
      await createRecipient(newName.trim(), newDeck.trim() || undefined);
      setNewName(''); setNewDeck('');
      await fetchRecipients();
    } catch { setError('Failed to create recipient'); }
  };

  const handleDeactivate = async (id: string) => {
    if (!confirm('Deactivate this recipient?')) return;
    await deactivateRecipient(id);
    await fetchRecipients();
  };

  const toggleTokens = async (recipientId: string) => {
    if (expandedRecipient === recipientId) { setExpandedRecipient(null); return; }
    setExpandedRecipient(recipientId);
    if (!tokensByRecipient[recipientId]) {
      const { tokens } = await listBridgeTokens(recipientId);
      setTokensByRecipient(prev => ({ ...prev, [recipientId]: tokens }));
    }
  };

  const handleGenerateToken = async (recipientId: string) => {
    const bridgeId = prompt('Enter Bridge ID (e.g. owner-bridge):');
    if (!bridgeId) return;
    const result = await createBridgeToken(recipientId, bridgeId);
    alert(`Token generated (shown once):\n\n${result.token}\n\nCopy it now — it will not be shown again.`);
    const { tokens } = await listBridgeTokens(recipientId);
    setTokensByRecipient(prev => ({ ...prev, [recipientId]: tokens }));
  };

  return (
    <div className="max-w-3xl mx-auto p-8 space-y-10">
      <h1 className="text-3xl font-bold">Settings</h1>
      {error && <div className="bg-red-100 text-red-700 p-3 rounded">{error}</div>}

      <section className="space-y-4">
        <h2 className="text-xl font-semibold border-b pb-2">Recipients</h2>
        <div className="space-y-3">
          {recipients.map(r => (
            <div key={r.id} className="bg-white border rounded-xl p-4 shadow-sm space-y-2">
              <div className="flex justify-between items-center">
                <div>
                  <div className="font-medium">{r.display_name}</div>
                  {r.default_deck && <div className="text-sm text-gray-500">Deck: {r.default_deck}</div>}
                  <div className={`text-xs mt-1 ${r.is_active ? 'text-green-600' : 'text-gray-400'}`}>
                    {r.is_active ? 'Active' : 'Inactive'}
                  </div>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => toggleTokens(r.id)}
                    className="text-sm text-blue-600 hover:underline">
                    {expandedRecipient === r.id ? 'Hide Tokens' : 'Tokens'}
                  </button>
                  {r.is_active && (
                    <button onClick={() => handleDeactivate(r.id)}
                      className="text-sm text-red-500 hover:underline">
                      Deactivate
                    </button>
                  )}
                </div>
              </div>
              {expandedRecipient === r.id && (
                <div className="border-t pt-3 space-y-2">
                  <div className="flex justify-between items-center">
                    <span className="text-sm font-medium text-gray-600">Bridge Tokens</span>
                    <button onClick={() => handleGenerateToken(r.id)}
                      className="text-xs bg-blue-600 text-white px-3 py-1 rounded hover:bg-blue-700">
                      Generate Token
                    </button>
                  </div>
                  {(tokensByRecipient[r.id] ?? []).length === 0 ? (
                    <div className="text-xs text-gray-400 italic">No tokens yet.</div>
                  ) : (
                    <div className="space-y-1">
                      {(tokensByRecipient[r.id] ?? []).map(t => (
                        <div key={t.id} className="flex items-center gap-3 text-xs bg-gray-50 rounded px-3 py-1.5 border">
                          <span className="font-mono text-gray-500">{t.id.slice(0, 8)}…</span>
                          <span className="text-gray-700">{t.bridge_id}</span>
                          <span className={t.is_active ? 'text-green-600' : 'text-gray-400'}>
                            {t.is_active ? 'active' : 'inactive'}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>

        <div className="bg-gray-50 border rounded-xl p-4 space-y-3">
          <h3 className="text-sm font-semibold text-gray-700">Add Recipient</h3>
          <div className="flex gap-3">
            <input value={newName} onChange={e => setNewName(e.target.value)}
              placeholder="Display name" className="flex-1 border rounded-lg px-3 py-2 text-sm" />
            <input value={newDeck} onChange={e => setNewDeck(e.target.value)}
              placeholder="Default deck (optional)" className="flex-1 border rounded-lg px-3 py-2 text-sm" />
            <button onClick={handleCreate}
              className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700">
              Add
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
