import React, { useEffect, useState, useCallback } from 'react';
import { useParams } from 'react-router-dom';
import { getDelivery, listRecipients, retryDelivery, CardDelivery, Recipient } from '../api/client';
import BackNav from '../components/BackNav';

const STATUS_COLORS: Record<string, string> = {
  pending: 'bg-gray-100 text-gray-700 border-gray-200',
  importing: 'bg-blue-100 text-blue-700 border-blue-200',
  imported: 'bg-green-100 text-green-700 border-green-200',
  failed: 'bg-red-100 text-red-700 border-red-200',
  duplicate_skipped: 'bg-yellow-100 text-yellow-700 border-yellow-200',
};

export default function DeliveryPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const [cards, setCards] = useState<CardDelivery[]>([]);
  const [recipientMap, setRecipientMap] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchData = useCallback(async () => {
    if (!sessionId) return;
    try {
      const [delivery, { recipients }] = await Promise.all([
        getDelivery(sessionId),
        listRecipients(),
      ]);
      setCards(delivery.cards);
      const map: Record<string, string> = {};
      recipients.forEach((r: Recipient) => { map[r.id] = r.display_name; });
      setRecipientMap(map);
      return delivery.cards;
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load delivery status');
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      const latestCards = await fetchData();
      if (cancelled) return;
      const hasActive = latestCards?.some(c =>
        c.delivery_records.some(r => r.status === 'pending' || r.status === 'importing')
      );
      if (hasActive) {
        setTimeout(poll, 5000);
      }
    };
    poll();
    return () => { cancelled = true; };
  }, [fetchData]);

  const handleRetry = async (cardId: string) => {
    try {
      await retryDelivery(cardId);
      await fetchData();
    } catch { alert('Retry failed'); }
  };

  if (!sessionId) return <div className="p-8 text-red-600">No session ID.</div>;

  return (
    <div className="max-w-4xl mx-auto p-8 space-y-6">
      <BackNav to={`/review/${sessionId}`} label="Review" />
      <h1 className="text-3xl font-bold">Delivery Status</h1>
      {error && <div className="bg-red-100 text-red-700 p-4 rounded">{error}</div>}
      {loading ? (
        <div className="text-gray-500">Loading...</div>
      ) : cards.length === 0 ? (
        <div className="text-gray-500 italic">No cards have been sent yet.</div>
      ) : (
        <div className="space-y-4">
          {cards.map(card => (
            <div key={card.card_id} className="bg-white border rounded-xl p-5 shadow-sm space-y-3">
              <div className="flex justify-between items-start">
                <div>
                  <div className="font-mono text-xs text-gray-400">{card.stable_id}</div>
                  <div className="text-sm font-medium text-gray-600 mt-1">Review: {card.review_status}</div>
                </div>
              </div>
              {card.delivery_records.length === 0 ? (
                <div className="text-sm text-gray-400 italic">No delivery records.</div>
              ) : (
                <div className="space-y-2">
                  {card.delivery_records.map(rec => (
                    <div key={rec.delivery_id} className="flex items-center justify-between bg-gray-50 rounded-lg px-4 py-2 border">
                      <div className="flex items-center gap-3">
                        <span className="text-sm font-medium text-gray-700">
                          {recipientMap[rec.recipient_id] ?? rec.recipient_id}
                        </span>
                        <span className={`px-2 py-0.5 rounded text-xs font-medium border ${STATUS_COLORS[rec.status] ?? ''}`}>
                          {rec.status}
                        </span>
                        {rec.attempt_count > 1 && (
                          <span className="text-xs text-gray-400">attempt {rec.attempt_count}</span>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        {rec.error_message && (
                          <span className="text-xs text-red-500 max-w-xs truncate">{rec.error_message}</span>
                        )}
                        {rec.status === 'failed' && (
                          <button onClick={() => handleRetry(card.card_id)}
                            className="text-xs bg-orange-100 text-orange-700 hover:bg-orange-200 px-3 py-1 rounded font-medium">
                            Retry
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
