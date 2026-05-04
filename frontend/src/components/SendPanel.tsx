import React, { useEffect, useState } from 'react';
import { listUsers, sendCards, User } from '../api/client';
import { X } from 'lucide-react';

interface SendPanelProps {
  sessionId: string;
  selectedCardIds: string[];
  onClose: () => void;
  onSent: () => void;
}

export default function SendPanel({ sessionId, selectedCardIds, onClose, onSent }: SendPanelProps) {
  const [users, setUsers] = useState<User[]>([]);
  const [selectedUserIds, setSelectedUserIds] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchUsers = async () => {
      try {
        const { users } = await listUsers();
        setUsers(users.filter(u => u.is_active));
      } catch (err) {
        setError('Failed to load users');
      }
    };
    fetchUsers();
  }, []);

  const toggleUser = (id: string) => {
    const next = new Set(selectedUserIds);
    if (next.has(id)) {
      next.delete(id);
    } else {
      next.add(id);
    }
    setSelectedUserIds(next);
  };

  const handleSend = async () => {
    if (selectedUserIds.size === 0 || selectedCardIds.length === 0) return;
    
    setLoading(true);
    setError('');
    try {
      await sendCards(sessionId, selectedCardIds, Array.from(selectedUserIds));
      onSent();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to send cards');
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-xl shadow-xl max-w-md w-full p-6 space-y-6">
        <div className="flex justify-between items-center">
          <h2 className="text-xl font-bold">Send to Anki</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600">
            <X size={24} />
          </button>
        </div>

        {error && <div className="bg-red-100 text-red-700 p-3 rounded text-sm">{error}</div>}

        <div>
          <p className="text-gray-600 mb-4">
            You are about to send <strong>{selectedCardIds.length}</strong> approved card(s). Select users:
          </p>

          <div className="space-y-2 max-h-60 overflow-y-auto border rounded p-2">
            {users.length === 0 ? (
              <p className="text-sm text-gray-500 italic p-2">No active users found.</p>
            ) : (
              users.map(u => (
                <label key={u.id} className="flex items-center gap-3 p-2 hover:bg-gray-50 rounded cursor-pointer">
                  <input
                    type="checkbox"
                    checked={selectedUserIds.has(u.id)}
                    onChange={() => toggleUser(u.id)}
                    className="w-4 h-4 text-blue-600 rounded"
                  />
                  <span>{u.display_name}</span>
                </label>
              ))
            )}
          </div>
        </div>

        <div className="flex justify-end gap-3">
          <button
            onClick={onClose}
            className="px-4 py-2 text-gray-600 hover:bg-gray-100 rounded-md font-medium"
          >
            Cancel
          </button>
          <button
            onClick={handleSend}
            disabled={loading || selectedUserIds.size === 0 || selectedCardIds.length === 0}
            className="bg-blue-600 text-white px-6 py-2 rounded-md font-semibold hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? 'Sending...' : 'Send to Anki'}
          </button>
        </div>
      </div>
    </div>
  );
}
