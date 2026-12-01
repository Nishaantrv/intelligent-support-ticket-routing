import React, { useEffect, useState, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Bell,
  Sparkles,
  Plus,
  ChevronRight,
  Mic,
  MicOff,
  Send,
  ShieldAlert,
  CreditCard,
  Wrench,
  KeyRound,
  Lightbulb,
  CheckCircle2,
  Clock,
  Cpu,
  Zap,
  RefreshCw,
  ArrowUpRight,
  Users,
  Activity,
} from 'lucide-react'
import { api, QUICK_TICKET_PRESETS } from './api'
import WaveformVisualizer from './components/WaveformVisualizer'
import TicketDrawer from './components/TicketDrawer'
import ModelsTab from './components/ModelsTab'
import NewTicketModal from './components/NewTicketModal'

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'tickets', label: 'Tickets' },
  { id: 'models', label: 'AI Models' },
  { id: 'analytics', label: 'AI Analysis' },
]

const TEAM_AVATARS = [
  { initials: 'PN', bg: 'bg-amber-200 text-amber-900', name: 'Priya Nair' },
  { initials: 'KT', bg: 'bg-sky-200 text-sky-900', name: 'Kenji Takahashi' },
  { initials: 'RV', bg: 'bg-rose-200 text-rose-900', name: 'Rachel Vance' },
]

function getCategoryIcon(category) {
  switch (category) {
    case 'Billing & Payments':
      return <CreditCard className="w-4 h-4 text-amber-600" />
    case 'Security & Compliance':
      return <ShieldAlert className="w-4 h-4 text-rose-600" />
    case 'Account & Access':
      return <KeyRound className="w-4 h-4 text-indigo-600" />
    case 'Feature Request & Feedback':
      return <Lightbulb className="w-4 h-4 text-emerald-600" />
    default:
      return <Wrench className="w-4 h-4 text-stone-700" />
  }
}

function getPriorityPill(priority) {
  if (priority === 'P0') return { text: '🔥 Critical P0', cls: 'bg-rose-500 text-white' }
  if (priority === 'P1') return { text: '⚡ High P1', cls: 'bg-amber-400 text-stone-950' }
  if (priority === 'P2') return { text: 'Medium P2', cls: 'bg-sky-100 text-sky-800' }
  return { text: 'Low P3', cls: 'bg-emerald-100 text-emerald-800' }
}

function formatSla(iso, status) {
  if (status === 'AUTO_RESOLVED') return 'Instant AI'
  if (!iso) return 'Queued'
  const diffHrs = Math.max(1, Math.round((new Date(iso).getTime() - Date.now()) / 3600000))
  return diffHrs <= 24 ? `${diffHrs}h left` : `${Math.round(diffHrs / 24)}d left`
}

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard')
  const [scopeMode, setScopeMode] = useState('all') // 'all' | 'hitl'
  const [selectedQueue, setSelectedQueue] = useState('All')

  const [tickets, setTickets] = useState([])
  const [metrics, setMetrics] = useState(null)
  const [queues, setQueues] = useState([])
  const [outages, setOutages] = useState([])
  const [customers, setCustomers] = useState([])
  const [modelStatus, setModelStatus] = useState(null)

  const [selectedTicket, setSelectedTicket] = useState(null)
  const [newModalOpen, setNewModalOpen] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [processingLabel, setProcessingLabel] = useState('')
  const [quickInput, setQuickInput] = useState('')
  const [listening, setListening] = useState(false)
  const [toast, setToast] = useState('')

  const recognitionRef = useRef(null)

  async function refreshAll() {
    try {
      const [tList, mData, qData, oData, cData, msData] = await Promise.all([
        api.listTickets(),
        api.metrics(),
        api.queues(),
        api.outages(),
        api.customers(),
        api.modelsStatus(),
      ])
      setTickets(tList)
      setMetrics(mData)
      setQueues(qData)
      setOutages(oData)
      setCustomers(cData)
      setModelStatus(msData)
    } catch (err) {
      showToast(`Backend connecting... (${err.message})`)
    }
  }

  useEffect(() => {
    refreshAll()
  }, [])

  function showToast(msg) {
    setToast(msg)
    setTimeout(() => setToast(''), 4200)
  }

  async function runTicketThroughAI(payload, friendlyName = '') {
    setSubmitting(true)
    setProcessingLabel(friendlyName || payload.subject)
    try {
      const created = await api.createTicket(payload)
      await refreshAll()
      setSelectedTicket(created)
      showToast(
        created.status === 'AUTO_RESOLVED'
          ? `✨ AI Auto-Resolved ${created.id} in ${created.processing_time_ms} ms!`
          : `🧭 ${created.id} routed to ${created.assigned_queue} (${created.priority})`
      )
    } catch (err) {
      showToast(`AI Error: ${err.message}`)
    } finally {
      setSubmitting(false)
      setProcessingLabel('')
    }
  }

  async function handleQuickBoxSubmit(e) {
    e.preventDefault()
    const text = quickInput.trim()
    if (text.length < 5) return
    const firstSentence = text.split(/[.!?\n]/)[0].slice(0, 72) || 'Customer support request'
    setQuickInput('')
    await runTicketThroughAI(
      {
        subject: firstSentence.length >= 3 ? firstSentence : 'Support request',
        body: text,
        customer_email: 'elena.vance@apexfintech.com',
        channel: listening ? 'voice' : 'chat',
      },
      'Live Voice / Chat Ticket'
    )
  }

  function toggleVoiceCapture() {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRec) {
      showToast('Voice capture works in Chrome/Edge — you can type directly into the box!')
      return
    }
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop()
      setListening(false)
      return
    }
    const rec = new SpeechRec()
    rec.lang = 'en-US'
    rec.interimResults = false
    rec.onstart = () => setListening(true)
    rec.onend = () => setListening(false)
    rec.onerror = () => setListening(false)
    rec.onresult = (event) => {
      const spoken = event.results?.[0]?.[0]?.transcript || ''
      if (spoken) setQuickInput((prev) => (prev ? `${prev} ${spoken}` : spoken))
    }
    recognitionRef.current = rec
    rec.start()
  }

  async function handleToggleOutage(id) {
    await api.toggleOutage(id)
    await refreshAll()
    showToast(`Toggled system outage ${id}`)
  }

  const filteredTickets = tickets.filter((t) => {
    if (scopeMode === 'hitl' && !t.requires_hitl && t.status !== 'PENDING_HITL') return false
    if (selectedQueue !== 'All' && t.assigned_queue !== selectedQueue) return false
    return true
  })

  const pendingHitlCount = tickets.filter((t) => t.requires_hitl || t.status === 'PENDING_HITL').length
  const totalCount = metrics?.total_tickets || 0
  const avgConfidencePct = totalCount > 0 ? Math.round((metrics?.avg_confidence || 0.92) * 100) : 94
  const loadedModelsCount = (modelStatus?.models || []).filter((m) => m.loaded).length

  return (
    <div className="min-h-screen lisso-stage p-3 sm:p-6 md:p-8">
      {/* Main Floating Rounded Frame (matching the Lisso aesthetic) */}
      <div className="mx-auto max-w-[1380px] rounded-[34px] bg-white/45 backdrop-blur-2xl border border-white/75 shadow-[0_30px_90px_-30px_rgba(28,25,23,0.18)] overflow-hidden">
        {/* TOP NAVIGATION PILL BAR */}
        <header className="px-6 py-4 bg-white/80 backdrop-blur-xl border-b border-stone-200/40 flex flex-wrap items-center justify-between gap-4">
          {/* Brand Logo */}
          <div className="flex items-center gap-2.5">
            <motion.div
              animate={{ rotate: submitting ? 360 : 0 }}
              transition={{ duration: 2.2, repeat: submitting ? Infinity : 0, ease: 'linear' }}
              className="w-9 h-9 rounded-full bg-stone-900 text-white flex items-center justify-center shadow-sm"
            >
              <Sparkles className="w-4 h-4 text-amber-300" />
            </motion.div>
            <div>
              <span className="text-lg font-extrabold tracking-tight text-stone-900">Lisso</span>
              <span className="ml-1.5 text-[11px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-900">
                Local AI
              </span>
            </div>
          </div>

          {/* Center Nav with Framer Motion Gliding Pill */}
          <nav className="flex items-center gap-1 bg-stone-100/75 p-1 rounded-full">
            {NAV_ITEMS.map((item) => {
              const active = activeTab === item.id
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`relative px-4 py-1.5 rounded-full text-sm font-medium transition ${
                    active ? 'text-stone-900 font-semibold' : 'text-stone-500 hover:text-stone-800'
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="nav-pill"
                      transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                      className="absolute inset-0 rounded-full bg-white shadow-sm"
                    />
                  )}
                  <span className="relative z-10">{item.label}</span>
                </button>
              )
            })}
          </nav>

          {/* Right Controls: Segmented Toggle + Bell */}
          <div className="flex items-center gap-3">
            <div className="flex items-center bg-stone-200/70 p-1 rounded-full">
              <button
                onClick={() => setScopeMode('all')}
                className={`px-3.5 py-1 rounded-full text-xs font-semibold transition ${
                  scopeMode === 'all' ? 'bg-stone-900 text-white shadow-sm' : 'text-stone-600 hover:text-stone-900'
                }`}
              >
                All Tickets
              </button>
              <button
                onClick={() => setScopeMode('hitl')}
                className={`px-3.5 py-1 rounded-full text-xs font-semibold transition flex items-center gap-1.5 ${
                  scopeMode === 'hitl' ? 'bg-stone-900 text-white shadow-sm' : 'text-stone-600 hover:text-stone-900'
                }`}
              >
                Review
                {pendingHitlCount > 0 && (
                  <span className="px-1.5 py-0.2 rounded-full bg-amber-400 text-stone-950 text-[10px] font-bold">
                    {pendingHitlCount}
                  </span>
                )}
              </button>
            </div>

            <button
              onClick={() => setScopeMode((s) => (s === 'hitl' ? 'all' : 'hitl'))}
              className="relative w-10 h-10 rounded-full bg-stone-900 text-white flex items-center justify-center hover:bg-stone-800 transition shadow-sm"
              title="Toggle Human-in-the-Loop review queue"
            >
              <Bell className="w-4 h-4" />
              {pendingHitlCount > 0 && (
                <span className="absolute -top-0.5 -right-0.5 w-4 h-4 rounded-full bg-rose-500 text-[10px] font-bold flex items-center justify-center">
                  {pendingHitlCount}
                </span>
              )}
            </button>
          </div>
        </header>

        {/* GREETING & TEAM ROW (exact Lisso composition) */}
        <div className="px-6 md:px-9 pt-7 pb-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="w-12 h-12 rounded-full bg-gradient-to-tr from-indigo-500 via-sky-400 to-amber-300 p-0.5 shadow-sm">
              <div className="w-full h-full rounded-full bg-white flex items-center justify-center font-extrabold text-stone-800 text-sm">
                AI
              </div>
            </div>
            <div>
              <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-stone-900">Hi, Support Team!</h1>
              <div className="flex items-center gap-2 text-xs text-stone-500 mt-0.5">
                <span className="inline-block w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                <span>
                  {modelStatus?.device?.profile === 'lite' ? 'Lite 8GB INT8 Mode' : 'Full AI Mode'} ·{' '}
                  <strong>{loadedModelsCount}/4</strong> HF models warm
                  {modelStatus?.device?.process_ram_mb ? ` · ${Math.round(modelStatus.device.process_ram_mb)} MB RAM` : ''}
                </span>
              </div>
            </div>
          </div>

          <div className="hidden lg:block text-center">
            <span className="text-base font-semibold text-stone-800">
              {activeTab === 'dashboard' && "Today's Tickets"}
              {activeTab === 'tickets' && 'All Smart Queues'}
              {activeTab === 'models' && 'Local Hugging Face Brain'}
              {activeTab === 'analytics' && 'AI Performance & Outages'}
            </span>
          </div>

          {/* Overlapping Specialists Stack */}
          <div className="flex items-center gap-3">
            <span className="text-xs font-medium text-stone-500">Specialists:</span>
            <div className="flex items-center -space-x-2">
              {TEAM_AVATARS.map((av) => (
                <div
                  key={av.initials}
                  title={av.name}
                  className={`w-8 h-8 rounded-full border-2 border-white flex items-center justify-center text-[11px] font-bold shadow-sm ${av.bg}`}
                >
                  {av.initials}
                </div>
              ))}
              <div className="w-8 h-8 rounded-full border-2 border-white bg-white text-stone-700 flex items-center justify-center text-[11px] font-bold shadow-sm">
                +9
              </div>
            </div>
          </div>
        </div>

        {/* TOAST NOTIFICATION */}
        <AnimatePresence>
          {toast && (
            <motion.div
              initial={{ opacity: 0, y: -12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              className="mx-6 md:mx-9 mb-3 px-4 py-2.5 rounded-2xl bg-stone-900 text-white text-xs font-medium flex items-center justify-between shadow-lg"
            >
              <span>{toast}</span>
              <button onClick={() => setToast('')} className="text-stone-400 hover:text-white ml-4">
                Dismiss
              </button>
            </motion.div>
          )}
        </AnimatePresence>

        {/* MAIN CONTENT AREA */}
        <main className="px-6 md:px-9 pb-10 pt-2">
          {activeTab === 'models' && <ModelsTab modelStatus={modelStatus} onRefresh={refreshAll} />}

          {activeTab === 'analytics' && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              className="space-y-6"
            >
              {/* Outage Control Cards */}
              <div className="floating-card rounded-[26px] p-6">
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <Zap className="w-5 h-5 text-amber-500" />
                    <h2 className="text-base font-bold text-stone-900">Live Platform Outage Feed (Connected to Triage Agent)</h2>
                  </div>
                  <span className="text-xs text-stone-500">Toggle to test real-time P0 outage escalation</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {outages.map((o) => {
                    const isActive = o.status === 'ACTIVE'
                    return (
                      <div
                        key={o.id}
                        className={`p-4 rounded-2xl border flex items-center justify-between gap-4 transition ${
                          isActive ? 'bg-rose-50/70 border-rose-200' : 'bg-emerald-50/60 border-emerald-200'
                        }`}
                      >
                        <div>
                          <div className="flex items-center gap-2">
                            <span
                              className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                                isActive ? 'bg-rose-500 text-white' : 'bg-emerald-600 text-white'
                              }`}
                            >
                              {o.status}
                            </span>
                            <span className="text-xs font-bold text-stone-800">
                              {o.id} ({o.severity})
                            </span>
                          </div>
                          <div className="text-sm font-semibold text-stone-900 mt-1">{o.title}</div>
                          <div className="text-xs text-stone-500 mt-0.5">{o.product_area}</div>
                        </div>
                        <button
                          onClick={() => handleToggleOutage(o.id)}
                          className="px-3.5 py-2 rounded-full bg-white hover:bg-stone-100 border border-stone-200 text-xs font-semibold text-stone-800 shrink-0 transition"
                        >
                          {isActive ? 'Mark Resolved' : 'Simulate Active'}
                        </button>
                      </div>
                    )
                  })}
                </div>
              </div>

              {/* Queue Capacity & Specialist Load */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {queues.map((q) => (
                  <div key={q.queue} className="floating-card rounded-[24px] p-5">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-sm font-bold text-stone-900">{q.queue}</span>
                      <span className="text-xs font-semibold text-stone-500">
                        {q.active_tickets}/{q.max_capacity} load
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-stone-100 overflow-hidden mb-3">
                      <div
                        className={`h-full rounded-full ${
                          q.utilization_pct > 80 ? 'bg-rose-500' : 'bg-indigo-500'
                        }`}
                        style={{ width: `${Math.min(100, q.utilization_pct)}%` }}
                      />
                    </div>
                    <div className="space-y-1.5">
                      {q.agents.map((a) => (
                        <div key={a.id} className="flex items-center justify-between text-xs">
                          <span className="text-stone-700 font-medium">
                            {a.name} <span className="text-stone-400">({a.seniority})</span>
                          </span>
                          <span className="text-stone-500">
                            {a.active_tickets}/{a.max_capacity}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </motion.div>
          )}

          {(activeTab === 'dashboard' || activeTab === 'tickets') && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              {/* LEFT COLUMN — Project Selector + Giant Hero Metric + Golden Activity Card */}
              <div className="lg:col-span-3 space-y-6">
                {/* Workspace / Queue Pill Selector */}
                <div className="glass-pill rounded-full px-4 py-2.5 flex items-center justify-between shadow-sm">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-full bg-amber-100 text-amber-700 flex items-center justify-center font-bold">
                      <Activity className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-xs font-bold text-stone-900">CloudPulse Queue</div>
                      <select
                        value={selectedQueue}
                        onChange={(e) => setSelectedQueue(e.target.value)}
                        className="bg-transparent text-xs text-stone-500 font-medium focus:outline-none cursor-pointer"
                      >
                        <option value="All">All Smart Queues</option>
                        <option value="ai-self-service">AI Self-Service</option>
                        <option value="enterprise-vip">Enterprise VIP</option>
                        <option value="tech-tier2">Technical Tier 2</option>
                        <option value="billing-ops">Billing Ops</option>
                        <option value="account-support">Account Support</option>
                        <option value="secops-legal">SecOps &amp; Legal</option>
                        <option value="product-feedback">Product Feedback</option>
                      </select>
                    </div>
                  </div>
                </div>

                {/* Giant Minimalist Hero Metric (like "85% Today's productivity") */}
                <div className="px-2 pt-2">
                  <motion.div
                    key={avgConfidencePct}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="text-[72px] leading-none font-light tracking-tight text-stone-900"
                  >
                    {avgConfidencePct}%
                  </motion.div>
                  <p className="text-sm text-stone-500 mt-2 font-medium">
                    AI triage confidence
                    {totalCount > 0 ? ` across ${totalCount} ticket${totalCount > 1 ? 's' : ''}` : ' (ready)'}
                  </p>
                </div>

                {/* Warm Golden-Amber Activity Card (signature Lisso element) */}
                <motion.div
                  whileHover={{ y: -4 }}
                  transition={{ type: 'spring', stiffness: 300, damping: 22 }}
                  className="relative rounded-[26px] bg-gradient-to-br from-[#FDE068] via-[#F9D353] to-[#F3C63F] p-5 pb-8 shadow-[0_18px_40px_-14px_rgba(217,159,24,0.45)]"
                >
                  <div className="flex items-center justify-between mb-5">
                    <span className="text-sm font-semibold text-stone-900">AI Ticket Activity</span>
                    <span className="px-2.5 py-0.5 rounded-full bg-indigo-500 text-white text-[11px] font-semibold shadow-sm">
                      Live Stats
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-2 text-stone-900">
                    <div>
                      <div className="text-2xl font-bold">{metrics?.auto_resolved_count ?? 0}</div>
                      <div className="text-[11px] text-stone-700 font-medium">Auto-Solved</div>
                    </div>
                    <div>
                      <div className="text-2xl font-bold">{metrics?.routed_count ?? 0}</div>
                      <div className="text-[11px] text-stone-700 font-medium">Routed</div>
                    </div>
                    <div>
                      <div className="text-2xl font-bold">{pendingHitlCount}</div>
                      <div className="text-[11px] text-stone-700 font-medium">Review</div>
                    </div>
                  </div>

                  {/* Floating circular bottom-edge action button */}
                  <button
                    onClick={() => setNewModalOpen(true)}
                    title="Submit a new ticket"
                    className="absolute -bottom-5 left-1/2 -translate-x-1/2 w-10 h-10 rounded-full bg-white text-stone-900 shadow-lg flex items-center justify-center hover:scale-110 transition"
                  >
                    <Plus className="w-5 h-5" />
                  </button>
                </motion.div>

                {/* Quick Local AI Status Pill */}
                <button
                  onClick={() => setActiveTab('models')}
                  className="w-full mt-4 p-4 rounded-[22px] bg-white/75 hover:bg-white border border-white flex items-center justify-between transition shadow-sm"
                >
                  <div className="flex items-center gap-3 text-left">
                    <div className="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                      <Cpu className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-xs font-bold text-stone-900">4 Hugging Face Models</div>
                      <div className="text-[11px] text-stone-500">
                        {modelStatus?.device?.profile === 'lite'
                          ? 'MiniLM-L6 · RoBERTa INT8 · SmolLM2'
                          : 'DistilBART · RoBERTa · BGE · Qwen2.5'}
                      </div>
                    </div>
                  </div>
                  <ArrowUpRight className="w-4 h-4 text-stone-400" />
                </button>
              </div>

              {/* CENTER COLUMN — Floating Animated Ticket Cards (signature Lisso stacked feed!) */}
              <div className="lg:col-span-5 space-y-5">
                {/* Active AI Inference Banner */}
                <AnimatePresence>
                  {submitting && (
                    <motion.div
                      initial={{ opacity: 0, scale: 0.96, y: -8 }}
                      animate={{ opacity: 1, scale: 1, y: 0 }}
                      exit={{ opacity: 0, scale: 0.96 }}
                      className="rounded-[24px] bg-stone-900 text-white p-5 shadow-xl"
                    >
                      <div className="flex items-center justify-between mb-2">
                        <span className="inline-flex items-center gap-2 text-xs font-bold text-amber-300">
                          <Sparkles className="w-4 h-4 animate-spin" />
                          4 Local Hugging Face Models Thinking...
                        </span>
                        <span className="text-[11px] text-stone-400">LangGraph Live</span>
                      </div>
                      <p className="text-sm font-medium text-stone-100 truncate">{processingLabel}</p>
                      <div className="mt-3 grid grid-cols-4 gap-1.5 text-[10px] text-stone-300">
                        <span className="px-2 py-1 rounded-lg bg-white/10 text-center">DistilBART</span>
                        <span className="px-2 py-1 rounded-lg bg-white/10 text-center">RoBERTa Emo</span>
                        <span className="px-2 py-1 rounded-lg bg-white/10 text-center">BGE-Small</span>
                        <span className="px-2 py-1 rounded-lg bg-white/10 text-center">Qwen2.5 LLM</span>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>

                {filteredTickets.length === 0 && !submitting ? (
                  <motion.div
                    initial={{ opacity: 0, y: 12 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="floating-card rounded-[28px] p-8 text-center"
                  >
                    <div className="w-14 h-14 mx-auto rounded-2xl bg-amber-100 text-amber-700 flex items-center justify-center mb-4">
                      <Sparkles className="w-7 h-7" />
                    </div>
                    <h3 className="text-lg font-bold text-stone-900">Your AI Command Center is Ready</h3>
                    <p className="text-sm text-stone-500 mt-2 max-w-sm mx-auto leading-relaxed">
                      Click any <strong>Quick Ticket</strong> on the right, speak into the microphone, or create a ticket to
                      watch 4 real local Hugging Face AI models classify, understand emotion, retrieve runbooks, and route it live.
                    </p>
                    <button
                      onClick={() => runTicketThroughAI(QUICK_TICKET_PRESETS[1], QUICK_TICKET_PRESETS[1].label)}
                      className="mt-5 inline-flex items-center gap-2 px-6 py-3 rounded-full bg-stone-900 hover:bg-stone-800 text-white text-sm font-semibold shadow-md transition"
                    >
                      <Sparkles className="w-4 h-4 text-amber-300" />
                      Try Live AI Triage Now
                    </button>
                  </motion.div>
                ) : (
                  filteredTickets.map((ticket, idx) => {
                    const prio = getPriorityPill(ticket.priority)
                    const isFeatured = idx === 1 && filteredTickets.length >= 2
                    return (
                      <motion.div
                        key={ticket.id}
                        layout
                        initial={{ opacity: 0, y: 20, scale: 0.98 }}
                        animate={{
                          opacity: 1,
                          y: 0,
                          scale: 1,
                          rotate: isFeatured ? -1.1 : 0,
                        }}
                        whileHover={{
                          y: -5,
                          rotate: 0,
                          scale: 1.01,
                          transition: { type: 'spring', stiffness: 360, damping: 24 },
                        }}
                        onClick={() => setSelectedTicket(ticket)}
                        className="floating-card rounded-[26px] p-6 cursor-pointer transition-shadow"
                      >
                        {/* Top Card Row: Icon + Subject + Colorful Status Pills */}
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex items-center gap-2.5 min-w-0">
                            <div className="w-8 h-8 rounded-xl bg-stone-100 flex items-center justify-center shrink-0">
                              {getCategoryIcon(ticket.category)}
                            </div>
                            <h3 className="text-[16px] font-bold text-stone-900 truncate">{ticket.subject}</h3>
                          </div>
                          <div className="flex items-center gap-1.5 shrink-0">
                            <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${prio.cls}`}>
                              {prio.text}
                            </span>
                            {ticket.status === 'AUTO_RESOLVED' ? (
                              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-500 text-white">
                                Auto-Solved
                              </span>
                            ) : ticket.status === 'PENDING_HITL' ? (
                              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-200 text-amber-950">
                                Review
                              </span>
                            ) : (
                              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-stone-100 text-stone-700">
                                Routed
                              </span>
                            )}
                          </div>
                        </div>

                        {/* Plain-English 1-liner so any user immediately gets it */}
                        {ticket.plain_english_summary && (
                          <p className="mt-3 text-xs text-stone-600 leading-relaxed line-clamp-2">
                            {ticket.plain_english_summary}
                          </p>
                        )}

                        {/* 3-Column Metadata Strip (exact Lisso card layout: When / Team / Reminder -> Customer / Queue / SLA) */}
                        <div className="mt-4 grid grid-cols-3 gap-3 py-3 border-y border-stone-100">
                          <div>
                            <div className="text-[11px] text-stone-400 font-medium">Customer</div>
                            <div className="text-xs font-semibold text-stone-800 mt-0.5 truncate">
                              {ticket.customer_name}
                            </div>
                            <div className="text-[10px] text-stone-400">{ticket.customer_tier}</div>
                          </div>
                          <div>
                            <div className="text-[11px] text-stone-400 font-medium">AI Queue</div>
                            <div className="text-xs font-semibold text-stone-800 mt-0.5 truncate">
                              {ticket.assigned_queue}
                            </div>
                            <div className="text-[10px] text-indigo-600 font-medium">
                              {Math.round(ticket.confidence * 100)}% conf · {ticket.sentiment}
                            </div>
                          </div>
                          <div>
                            <div className="text-[11px] text-stone-400 font-medium">SLA Target</div>
                            <div className="text-xs font-semibold text-stone-800 mt-0.5 flex items-center gap-1">
                              <Clock className="w-3 h-3 text-stone-400" />
                              {formatSla(ticket.sla_deadline, ticket.status)}
                            </div>
                            <div className="text-[10px] text-stone-400">{ticket.processing_time_ms} ms</div>
                          </div>
                        </div>

                        {/* Bottom Action Row: Specialist Avatar + Sleek Black Pill CTA */}
                        <div className="mt-4 flex items-center justify-between gap-3">
                          <div className="flex items-center gap-2 min-w-0">
                            <div className="w-7 h-7 rounded-full bg-indigo-100 text-indigo-800 flex items-center justify-center text-[10px] font-bold shrink-0">
                              {(ticket.assigned_agent_name || 'AI')
                                .split(' ')
                                .map((w) => w[0])
                                .join('')
                                .slice(0, 2)}
                            </div>
                            <span className="text-xs text-stone-500 truncate">
                              {ticket.assigned_agent_name || 'CloudPulse AI'}
                            </span>
                          </div>

                          <button
                            onClick={(e) => {
                              e.stopPropagation()
                              setSelectedTicket(ticket)
                            }}
                            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-semibold transition ${
                              ticket.status === 'PENDING_HITL' || ticket.priority === 'P0'
                                ? 'bg-stone-900 hover:bg-stone-800 text-white shadow-sm'
                                : 'bg-stone-100 hover:bg-stone-200 text-stone-800'
                            }`}
                          >
                            <Sparkles className="w-3.5 h-3.5 text-amber-400" />
                            {ticket.status === 'PENDING_HITL' ? 'Review AI Decision' : 'Inspect AI Brain'}
                          </button>
                        </div>
                      </motion.div>
                    )
                  })
                )}
              </div>

              {/* RIGHT COLUMN — Quick Requests + Voice/Instant AI Waveform Card (exact Lisso right sidebar!) */}
              <div className="lg:col-span-4 space-y-6">
                {/* Quick Requests Card */}
                <div className="rounded-[26px] bg-white/60 backdrop-blur-md border border-white/80 p-5 shadow-sm">
                  <div className="flex items-center justify-between mb-4">
                    <div className="flex items-center gap-2">
                      <span className="w-6 h-6 rounded-full bg-amber-100 text-amber-600 flex items-center justify-center text-xs">
                        ✦
                      </span>
                      <h2 className="text-base font-bold text-stone-900">Quick test tickets</h2>
                    </div>
                    <button
                      onClick={() => setNewModalOpen(true)}
                      className="text-xs font-semibold text-stone-600 hover:text-stone-900 flex items-center gap-1 transition"
                    >
                      <Plus className="w-3.5 h-3.5" /> New Ticket
                    </button>
                  </div>

                  <div className="divide-y divide-stone-200/60">
                    {QUICK_TICKET_PRESETS.map((preset) => (
                      <motion.button
                        key={preset.id}
                        whileHover={{ x: 4 }}
                        disabled={submitting}
                        onClick={() => runTicketThroughAI(preset, preset.label)}
                        className="w-full py-3.5 flex items-center justify-between gap-3 text-left group disabled:opacity-50"
                      >
                        <span className="text-[13px] font-medium text-stone-700 group-hover:text-stone-950 leading-snug">
                          {preset.label}
                        </span>
                        <span className="w-6 h-6 rounded-full bg-white group-hover:bg-stone-900 group-hover:text-white text-stone-600 flex items-center justify-center shadow-sm transition shrink-0">
                          <ChevronRight className="w-3.5 h-3.5" />
                        </span>
                      </motion.button>
                    ))}
                  </div>
                </div>

                {/* "Say something to Lisso!" Voice & Instant AI Ticket Card */}
                <div className="relative floating-card rounded-[28px] p-6 pb-8">
                  <span className="inline-block px-3 py-1 rounded-full bg-indigo-500 text-white text-[11px] font-semibold shadow-sm mb-4">
                    {listening ? 'Listening...' : submitting ? 'AI Thinking...' : 'Voice & Instant AI'}
                  </span>

                  <div className="flex items-center justify-between gap-3 mb-4">
                    <div className="text-xl font-semibold text-stone-900 leading-tight">
                      Say something
                      <br />
                      to Lisso AI!
                    </div>
                    <WaveformVisualizer active={submitting} listening={listening} />
                  </div>

                  <form onSubmit={handleQuickBoxSubmit} className="space-y-2.5">
                    <div className="flex items-center gap-2 rounded-2xl bg-stone-100/80 border border-stone-200/60 px-3 py-2">
                      <input
                        value={quickInput}
                        onChange={(e) => setQuickInput(e.target.value)}
                        placeholder="Type or speak any customer issue..."
                        className="flex-1 bg-transparent text-xs text-stone-800 placeholder:text-stone-400 focus:outline-none"
                      />
                      <button
                        type="submit"
                        disabled={submitting || quickInput.trim().length < 5}
                        className="p-2 rounded-xl bg-stone-900 hover:bg-stone-800 text-white disabled:opacity-40 transition"
                        title="Send to 4 Local AI Models"
                      >
                        <Send className="w-3.5 h-3.5 text-amber-300" />
                      </button>
                    </div>
                  </form>

                  {/* Floating Bottom Microphone Button (signature Lisso touch!) */}
                  <button
                    type="button"
                    onClick={toggleVoiceCapture}
                    title={listening ? 'Stop voice capture' : 'Speak a support ticket'}
                    className={`absolute -bottom-5 left-1/2 -translate-x-1/2 w-11 h-11 rounded-full shadow-lg flex items-center justify-center transition hover:scale-110 ${
                      listening ? 'bg-rose-500 text-white animate-pulse' : 'bg-white text-stone-900'
                    }`}
                  >
                    {listening ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
                  </button>
                </div>

                {/* Refresh / Sync subtle footer */}
                <div className="pt-3 flex items-center justify-between px-2 text-xs text-stone-500">
                  <span className="flex items-center gap-1.5">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                    PII &amp; Prompt-Injection Guardrails Active
                  </span>
                  <button
                    onClick={refreshAll}
                    className="inline-flex items-center gap-1 hover:text-stone-900 font-medium transition"
                  >
                    <RefreshCw className="w-3 h-3" /> Sync
                  </button>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>

      {/* Slide-Over AI Brain Inspector & HITL Review Drawer */}
      <TicketDrawer
        ticket={selectedTicket}
        onClose={() => setSelectedTicket(null)}
        onUpdated={(updated) => {
          setSelectedTicket(updated)
          refreshAll()
        }}
      />

      {/* New Ticket Modal */}
      <NewTicketModal
        open={newModalOpen}
        onClose={() => setNewModalOpen(false)}
        customers={customers}
        loading={submitting}
        onSubmit={(payload) => runTicketThroughAI(payload)}
      />
    </div>
  )
}
