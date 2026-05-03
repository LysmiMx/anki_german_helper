import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createSession, addInputs, WordType } from '../api/client';
import BackNav from '../components/BackNav';

export default function InputPage() {
  const navigate = useNavigate();
  const [word, setWord] = useState('');
  const [context, setContext] = useState('');
  const [wordType, setWordType] = useState<WordType>('auto');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!word.trim()) return;
    
    setLoading(true);
    setError('');
    try {
      const { session_id } = await createSession();
      const { job_id } = await addInputs(session_id, [
        {
          word: word.trim(),
          context: context.trim() || undefined,
          word_type: wordType,
        }
      ]);
      navigate(`/generate/${job_id}?session=${session_id}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'An error occurred');
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto p-8">
      <BackNav />
      <h1 className="text-3xl font-bold mb-6 mt-4">Live Mode Input</h1>
      
      {error && <div className="bg-red-100 text-red-700 p-4 rounded mb-6">{error}</div>}

      <form onSubmit={handleGenerate} className="space-y-6 bg-white p-6 rounded-xl shadow-sm border">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Word</label>
          <input
            type="text"
            required
            value={word}
            onChange={(e) => setWord(e.target.value)}
            className="w-full border-gray-300 rounded-md shadow-sm p-2 border focus:ring-blue-500 focus:border-blue-500"
            placeholder="e.g. der Hund"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Context (Optional)</label>
          <textarea
            value={context}
            onChange={(e) => setContext(e.target.value)}
            className="w-full border-gray-300 rounded-md shadow-sm p-2 border focus:ring-blue-500 focus:border-blue-500"
            placeholder="Sentence where you found the word..."
            rows={3}
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Word Type</label>
          <select
            value={wordType}
            onChange={(e) => setWordType(e.target.value as WordType)}
            className="w-full border-gray-300 rounded-md shadow-sm p-2 border focus:ring-blue-500 focus:border-blue-500"
          >
            <option value="auto">Auto</option>
            <option value="verb">Verb</option>
            <option value="noun">Noun</option>
            <option value="adjective">Adjective</option>
          </select>
        </div>

        <button
          type="submit"
          disabled={loading || !word.trim()}
          className="w-full bg-blue-600 text-white font-semibold py-2 px-4 rounded-md hover:bg-blue-700 disabled:opacity-50 transition-colors"
        >
          {loading ? 'Generating...' : 'Generate'}
        </button>
      </form>
    </div>
  );
}
