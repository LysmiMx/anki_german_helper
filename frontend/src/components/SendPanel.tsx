import React, { useEffect, useState } from 'react';
import { listRecipients, sendCards, Recipient } from '../api/client';
import { X } from 'lucide-react';

interface SendPanelProps {
  sessionId: string;
  selectedCardIds: string[];
  onClose: () => void;
  onSent: () => void;
}

export default function SendPanel({ sessionId, selectedCardIds, onClose, onSent }: SendPanelProps) {
  const [recipients, setRecipients] = useState<Recipient[]>([]);
  const [selectedRecipientIds, setSelectedRecipientIds] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchRecipients = async () => {
      try {
        const { recipients } = await listRecipients();
        setRecipients(recipients.filter(r => r.is_active));
      } catch (err) {
        setError('Failed to load recipients');
      }
    };
    fetchRecipients();
  }, []);

  const toggleRecipient = (id: string) => {
    const next = new Set(selectedRecipientIds);
    if (next.has(id)) {
      next.delete(id);
    } else {
      next.add(id);
    }
    setSelectedRecipientIds(next);
  };

  const handleSend = async () => {
    if (selectedRecipientIds.size === 0 || selectedCardIds.length === 0) return;
    
    setLoading(true);
    setError('');
    try {
      await sendCards(sessionId, selectedCardIds, Array.from(selectedRecipientIds));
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
            You are about to send <strong>{selectedCardIds.length}</strong> approved card(s). Select recipients:
          </p>

          <div className="space-y-2 max-h-60 overflow-y-auto border rounded p-2">
            {recipients.length === 0 ? (
              <p className="text-sm text-gray-500 italic p-2">No active recipients found.</p>
            ) : (
              recipients.map(r => (
                <label key={r.id} className="flex items-center gap-3 p-2 hover:bg-gray-50 rounded cursor-pointer">
                  <input
                    type="checkbox"
                    checked={selectedRecipientIds.has(r.id)}
                    onChange={() => toggleRecipient(r.id)}
                    className="w-4 h-4 text-blue-600 rounded"
                  />
                  <span>{r.display_name}</span>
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
            disabled={loading || selectedRecipientIds.size === 0 || selectedCardIds.length === 0}
            className="bg-blue-600 text-white px-6 py-2 rounded-md font-semibold hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? 'Sending...' : 'Send to Anki'}
          </button>
        </div>
      </div>
    </div>
  );
}
