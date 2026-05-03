import React, { useEffect, useState } from 'react';
import { useParams, useSearchParams, useNavigate } from 'react-router-dom';
import { getJob, Job } from '../api/client';
import BackNav from '../components/BackNav';

export default function GenerationProgressPage() {
  const { jobId } = useParams<{ jobId: string }>();
  const [searchParams] = useSearchParams();
  const sessionId = searchParams.get('session');
  const navigate = useNavigate();

  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!jobId) return;

    const poll = async () => {
      try {
        const data = await getJob(jobId);
        setJob(data);

        if (data.status === 'completed' || data.status === 'completed_with_errors' || data.status === 'failed') {
          // Terminal state reached, let interval stop
          return data.status;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Error fetching job status');
      }
      return 'polling';
    };

    poll();
    const interval = setInterval(async () => {
      const status = await poll();
      if (status !== 'polling') {
        clearInterval(interval);
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [jobId]);

  if (!jobId || !sessionId) {
    return <div className="p-8 text-red-600">Missing job ID or session ID in URL.</div>;
  }

  if (error) {
    return <div className="p-8 text-red-600">Error: {error}</div>;
  }

  if (!job) {
    return <div className="p-8">Loading job status...</div>;
  }

  const isTerminal = job.status === 'completed' || job.status === 'completed_with_errors' || job.status === 'failed';
  const progressPercent = job.total_items > 0 ? Math.round((job.completed_items / job.total_items) * 100) : 0;

  return (
    <div className="max-w-2xl mx-auto p-8 text-center space-y-8">
      <div className="text-left">
        <BackNav />
      </div>
      <h1 className="text-3xl font-bold">Generating Cards</h1>
      
      <div className="bg-white p-8 rounded-xl shadow-sm border space-y-6">
        <div className="flex justify-between items-center text-sm font-medium text-gray-500">
          <span className="uppercase tracking-wider">Status: <span className="text-black">{job.status}</span></span>
          {job.error_count > 0 && <span className="text-red-600">{job.error_count} errors</span>}
        </div>

        <div className="w-full bg-gray-200 rounded-full h-4 overflow-hidden">
          <div 
            className="bg-blue-600 h-4 transition-all duration-500 ease-out"
            style={{ width: `${progressPercent}%` }}
          />
        </div>

        <div className="text-xl">
          {job.completed_items} / {job.total_items} items processed
        </div>

        {job.status === 'failed' && (
          <div className="text-red-600 font-medium">Generation failed entirely.</div>
        )}

        {isTerminal && job.status !== 'failed' && (
          <div className="pt-4">
            <button
              onClick={() => navigate(`/review/${sessionId}`)}
              className="bg-blue-600 text-white font-semibold py-3 px-8 rounded-lg hover:bg-blue-700 transition-colors"
            >
              Go to Review
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
