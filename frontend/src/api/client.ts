import axios from 'axios';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const api = axios.create({
  baseURL: `${API_URL}/api/v1`,
});

export type WordType = 'auto' | 'verb' | 'noun' | 'adjective';

export interface InputItem {
  word: string;
  context?: string;
  word_type: WordType;
}

export interface Session {
  id: string;
}

export interface Card {
  id: string;
  stable_id: string;
  card_type: string;
  front: string;
  back: string;
  source: string;
  tags: string[];
  review_status: 'needs_review' | 'approved' | 'rejected' | 'generation_failed';
  sense_hint?: string | null;
  meaning_hint_ru?: string | null;
}

export interface Job {
  id: string;
  status: 'queued' | 'processing' | 'completed' | 'completed_with_errors' | 'failed';
  session_id: string;
  total_items: number;
  completed_items: number;
  error_count: number;
}

export interface Recipient {
  id: string;
  display_name: string;
  default_deck?: string;
  is_active: boolean;
}

export interface BridgeTokenInfo {
  id: string;
  bridge_id: string;
  is_active: boolean;
}

export interface DeliveryRecord {
  delivery_id: string;
  recipient_id: string;
  status: 'pending' | 'importing' | 'imported' | 'failed' | 'duplicate_skipped';
  attempt_count: number;
  error_message?: string;
}

export interface CardDelivery {
  card_id: string;
  stable_id: string;
  review_status: string;
  delivery_records: DeliveryRecord[];
}

export interface DeliveryStatus {
  cards: CardDelivery[];
}

export const createSession = async (): Promise<{ session_id: string }> => {
  const res = await api.post('/sessions');
  return { session_id: res.data.id };
};

export const getSession = async (sessionId: string): Promise<Session> => {
  const res = await api.get(`/sessions/${sessionId}`);
  return res.data;
};

export const addInputs = async (sessionId: string, items: InputItem[]): Promise<{ job_id: string }> => {
  const res = await api.post(`/sessions/${sessionId}/inputs`, { items });
  return res.data;
};

export const getJob = async (jobId: string): Promise<Job> => {
  const res = await api.get(`/jobs/${jobId}`);
  return res.data;
};

export const listCards = async (sessionId: string): Promise<{ cards: Card[] }> => {
  const res = await api.get(`/sessions/${sessionId}/cards`);
  return res.data;
};

export const editCard = async (cardId: string, front: string, back: string): Promise<Card> => {
  const res = await api.patch(`/cards/${cardId}`, { action: 'edit', front, back });
  return res.data;
};

export const approveCard = async (cardId: string): Promise<Card> => {
  const res = await api.patch(`/cards/${cardId}`, { action: 'approve' });
  return res.data;
};

export const rejectCard = async (cardId: string): Promise<Card> => {
  const res = await api.patch(`/cards/${cardId}`, { action: 'reject' });
  return res.data;
};

export const approveSelectedCards = async (sessionId: string, cardIds: string[]): Promise<{ approved_count: number }> => {
  const res = await api.post(`/sessions/${sessionId}/cards/approve-selected`, { card_ids: cardIds });
  return res.data;
};

export const sendCards = async (sessionId: string, cardIds: string[], recipientIds: string[]): Promise<{ created_delivery_records: number }> => {
  const res = await api.post(`/sessions/${sessionId}/send`, { card_ids: cardIds, recipient_ids: recipientIds });
  return res.data;
};

export const getDelivery = async (sessionId: string): Promise<DeliveryStatus> => {
  const res = await api.get(`/sessions/${sessionId}/delivery`);
  return res.data;
};

export const retryDelivery = async (cardId: string): Promise<{ retried: number }> => {
  const res = await api.post(`/cards/${cardId}/retry`);
  return res.data;
};

export const listRecipients = async (): Promise<{ recipients: Recipient[] }> => {
  const res = await api.get('/recipients');
  return res.data;
};

export const createRecipient = async (displayName: string, defaultDeck?: string): Promise<Recipient> => {
  const res = await api.post('/recipients', { display_name: displayName, default_deck: defaultDeck });
  return res.data;
};

export const updateRecipient = async (id: string, updates: Partial<Recipient>): Promise<Recipient> => {
  const res = await api.patch(`/recipients/${id}`, updates);
  return res.data;
};

export const deactivateRecipient = async (id: string): Promise<void> => {
  await api.delete(`/recipients/${id}`);
};

export const createBridgeToken = async (recipientId: string, bridgeId: string): Promise<{ token: string; id: string }> => {
  const res = await api.post(`/recipients/${recipientId}/tokens`, { bridge_id: bridgeId });
  return res.data;
};

export const listBridgeTokens = async (recipientId: string): Promise<{ tokens: BridgeTokenInfo[] }> => {
  const res = await api.get(`/recipients/${recipientId}/tokens`);
  return res.data;
};
