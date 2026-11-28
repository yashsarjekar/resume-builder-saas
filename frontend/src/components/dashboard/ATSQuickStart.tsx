'use client';

/**
 * First-run activation card: "Your ATS score in 60 seconds".
 *
 * New users previously landed on a dashboard of usage counters with the only
 * "start" action at the bottom, leading into a long manual form — 72% never
 * created a resume or ran an analysis. This card gets them to the product's
 * value (a real ATS score for a real job) with one upload and one paste.
 */

import { useState } from 'react';
import Link from 'next/link';
import api from '@/lib/api';
import { trackEvent } from '@/lib/tracking';

interface QuickResult {
  resumeId: number;
  score: number;
  category: string;
  missing: string[];
  matched: string[];
  suggestions: string[];
}

interface Props {
  onDone?: () => void; // refresh dashboard data after a successful run
}

const MIN_JD = 50;

function scoreColor(score: number) {
  if (score >= 80) return '#22c55e';
  if (score >= 60) return '#eab308';
  return '#ef4444';
}

function apiError(err: unknown): { message: string; limit: boolean } {
  const e = err as { response?: { status?: number; data?: { detail?: unknown } } };
  const status = e.response?.status;
  const detail = e.response?.data?.detail;
  const text = typeof detail === 'string' ? detail : '';
  if (status === 429 || status === 403 || /limit/i.test(text)) {
    return { message: text || 'You have reached your free plan limit.', limit: true };
  }
  return { message: text || 'Something went wrong. Please try again.', limit: false };
}

export default function ATSQuickStart({ onDone }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [jd, setJd] = useState('');
  const [step, setStep] = useState<'idle' | 'uploading' | 'analyzing' | 'done'>('idle');
  const [error, setError] = useState<{ message: string; limit: boolean } | null>(null);
  const [result, setResult] = useState<QuickResult | null>(null);
  // Resume already uploaded for the current file — reused on retry so a
  // failed analysis doesn't upload (and count against the limit) twice.
  const [uploadedId, setUploadedId] = useState<number | null>(null);

  const busy = step === 'uploading' || step === 'analyzing';
  const canRun = !!file && jd.trim().length >= MIN_JD && !busy;

  const run = async () => {
    if (!file) return;
    setError(null);
    trackEvent('quickstart_started');
    let resumeId: number | null = uploadedId;
    try {
      if (!resumeId) {
        setStep('uploading');
        const form = new FormData();
        form.append('file', file);
        const up = await api.post('/api/resume/upload', form, {
          headers: { 'Content-Type': 'multipart/form-data' },
        });
        resumeId = up.data.id as number;
        setUploadedId(resumeId);
      }
      setStep('analyzing');
      const res = await api.post(`/api/ai/analyze-resume/${resumeId}`, {
        job_description: jd.trim(),
      });
      const d = res.data;
      setResult({
        resumeId: resumeId!,
        score: d.overall_ats_score ?? d.ats_score ?? 0,
        category: d.category ?? '',
        missing: d.keyword_analysis?.missing_critical_keywords?.slice(0, 8) ?? [],
        matched: d.keyword_analysis?.matched_keywords?.slice(0, 6) ?? [],
        suggestions: (d.actionable_suggestions ?? []).slice(0, 3).map((s: { action: string }) => s.action),
      });
      setStep('done');
      trackEvent('quickstart_completed', { score: d.overall_ats_score });
      onDone?.();
    } catch (err) {
      setError(apiError(err));
      setStep('idle');
      trackEvent('quickstart_failed');
    }
  };

  if (step === 'done' && result) {
    const color = scoreColor(result.score);
    return (
      <div className="glass-card rounded-2xl p-6 mb-8 border border-white/10">
        <div className="flex flex-col md:flex-row gap-6 md:items-center">
          <div className="flex-shrink-0 text-center">
            <div
              className="w-28 h-28 rounded-full flex flex-col items-center justify-center mx-auto"
              style={{ border: `6px solid ${color}`, background: `${color}14` }}
            >
              <span className="text-3xl font-black" style={{ color }}>{result.score}</span>
              <span className="text-[10px] uppercase tracking-wider text-white/50">ATS score</span>
            </div>
            {result.category && <p className="text-sm text-white/60 mt-2">{result.category}</p>}
          </div>

          <div className="flex-1 min-w-0">
            <h2 className="text-xl font-bold text-white mb-1">
              {result.score >= 80 ? 'Strong match — a few tweaks left' : 'Recruiter software may filter this resume out'}
            </h2>
            <p className="text-white/50 text-sm mb-4">
              Most companies screen resumes with an ATS before a human reads them. Here&apos;s what to fix for this job.
            </p>

            {result.missing.length > 0 && (
              <div className="mb-4">
                <p className="text-xs uppercase tracking-wider text-red-300/80 mb-2">Missing keywords from the job</p>
                <div className="flex flex-wrap gap-2">
                  {result.missing.map((k) => (
                    <span key={k} className="px-2.5 py-1 rounded-lg text-xs bg-red-500/10 border border-red-500/30 text-red-200">{k}</span>
                  ))}
                </div>
              </div>
            )}

            {result.suggestions.length > 0 && (
              <ol className="list-decimal pl-5 space-y-1 text-sm text-white/80 mb-5">
                {result.suggestions.map((s, i) => <li key={i}>{s}</li>)}
              </ol>
            )}

            <div className="flex flex-wrap gap-3">
              <Link
                href={`/builder?id=${result.resumeId}`}
                className="px-5 py-2.5 rounded-xl text-sm font-semibold text-white"
                style={{ background: 'linear-gradient(135deg,#7c3aed,#4f46e5)' }}
              >
                Fix it in the editor →
              </Link>
              <Link
                href="/pricing"
                onClick={() => trackEvent('quickstart_upgrade_click')}
                className="px-5 py-2.5 rounded-xl text-sm font-semibold border border-emerald-500/40 text-emerald-300 hover:bg-emerald-500/10 transition"
              >
                ✨ Let AI rewrite it for this job
              </Link>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="glass-card rounded-2xl p-6 mb-8 border border-indigo-500/30">
      <div className="flex items-center gap-2 mb-1">
        <span className="text-lg">⚡</span>
        <h2 className="text-xl font-bold text-white">Get your ATS score in 60 seconds</h2>
      </div>
      <p className="text-white/50 text-sm mb-5">
        Upload your current resume and paste a job you want. We&apos;ll show your match score, the keywords you&apos;re missing, and exactly what to fix.
      </p>

      <div className="grid md:grid-cols-2 gap-4">
        <label
          className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-6 cursor-pointer transition ${
            file ? 'border-emerald-500/50 bg-emerald-500/5' : 'border-white/15 hover:border-indigo-400/60'
          }`}
        >
          <span className="text-3xl mb-2">{file ? '✅' : '📄'}</span>
          <span className="text-sm font-semibold text-white text-center break-all">
            {file ? file.name : '1. Upload your resume'}
          </span>
          <span className="text-xs text-white/40 mt-1">PDF or Word, up to 10 MB</span>
          <input
            type="file"
            accept=".pdf,.doc,.docx"
            className="hidden"
            disabled={busy}
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null);
              setUploadedId(null);
              setResult(null);
              setError(null);
            }}
          />
        </label>

        <div className="flex flex-col">
          <textarea
            value={jd}
            onChange={(e) => setJd(e.target.value)}
            disabled={busy}
            placeholder="2. Paste the job description (from LinkedIn, Naukri, Indeed…)"
            className="flex-1 min-h-[140px] rounded-xl bg-white/5 border border-white/15 p-3 text-sm text-white placeholder-white/30 focus:outline-none focus:border-indigo-400"
          />
          {jd.length > 0 && jd.trim().length < MIN_JD && (
            <span className="text-xs text-white/40 mt-1">Paste a bit more of the job description ({MIN_JD - jd.trim().length} more characters)</span>
          )}
        </div>
      </div>

      {error && (
        <div className="mt-4 rounded-xl bg-red-500/10 border border-red-500/30 p-3 text-sm text-red-200">
          {error.message}{' '}
          {error.limit && (
            <Link href="/pricing" className="underline font-semibold text-white">See passes →</Link>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-4 mt-5">
        <button
          onClick={run}
          disabled={!canRun}
          className="px-6 py-3 rounded-xl text-sm font-semibold text-white disabled:opacity-40 disabled:cursor-not-allowed"
          style={{ background: 'linear-gradient(135deg,#7c3aed,#4f46e5)' }}
        >
          {step === 'uploading' ? 'Reading your resume…' : step === 'analyzing' ? 'Scoring against the job…' : 'Get my ATS score →'}
        </button>
        <Link href="/builder" className="text-sm text-white/50 hover:text-white">
          No resume yet? Build one from scratch
        </Link>
      </div>
    </div>
  );
}
