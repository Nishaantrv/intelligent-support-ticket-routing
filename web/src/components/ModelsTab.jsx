import React, { useState } from 'react'
import { motion } from 'framer-motion'
import { Cpu, Sparkles, Zap, CheckCircle2, Loader2, Play, Brain } from 'lucide-react'
import { api } from '../api'

export default function ModelsTab({ modelStatus, onRefresh }) {
  const [warming, setWarming] = useState(false)
  const [testText, setTestText] = useState(
    'We were double charged $2,400 on our enterprise account and our checkout API is returning 502 errors!'
  )
  const [analyzing, setAnalyzing] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  async function handleWarmup() {
    setWarming(true)
    setError('')
    try {
      await api.warmupModels()
      await onRefresh()
    } catch (e) {
      setError(e.message)
    } finally {
      setWarming(false)
    }
  }

  async function handleAnalyze(e) {
    e.preventDefault()
    if (!testText.trim()) return
    setAnalyzing(true)
    setError('')
    try {
      const data = await api.analyzeText(testText.trim())
      setResult(data)
      await onRefresh()
    } catch (err) {
      setError(err.message)
    } finally {
      setAnalyzing(false)
    }
  }

  const device = modelStatus?.device || {}
  const models = modelStatus?.models || []

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
      className="space-y-6"
    >
      {/* Hardware & Warmup Header */}
      <div className="floating-card rounded-[26px] p-6 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-stone-900 text-amber-300 flex items-center justify-center shadow-sm">
            <Cpu className="w-6 h-6" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-bold text-stone-900">Local Hugging Face Multi-Model AI Engine</h2>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                100% Local
              </span>
              {device.profile && (
                <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-900 uppercase">
                  {device.profile === 'lite' ? 'Lite 8GB Mode · INT8' : 'Full Mode'}
                </span>
              )}
            </div>
            <p className="text-sm text-stone-500 mt-0.5">
              Accelerator: <strong className="text-stone-800">{device.device_label || 'Detecting...'}</strong> · PyTorch{' '}
              {device.torch_version || '—'}
              {device.process_ram_mb ? ` · App RAM: ${device.process_ram_mb} MB / ${device.ram_total_gb} GB` : ''}
            </p>
          </div>
        </div>
        <button
          onClick={handleWarmup}
          disabled={warming}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-stone-900 hover:bg-stone-800 text-white text-sm font-semibold shadow-sm transition disabled:opacity-60"
        >
          {warming ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4 text-amber-300" />}
          {warming ? 'Loading All 4 Models...' : 'Warm Up All 4 AI Models'}
        </button>
      </div>

      {/* 4 Model Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {models.map((m, idx) => (
          <motion.div
            key={m.key}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.07, duration: 0.35 }}
            whileHover={{ y: -3 }}
            className="floating-card rounded-[24px] p-5 flex flex-col justify-between"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <span className="px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700 text-[11px] font-bold uppercase tracking-wide">
                  Model {idx + 1}
                </span>
                {m.loaded ? (
                  <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-semibold">
                    <CheckCircle2 className="w-3.5 h-3.5" /> Loaded
                  </span>
                ) : (
                  <span className="px-2.5 py-1 rounded-full bg-stone-100 text-stone-500 text-xs font-medium">
                    Ready (Lazy Load)
                  </span>
                )}
              </div>
              <h3 className="mt-3 text-base font-bold text-stone-900">{m.name}</h3>
              <p className="text-xs font-mono text-indigo-600 mt-0.5 break-all">{m.hf_id}</p>
              <p className="text-sm text-stone-500 mt-2 leading-relaxed">{m.role}</p>
            </div>
            <div className="mt-4 pt-3 border-t border-stone-100 flex items-center justify-between text-xs text-stone-500">
              <span>Load time: {m.load_time_s ? `${m.load_time_s}s` : 'On demand'}</span>
              <span className="font-semibold text-stone-700">
                Last inference: {m.last_latency_ms ? `${m.last_latency_ms} ms` : '—'}
              </span>
            </div>
          </motion.div>
        ))}
      </div>

      {/* Interactive Live 4-Model Playground */}
      <div className="floating-card rounded-[26px] p-6">
        <div className="flex items-center gap-2 mb-3">
          <Brain className="w-5 h-5 text-indigo-600" />
          <h3 className="text-base font-bold text-stone-900">Live 4-Model AI Playground</h3>
          <span className="text-xs text-stone-400">— Test any customer message directly on all 4 local Hugging Face models</span>
        </div>

        <form onSubmit={handleAnalyze} className="flex flex-col sm:flex-row gap-3">
          <input
            value={testText}
            onChange={(e) => setTestText(e.target.value)}
            placeholder="Type any customer message..."
            className="flex-1 rounded-2xl bg-stone-50 border border-stone-200 px-4 py-3 text-sm text-stone-800 focus:outline-none focus:ring-2 focus:ring-indigo-400"
          />
          <button
            type="submit"
            disabled={analyzing}
            className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-2xl bg-stone-900 hover:bg-stone-800 text-white text-sm font-semibold transition disabled:opacity-60"
          >
            {analyzing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4 text-amber-300" />}
            {analyzing ? 'Inferring...' : 'Run All 4 Models'}
          </button>
        </form>

        {error && <div className="mt-3 text-sm text-rose-600 bg-rose-50 p-3 rounded-xl">{error}</div>}

        {result && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-5 grid grid-cols-1 md:grid-cols-3 gap-4"
          >
            <div className="p-4 rounded-2xl bg-stone-50 border border-stone-200/70">
              <div className="text-xs font-bold text-indigo-600 uppercase mb-1">1. DistilBART-MNLI Classifier</div>
              <div className="text-base font-bold text-stone-900">{result.classification.category}</div>
              <div className="text-xs text-stone-500">
                {result.classification.sub_category} · {Math.round(result.classification.confidence * 100)}% conf ({result.classification.latency_ms} ms)
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-stone-50 border border-stone-200/70">
              <div className="text-xs font-bold text-amber-600 uppercase mb-1">2. DistilRoBERTa Emotion</div>
              <div className="text-base font-bold text-stone-900 capitalize">
                {result.emotion.top_emotion} → {result.emotion.sentiment}
              </div>
              <div className="text-xs text-stone-500">Inference latency: {result.emotion.latency_ms} ms</div>
            </div>

            <div className="p-4 rounded-2xl bg-stone-50 border border-stone-200/70">
              <div className="text-xs font-bold text-emerald-600 uppercase mb-1">3. BGE-Small Knowledge Match</div>
              <div className="text-sm font-bold text-stone-900">
                {result.kb_matches?.[0]?.doc_id || 'None'}: {result.kb_matches?.[0]?.title || '—'}
              </div>
              <div className="text-xs text-stone-500">
                Semantic match: {Math.round((result.kb_matches?.[0]?.relevance_score || 0) * 100)}%
              </div>
            </div>

            <div className="md:col-span-3 p-4 rounded-2xl bg-gradient-to-r from-indigo-50 to-amber-50 border border-indigo-100">
              <div className="flex items-center gap-1.5 text-xs font-bold text-indigo-700 uppercase mb-1">
                <Sparkles className="w-3.5 h-3.5" /> 4. Qwen 2.5 Instruct Explanation
              </div>
              <p className="text-sm text-stone-800 leading-relaxed">{result.llm_explanation}</p>
            </div>
          </motion.div>
        )}
      </div>
    </motion.div>
  )
}
