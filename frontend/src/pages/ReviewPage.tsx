import React, { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { listCards, approveCard, rejectCard, bulkApproveCards, Card } from '../api/client';
import SendPanel from '../components/SendPanel';
import BackNav from '../components/BackNav';

export default function ReviewPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();
  const [cards, setCards] = useState<Card[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [showSendPanel, setShowSendPanel] = useState(false);

  const fetchCards = async () => {
    if (!sessionId) return;
    try {
      setLoading(true);
      const { cards } = await listCards(sessionId);
      setCards(cards);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to fetch cards');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCards();
  }, [sessionId]);

  const handleApprove = async (cardId: string) => {
    try {
      await approveCard(cardId);
      await fetchCards();
    } catch (err: unknown) {
      alert('Failed to approve card');
    }
  };

  const handleReject = async (cardId: string) => {
    try {
      await rejectCard(cardId);
      await fetchCards();
    } catch (err: unknown) {
      alert('Failed to reject card');
    }
  };

  const handleBulkApprove = async () => {
    if (!sessionId) return;
    const ids = cards.map(c => c.id);
    if (ids.length === 0) return;
    
    try {
      await bulkApproveCards(sessionId, ids);
      await fetchCards();
    } catch (err: unknown) {
      alert('Failed to bulk approve cards');
    }
  };

  const toggleSelect = (cardId: string) => {
    const next = new Set(selectedIds);
    if (next.has(cardId)) {
      next.delete(cardId);
    } else {
      next.add(cardId);
    }
    setSelectedIds(next);
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'approved': return 'bg-green-100 text-green-800 border-green-200';
      case 'rejected': return 'bg-red-100 text-red-800 border-red-200';
      case 'generation_failed': return 'bg-gray-100 text-gray-800 border-gray-200';
      default: return 'bg-yellow-100 text-yellow-800 border-yellow-200';
    }
  };

  if (!sessionId) return <div className="p-8 text-red-600">No session ID provided.</div>;

  const approvedSelectedIds = Array.from(selectedIds).filter(id => {
    const card = cards.find(c => c.id === id);
    return card?.review_status === 'approved';
  });

  return (
    <div className="max-w-6xl mx-auto p-8 space-y-6">
      <BackNav />
      <div className="flex justify-between items-center">
        <h1 className="text-3xl font-bold">Review Cards</h1>
        <div className="flex gap-4">
          <button
            onClick={handleBulkApprove}
            className="bg-green-600 text-white font-semibold py-2 px-4 rounded-md hover:bg-green-700 transition-colors"
          >
            Bulk Approve All
          </button>
          <button
            onClick={() => setShowSendPanel(true)}
            disabled={approvedSelectedIds.length === 0}
            className="bg-blue-600 text-white font-semibold py-2 px-4 rounded-md hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            Send Selected ({approvedSelectedIds.length})
          </button>
        </div>
      </div>

      {error && <div className="bg-red-100 text-red-700 p-4 rounded">{error}</div>}

      {loading ? (
        <div className="text-gray-500">Loading cards...</div>
      ) : cards.length === 0 ? (
        <div className="text-gray-500 italic">No cards found for this session.</div>
      ) : (
        <div className="grid gap-6">
          {cards.map(card => (
            <div key={card.id} className="bg-white p-6 rounded-xl shadow-sm border flex gap-4 items-start">
              <input
                type="checkbox"
                checked={selectedIds.has(card.id)}
                onChange={() => toggleSelect(card.id)}
                className="mt-1.5 w-5 h-5 text-blue-600 rounded cursor-pointer"
              />
              
              <div className="flex-1 space-y-4">
                <div className="flex justify-between items-start">
                  <span className={`px-2.5 py-0.5 rounded text-xs font-medium border uppercase tracking-wider ${getStatusColor(card.review_status)}`}>
                    {card.review_status.replace('_', ' ')}
                  </span>
                  <Link 
                    to={`/review/${sessionId}/${card.id}/edit`}
                    className="text-sm font-medium text-blue-600 hover:underline"
                  >
                    Edit
                  </Link>
                </div>

                <div className="grid md:grid-cols-2 gap-4">
                  <div className="bg-gray-50 p-4 rounded-lg border">
                    <div className="text-xs text-gray-500 font-bold mb-2 uppercase tracking-wide">Front</div>
                    <div className="whitespace-pre-wrap">{card.front}</div>
                  </div>
                  <div className="bg-gray-50 p-4 rounded-lg border">
                    <div className="text-xs text-gray-500 font-bold mb-2 uppercase tracking-wide">Back</div>
                    <div className="whitespace-pre-wrap">{card.back}</div>
                  </div>
                </div>

                {card.review_status === 'needs_review' && (
                  <div className="flex gap-3 pt-2">
                    <button
                      onClick={() => handleApprove(card.id)}
                      className="bg-green-100 text-green-700 hover:bg-green-200 px-4 py-1.5 rounded-md font-medium text-sm transition-colors"
                    >
                      Approve
                    </button>
                    <button
                      onClick={() => handleReject(card.id)}
                      className="bg-red-100 text-red-700 hover:bg-red-200 px-4 py-1.5 rounded-md font-medium text-sm transition-colors"
                    >
                      Reject
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {showSendPanel && (
        <SendPanel
          sessionId={sessionId}
          selectedCardIds={approvedSelectedIds}
          onClose={() => setShowSendPanel(false)}
          onSent={() => navigate(`/delivery/${sessionId}`)}
        />
      )}
    </div>
  );
}
