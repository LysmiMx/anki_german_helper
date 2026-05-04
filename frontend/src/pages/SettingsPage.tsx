import React, { useEffect, useState } from 'react';
import {
  listUsers, createUser, deactivateUser,
  listBridgeTokens, createBridgeToken,
  User, BridgeTokenInfo
} from '../api/client';

export default function SettingsPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [newName, setNewName] = useState('');
  const [newDeck, setNewDeck] = useState('');
  const [tokensByUser, setTokensByUser] = useState<Record<string, BridgeTokenInfo[]>>({});
  const [expandedUser, setExpandedUser] = useState<string | null>(null);
  const [error, setError] = useState('');

  const fetchUsers = async () => {
    const { users } = await listUsers();
    setUsers(users);
  };

  useEffect(() => { fetchUsers(); }, []);

  const handleCreate = async () => {
    if (!newName.trim()) return;
    try {
      await createUser(newName.trim(), newDeck.trim() || undefined);
      setNewName(''); setNewDeck('');
      await fetchUsers();
    } catch { setError('Failed to create user'); }
  };

  const handleDeactivate = async (id: string) => {
    if (!confirm('Deactivate this user?')) return;
    await deactivateUser(id);
    await fetchUsers();
  };

  const toggleTokens = async (userId: string) => {
    if (expandedUser === userId) { setExpandedUser(null); return; }
    setExpandedUser(userId);
    if (!tokensByUser[userId]) {
      const { tokens } = await listBridgeTokens(userId);
      setTokensByUser(prev => ({ ...prev, [userId]: tokens }));
    }
  };

  const handleGenerateToken = async (userId: string) => {
    const bridgeId = prompt('Enter Bridge ID (e.g. owner-bridge):');
    if (!bridgeId) return;
    const result = await createBridgeToken(userId, bridgeId);
    alert(`Token generated (shown once):\n\n${result.token}\n\nCopy it now — it will not be shown again.`);
    const { tokens } = await listBridgeTokens(userId);
    setTokensByUser(prev => ({ ...prev, [userId]: tokens }));
  };

  return (
    <div className="max-w-3xl mx-auto p-8 space-y-10">
      <h1 className="text-3xl font-bold">Settings</h1>
      {error && <div className="bg-red-100 text-red-700 p-3 rounded">{error}</div>}

      <section className="space-y-4">
        <h2 className="text-xl font-semibold border-b pb-2">Users</h2>
        <div className="space-y-3">
          {users.map(u => (
            <div key={u.id} className="bg-white border rounded-xl p-4 shadow-sm space-y-2">
              <div className="flex justify-between items-center">
                <div>
                  <div className="font-medium">{u.display_name}</div>
                  {u.default_deck && <div className="text-sm text-gray-500">Deck: {u.default_deck}</div>}
                  <div className={`text-xs mt-1 ${u.is_active ? 'text-green-600' : 'text-gray-400'}`}>
                    {u.is_active ? 'Active' : 'Inactive'}
                  </div>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => toggleTokens(u.id)}
                    className="text-sm text-blue-600 hover:underline">
                    {expandedUser === u.id ? 'Hide Tokens' : 'Tokens'}
                  </button>
                  {u.is_active && (
                    <button onClick={() => handleDeactivate(u.id)}
                      className="text-sm text-red-500 hover:underline">
                      Deactivate
                    </button>
                  )}
                </div>
              </div>
              {expandedUser === u.id && (
                <div className="border-t pt-3 space-y-2">
                  <div className="flex justify-between items-center">
                    <span className="text-sm font-medium text-gray-600">Bridge Tokens</span>
                    <button onClick={() => handleGenerateToken(u.id)}
                      className="text-xs bg-blue-600 text-white px-3 py-1 rounded hover:bg-blue-700">
                      Generate Token
                    </button>
                  </div>
                  {(tokensByUser[u.id] ?? []).length === 0 ? (
                    <div className="text-xs text-gray-400 italic">No tokens yet.</div>
                  ) : (
                    <div className="space-y-1">
                      {(tokensByUser[u.id] ?? []).map(t => (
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
          <h3 className="text-sm font-semibold text-gray-700">Add User</h3>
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
