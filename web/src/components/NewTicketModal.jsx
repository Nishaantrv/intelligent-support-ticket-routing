import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { X, Sparkles, Loader2, Send } from 'lucide-react'

export default function NewTicketModal({ open, onClose, customers, onSubmit, loading }) {
  const [customerEmail, setCustomerEmail] = useState(
    customers?.[0]?.email || 'elena.vance@apexfintech.com'
  )
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [channel, setChannel] = useState('web_form')

  if (!open) return null

  async function handleForm(e) {
    e.preventDefault()
    if (subject.trim().length < 3 || body.trim().length < 5) return
    await onSubmit({
      customer_email: customerEmail,
      subject: subject.trim(),
      body: body.trim(),
      channel,
    })
    setSubject('')
    setBody('')
    onClose()
  }

  return (
    <AnimatePresence>
      <motion.div
        className="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/30 backdrop-blur-sm p-4"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={onClose}
      >
        <motion.div
          className="w-full max-w-lg rounded-[28px] bg-[#FAF7F3] p-6 shadow-2xl border border-white"
          initial={{ scale: 0.94, opacity: 0, y: 16 }}
          animate={{ scale: 1, opacity: 1, y: 0 }}
          exit={{ scale: 0.95, opacity: 0, y: 12 }}
          transition={{ type: 'spring', stiffness: 360, damping: 28 }}
          onClick={(e) => e.stopPropagation()}
        >
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <span className="w-8 h-8 rounded-full bg-stone-900 text-amber-300 flex items-center justify-center">
                <Sparkles className="w-4 h-4" />
              </span>
              <div>
                <h3 className="text-base font-bold text-stone-900">Create Support Ticket</h3>
                <p className="text-xs text-stone-500">Analyzed live by 4 local Hugging Face AI models</p>
              </div>
            </div>
            <button onClick={onClose} className="p-2 rounded-full bg-white hover:bg-stone-100 text-stone-500">
              <X className="w-4 h-4" />
            </button>
          </div>

          <form onSubmit={handleForm} className="space-y-3.5">
            <div className="grid grid-cols-3 gap-3">
              <div className="col-span-2">
                <label className="text-xs font-semibold text-stone-600 block mb-1">Customer</label>
                <select
                  value={customerEmail}
                  onChange={(e) => setCustomerEmail(e.target.value)}
                  className="w-full rounded-2xl bg-white border border-stone-200 px-3 py-2.5 text-sm text-stone-800"
                >
                  {(customers || []).map((c) => (
                    <option key={c.id} value={c.email}>
                      {c.name} — {c.company} ({c.tier})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold text-stone-600 block mb-1">Channel</label>
                <select
                  value={channel}
                  onChange={(e) => setChannel(e.target.value)}
                  className="w-full rounded-2xl bg-white border border-stone-200 px-3 py-2.5 text-sm text-stone-800"
                >
                  <option value="web_form">Web Form</option>
                  <option value="email">Email</option>
                  <option value="chat">Live Chat</option>
                  <option value="api">API</option>
                </select>
              </div>
            </div>

            <div>
              <label className="text-xs font-semibold text-stone-600 block mb-1">Subject</label>
              <input
                required
                minLength={3}
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="e.g., Double charged on invoice or 502 API outage..."
                className="w-full rounded-2xl bg-white border border-stone-200 px-4 py-2.5 text-sm text-stone-800 focus:outline-none focus:ring-2 focus:ring-stone-900"
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-stone-600 block mb-1">Message</label>
              <textarea
                required
                minLength={5}
                rows={4}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder="Describe the customer's issue in natural language..."
                className="w-full rounded-2xl bg-white border border-stone-200 px-4 py-2.5 text-sm text-stone-800 focus:outline-none focus:ring-2 focus:ring-stone-900"
              />
            </div>

            <div className="pt-2 flex justify-end gap-2">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2.5 rounded-full text-sm font-medium text-stone-600 hover:bg-stone-200/60 transition"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={loading}
                className="inline-flex items-center gap-2 px-6 py-2.5 rounded-full bg-stone-900 hover:bg-stone-800 text-white text-sm font-semibold transition disabled:opacity-60"
              >
                {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4 text-amber-300" />}
                {loading ? 'Running 4 AI Models...' : 'Triage with AI'}
              </button>
            </div>
          </form>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  )
}
