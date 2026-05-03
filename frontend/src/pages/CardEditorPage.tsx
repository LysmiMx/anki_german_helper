import React, { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { listCards, editCard, approveCard, rejectCard, Card } from '../api/client';
import BackNav from '../components/BackNav';

export default function CardEditorPage() {
  const { sessionId, cardId } = useParams<{ sessionId: string; cardId: string }>();
  const navigate = useNavigate();
  const [card, setCard] = useState<Card | null>(null);
  const [front, setFront] = useState('');
  const [back, setBack] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!sessionId || !cardId) return;
    listCards(sessionId).then(({ cards }) => {
      const found = cards.find(c => c.id === cardId);
      if (found) { setCard(found); setFront(found.front); setBack(found.back); }
    });
  }, [sessionId, cardId]);

  const handleSave = async () => {
    if (!cardId) return;
    setSaving(true);
    try {
      await editCard(cardId, front, back);
      navigate(`/review/${sessionId}`);
    } catch { setError('Failed to save'); } finally { setSaving(false); }
  };

  const handleApprove = async () => {
    if (!cardId) return;
    await approveCard(cardId);
    navigate(`/review/${sessionId}`);
  };

  const handleReject = async () => {
    if (!cardId) return;
    await rejectCard(cardId);
    navigate(`/review/${sessionId}`);
  };

  if (!card) return <div className="p-8 text-gray-500">Loading...</div>;

  return (
    <div className="max-w-2xl mx-auto p-8 space-y-6">
      <div className="flex items-center gap-4">
        <BackNav to={`/review/${sessionId}`} label="Review" />
        <h1 className="text-2xl font-bold">Edit Card</h1>
      </div>
      {error && <div className="bg-red-100 text-red-700 p-3 rounded">{error}</div>}
      <div className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Front</label>
          <textarea value={front} onChange={e => setFront(e.target.value)} rows={4}
            className="w-full border rounded-lg p-3 font-mono text-sm focus:ring-2 focus:ring-blue-500 focus:border-transparent" />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Back</label>
          <textarea value={back} onChange={e => setBack(e.target.value)} rows={4}
            className="w-full border rounded-lg p-3 font-mono text-sm focus:ring-2 focus:ring-blue-500 focus:border-transparent" />
        </div>
      </div>
      <div className="flex gap-3 pt-2">
        <button onClick={handleSave} disabled={saving}
          className="bg-blue-600 text-white px-5 py-2 rounded-lg font-medium hover:bg-blue-700 disabled:opacity-50">
          {saving ? 'Saving...' : 'Save'}
        </button>
        <button onClick={handleApprove}
          className="bg-green-600 text-white px-5 py-2 rounded-lg font-medium hover:bg-green-700">
          Approve
        </button>
        <button onClick={handleReject}
          className="bg-red-100 text-red-700 px-5 py-2 rounded-lg font-medium hover:bg-red-200">
          Reject
        </button>
      </div>
    </div>
  );
}
