import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  X,
  Sparkles,
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  BookOpen,
  Cpu,
  ChevronDown,
  ChevronUp,
  UserCheck,
  Zap,
  Lock,
} from 'lucide-react'
import { api } from '../api'

const CATEGORIES = [
  'Billing & Payments',
  'Technical Support',
  'Account & Access',
  'Security & Compliance',
  'Feature Request & Feedback',
]

const QUEUES = [
  'billing-ops',
  'tech-tier2',
  'account-support',
  'secops-legal',
  'enterprise-vip',
  'product-feedback',
]

const EMOTION_COLORS = {
  anger: 'bg-rose-500',
  disgust: 'bg-orange-500',
  fear: 'bg-amber-500',
  sadness: 'bg-indigo-400',
  surprise: 'bg-sky-400',
  neutral: 'bg-stone-400',
  joy: 'bg-emerald-500',
}

export default function TicketDrawer({ ticket, onClose, onUpdated }) {
  const [showTrace, setShowTrace] = useState(false)
  const [overrideMode, setOverrideMode] = useState(false)
  const [ovCat, setOvCat] = useState(ticket?.category || CATEGORIES[0])
  const [ovPrio, setOvPrio] = useState(ticket?.priority || 'P2')
  const [ovQueue, setOvQueue] = useState(ticket?.assigned_queue || 'tech-tier2')
  const [notes, setNotes] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [feedbackBanner, setFeedbackBanner] = useState('')

  if (!ticket) return null

  const catScores = Object.entries(ticket.category_scores || {}).sort((a, b) => b[1] - a[1])
  const emoScores = Object.entries(ticket.emotion_scores || {})
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)

  async function handleReview(action) {
    setSubmitting(true)
    setFeedbackBanner('')
    try {
      const updated = await api.reviewTicket(ticket.id, {
        reviewer_name: 'Support Lead',
        action,
        override_category: action === 'override' ? ovCat : null,
        override_priority: action === 'override' ? ovPrio : null,
        override_queue: action === 'override' ? ovQueue : null,
        notes,
      })
      setFeedbackBanner(
        action === 'override'
          ? 'Saved override & taught the AI feedback memory in ChromaDB!'
          : 'Approved AI decision and assigned to specialist!'
      )
      setOverrideMode(false)
      onUpdated?.(updated)
    } catch (e) {
      setFeedbackBanner(`Error: ${e.message}`)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AnimatePresence>
      <motion.div
        className="fixed inset-0 z-50 flex justify-end bg-stone-900/25 backdrop-blur-sm"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={onClose}
      >
        <motion.div
          className="relative h-full w-full max-w-2xl overflow-y-auto bg-[#FAF7F3] p-7 shadow-2xl border-l border-white/80"
          initial={{ x: '100%' }}
          animate={{ x: 0 }}
          exit={{ x: '100%' }}
          transition={{ type: 'spring', stiffness: 320, damping: 32 }}
          onClick={(e) => e.stopPropagation()}
        >
          {/* Header */}
          <div className="flex items-start justify-between gap-4 pb-5 border-b border-stone-200/70">
            <div>
              <div className="flex flex-wrap items-center gap-2 mb-2">
                <span className="text-xs font-semibold tracking-wide text-stone-500">{ticket.id}</span>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-stone-900 text-white">
                  {ticket.priority}
                </span>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">
                  {ticket.category}
                </span>
                {ticket.status === 'AUTO_RESOLVED' && (
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-700">
                    ✨ AI Auto-Resolved
                  </span>
                )}
                {ticket.status === 'PENDING_HITL' && (
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-100 text-rose-700">
                    ⚠️ Needs Human Approval
                  </span>
                )}
              </div>
              <h2 className="text-xl font-bold text-stone-900 leading-snug">{ticket.subject}</h2>
              <p className="text-sm text-stone-500 mt-1">
                From <strong className="text-stone-700">{ticket.customer_name}</strong> ({ticket.customer_tier} plan) ·{' '}
                {ticket.processing_time_ms} ms via <span className="font-medium text-indigo-600">{ticket.llm_provider_used}</span>
              </p>
            </div>
            <button
              onClick={onClose}
              className="p-2 rounded-full bg-white hover:bg-stone-100 text-stone-600 shadow-sm transition"
              aria-label="Close inspector"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Plain-English AI Verdict */}
          <div className="mt-5 p-5 rounded-[22px] bg-gradient-to-br from-indigo-50 via-white to-amber-50/70 border border-indigo-100/80 shadow-sm">
            <div className="flex items-center gap-2 text-indigo-700 text-xs font-bold uppercase tracking-wider mb-1.5">
              <Sparkles className="w-4 h-4" /> Plain-English AI Verdict
            </div>
            <p className="text-stone-800 text-[15px] leading-relaxed">
              {ticket.plain_english_summary || ticket.routing_rationale}
            </p>
            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              <span className="px-2.5 py-1 rounded-full bg-white text-stone-700 border border-stone-200/70">
                Queue: <strong>{ticket.assigned_queue}</strong>
              </span>
              <span className="px-2.5 py-1 rounded-full bg-white text-stone-700 border border-stone-200/70">
                Specialist: <strong>{ticket.assigned_agent_name || 'AI Self-Service'}</strong>
              </span>
              <span className="px-2.5 py-1 rounded-full bg-white text-stone-700 border border-stone-200/70">
                Confidence: <strong>{Math.round(ticket.confidence * 100)}%</strong>
              </span>
              <span className="px-2.5 py-1 rounded-full bg-white text-stone-700 border border-stone-200/70">
                Mood: <strong>{ticket.sentiment}</strong>
              </span>
            </div>
          </div>

          {/* Guardrail Alerts */}
          {(ticket.pii_redacted_count > 0 ||
            ticket.prompt_injection_detected ||
            ticket.outage_linked ||
            (ticket.hitl_reasons && ticket.hitl_reasons.length > 0)) && (
            <div className="mt-4 space-y-2">
              {ticket.pii_redacted_count > 0 && (
                <div className="flex items-center gap-2.5 p-3.5 rounded-2xl bg-sky-50 border border-sky-100 text-sky-900 text-sm">
                  <Lock className="w-4 h-4 shrink-0 text-sky-600" />
                  <span>
                    <strong>Privacy Shield:</strong> Automatically redacted {ticket.pii_redacted_count} sensitive item(s) before AI inference.
                  </span>
                </div>
              )}
              {ticket.prompt_injection_detected && (
                <div className="flex items-center gap-2.5 p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-sm">
                  <AlertTriangle className="w-4 h-4 shrink-0 text-rose-600" />
                  <span>
                    <strong>Security Shield Blocked Prompt Injection:</strong> Auto-resolution was vetoed and ticket quarantined for human review.
                  </span>
                </div>
              )}
              {ticket.outage_linked && (
                <div className="flex items-center gap-2.5 p-3.5 rounded-2xl bg-amber-50 border border-amber-200 text-amber-900 text-sm">
                  <Zap className="w-4 h-4 shrink-0 text-amber-600" />
                  <span>
                    <strong>Live Outage Linked:</strong> Automatically correlated with an active platform incident to fast-track escalation.
                  </span>
                </div>
              )}
              {ticket.hitl_reasons?.length > 0 && (
                <div className="p-3.5 rounded-2xl bg-white border border-stone-200 text-stone-700 text-xs space-y-1">
                  <div className="font-semibold text-stone-900">Why Human Review Was Requested:</div>
                  {ticket.hitl_reasons.map((r, i) => (
                    <div key={i}>• {r}</div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Customer Message (Redacted) */}
          <div className="mt-5 p-4 rounded-2xl bg-white border border-stone-200/70">
            <div className="text-xs font-semibold uppercase tracking-wider text-stone-400 mb-1.5">
              Customer Message (PII-Safe)
            </div>
            <p className="text-sm text-stone-700 leading-relaxed whitespace-pre-wrap">{ticket.redacted_body}</p>
          </div>

          {/* Live Neural Model Confidence & Emotion Bars */}
          <div className="mt-5 grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="p-4 rounded-2xl bg-white border border-stone-200/70">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-bold uppercase tracking-wider text-stone-500">
                  DistilBART-MNLI Classifier
                </span>
                <Cpu className="w-3.5 h-3.5 text-indigo-500" />
              </div>
              <div className="space-y-2.5">
                {catScores.map(([cat, score]) => {
                  const pct = Math.round(score * 100)
                  const isTop = cat === ticket.category
                  return (
                    <div key={cat}>
                      <div className="flex justify-between text-xs mb-1">
                        <span className={isTop ? 'font-bold text-stone-900' : 'text-stone-500'}>{cat}</span>
                        <span className="font-semibold text-stone-700">{pct}%</span>
                      </div>
                      <div className="h-2 rounded-full bg-stone-100 overflow-hidden">
                        <motion.div
                          initial={{ width: 0 }}
                          animate={{ width: `${Math.max(4, pct)}%` }}
                          transition={{ duration: 0.6, ease: 'easeOut' }}
                          className={`h-full rounded-full ${isTop ? 'bg-indigo-600' : 'bg-stone-300'}`}
                        />
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-stone-200/70">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-bold uppercase tracking-wider text-stone-500">
                  DistilRoBERTa 7-Emotion AI
                </span>
                <Sparkles className="w-3.5 h-3.5 text-amber-500" />
              </div>
              <div className="space-y-2.5">
                {emoScores.map(([emo, score]) => {
                  const pct = Math.round(score * 100)
                  return (
                    <div key={emo}>
                      <div className="flex justify-between text-xs mb-1 capitalize">
                        <span className="font-medium text-stone-700">{emo}</span>
                        <span className="font-semibold text-stone-600">{pct}%</span>
                      </div>
                      <div className="h-2 rounded-full bg-stone-100 overflow-hidden">
                        <motion.div
                          initial={{ width: 0 }}
                          animate={{ width: `${Math.max(4, pct)}%` }}
                          transition={{ duration: 0.6, ease: 'easeOut' }}
                          className={`h-full rounded-full ${EMOTION_COLORS[emo] || 'bg-stone-400'}`}
                        />
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          </div>

          {/* Ready-to-Send AI Reply + Knowledge Base Citations */}
          <div className="mt-5 p-5 rounded-2xl bg-white border border-stone-200/70">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-700 mb-2">
              <BookOpen className="w-4 h-4" /> Qwen2.5 Draft Reply &amp; Matched Guides
            </div>
            <p className="text-sm text-stone-700 whitespace-pre-wrap leading-relaxed">
              {ticket.draft_response || 'No customer draft generated.'}
            </p>
            {ticket.kb_citations?.length > 0 && (
              <div className="mt-3 pt-3 border-t border-stone-100 flex flex-wrap gap-2">
                {ticket.kb_citations.map((c) => (
                  <span
                    key={c.doc_id}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-800 text-xs font-medium"
                  >
                    <strong>{c.doc_id}</strong> {c.title} ({Math.round(c.relevance_score * 100)}%)
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Human-in-the-Loop Action Bar */}
          <div className="mt-5 p-5 rounded-[22px] bg-[#171717] text-white">
            <div className="flex items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2 text-sm font-bold">
                  <UserCheck className="w-4 h-4 text-amber-300" />
                  Human-in-the-Loop Control
                </div>
                <p className="text-xs text-stone-300 mt-0.5">
                  Approve the AI routing or override it to teach the local AI memory for future tickets.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  disabled={submitting}
                  onClick={() => handleReview('approve')}
                  className="px-4 py-2 rounded-full bg-emerald-500 hover:bg-emerald-400 text-stone-950 text-xs font-bold transition disabled:opacity-50"
                >
                  ✓ Approve
                </button>
                <button
                  disabled={submitting}
                  onClick={() => setOverrideMode((v) => !v)}
                  className="px-4 py-2 rounded-full bg-white/15 hover:bg-white/25 text-white text-xs font-semibold transition"
                >
                  {overrideMode ? 'Cancel' : 'Override & Teach AI'}
                </button>
              </div>
            </div>

            {feedbackBanner && (
              <div className="mt-3 p-2.5 rounded-xl bg-emerald-500/20 text-emerald-200 text-xs flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" /> {feedbackBanner}
              </div>
            )}

            {overrideMode && (
              <div className="mt-4 pt-4 border-t border-white/15 grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="text-[11px] text-stone-300 block mb-1">Correct Category</label>
                  <select
                    value={ovCat}
                    onChange={(e) => setOvCat(e.target.value)}
                    className="w-full rounded-xl bg-white/10 border border-white/20 px-2.5 py-2 text-xs text-white"
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c} className="text-stone-900">
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-[11px] text-stone-300 block mb-1">Priority</label>
                  <select
                    value={ovPrio}
                    onChange={(e) => setOvPrio(e.target.value)}
                    className="w-full rounded-xl bg-white/10 border border-white/20 px-2.5 py-2 text-xs text-white"
                  >
                    {['P0', 'P1', 'P2', 'P3'].map((p) => (
                      <option key={p} value={p} className="text-stone-900">
                        {p}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-[11px] text-stone-300 block mb-1">Target Queue</label>
                  <select
                    value={ovQueue}
                    onChange={(e) => setOvQueue(e.target.value)}
                    className="w-full rounded-xl bg-white/10 border border-white/20 px-2.5 py-2 text-xs text-white"
                  >
                    {QUEUES.map((q) => (
                      <option key={q} value={q} className="text-stone-900">
                        {q}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="sm:col-span-3 flex gap-2">
                  <input
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Optional note explaining why (saved to AI feedback memory)..."
                    className="flex-1 rounded-xl bg-white/10 border border-white/20 px-3 py-2 text-xs text-white placeholder:text-stone-400"
                  />
                  <button
                    disabled={submitting}
                    onClick={() => handleReview('override')}
                    className="px-4 py-2 rounded-xl bg-amber-400 hover:bg-amber-300 text-stone-950 text-xs font-bold transition"
                  >
                    Save &amp; Teach AI
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Optional Technical Agent Step Trace */}
          <div className="mt-5">
            <button
              onClick={() => setShowTrace((v) => !v)}
              className="w-full flex items-center justify-between px-4 py-3 rounded-2xl bg-white border border-stone-200/70 text-xs font-semibold text-stone-600 hover:text-stone-900 transition"
            >
              <span className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-indigo-500" />
                View Step-by-Step LangGraph Agent Trace ({ticket.trace?.length || 0} steps)
              </span>
              {showTrace ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>
            <AnimatePresence>
              {showTrace && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  className="overflow-hidden"
                >
                  <div className="mt-3 space-y-2.5">
                    {(ticket.trace || []).map((step, idx) => (
                      <div key={idx} className="p-3.5 rounded-2xl bg-white border border-stone-200/60 text-xs">
                        <div className="flex justify-between font-bold text-stone-800">
                          <span>
                            {idx + 1}. {step.agent}
                          </span>
                          <span className="text-stone-400">{step.duration_ms} ms</span>
                        </div>
                        <p className="text-stone-600 mt-1">{step.summary}</p>
                        {step.tools_called?.length > 0 && (
                          <div className="mt-1.5 flex flex-wrap gap-1.5">
                            {step.tools_called.map((t) => (
                              <span key={t} className="px-2 py-0.5 rounded-full bg-stone-100 text-stone-600 text-[10px]">
                                {t}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  )
}
