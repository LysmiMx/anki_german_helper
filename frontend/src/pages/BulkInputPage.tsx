import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createSession, addInputs, WordType } from '../api/client';
import { Plus, Trash2 } from 'lucide-react';
import BackNav from '../components/BackNav';

interface RowState {
  id: string;
  word: string;
  context: string;
  word_type: WordType;
}

export default function BulkInputPage() {
  const navigate = useNavigate();
  const [rows, setRows] = useState<RowState[]>([{
    id: crypto.randomUUID(),
    word: '',
    context: '',
    word_type: 'auto' as WordType
  }]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const addRow = () => {
    setRows([...rows, { id: crypto.randomUUID(), word: '', context: '', word_type: 'auto' }]);
  };

  const removeRow = (id: string) => {
    if (rows.length > 1) {
      setRows(rows.filter(r => r.id !== id));
    }
  };

  const updateRow = (id: string, field: keyof RowState, value: string) => {
    setRows(rows.map(r => r.id === id ? { ...r, [field]: value } : r));
  };

  const handleGenerateAll = async () => {
    const validRows = rows.filter(r => r.word.trim());
    if (validRows.length === 0) {
      setError('Please enter at least one word.');
      return;
    }

    setLoading(true);
    setError('');
    
    try {
      const { session_id } = await createSession();
      const itemsToSubmit = validRows.map(r => ({
        word: r.word.trim(),
        context: r.context.trim() || undefined,
        word_type: r.word_type
      }));
      
      const { job_id } = await addInputs(session_id, itemsToSubmit);
      navigate(`/generate/${job_id}?session=${session_id}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'An error occurred');
      setLoading(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto p-8">
      <BackNav />
      <div className="flex justify-between items-center mb-6 mt-4">
        <h1 className="text-3xl font-bold">Focused Session Mode</h1>
        <button
          onClick={handleGenerateAll}
          disabled={loading}
          className="bg-green-600 text-white font-semibold py-2 px-6 rounded-md hover:bg-green-700 disabled:opacity-50 transition-colors"
        >
          {loading ? 'Generating...' : 'Generate All'}
        </button>
      </div>

      {error && <div className="bg-red-100 text-red-700 p-4 rounded mb-6">{error}</div>}

      <div className="space-y-4">
        {rows.map((row, index) => (
          <div key={row.id} className="flex gap-4 items-start bg-white p-4 rounded-xl shadow-sm border">
            <div className="w-10 pt-2 text-gray-400 font-medium">{index + 1}.</div>
            
            <div className="flex-1 space-y-3">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">Word</label>
                  <input
                    type="text"
                    value={row.word}
                    onChange={(e) => updateRow(row.id, 'word', e.target.value)}
                    className="w-full border-gray-300 rounded shadow-sm p-2 border text-sm"
                    placeholder="Word..."
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">Type</label>
                  <select
                    value={row.word_type}
                    onChange={(e) => updateRow(row.id, 'word_type', e.target.value)}
                    className="w-full border-gray-300 rounded shadow-sm p-2 border text-sm"
                  >
                    <option value="auto">Auto</option>
                    <option value="verb">Verb</option>
                    <option value="noun">Noun</option>
                    <option value="adjective">Adjective</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-500 mb-1">Context (Optional)</label>
                <input
                  type="text"
                  value={row.context}
                  onChange={(e) => updateRow(row.id, 'context', e.target.value)}
                  className="w-full border-gray-300 rounded shadow-sm p-2 border text-sm"
                  placeholder="Sentence..."
                />
              </div>
            </div>

            <button
              onClick={() => removeRow(row.id)}
              disabled={rows.length === 1}
              className="mt-6 p-2 text-gray-400 hover:text-red-600 disabled:opacity-30"
              title="Remove row"
            >
              <Trash2 size={20} />
            </button>
          </div>
        ))}
      </div>

      <button
        onClick={addRow}
        className="mt-6 flex items-center gap-2 text-blue-600 hover:text-blue-800 font-medium py-2 px-4 border-2 border-dashed border-blue-200 hover:border-blue-400 rounded-lg w-full justify-center transition-colors"
      >
        <Plus size={20} /> Add Item
      </button>
    </div>
  );
}
