import { useEffect, useMemo, useRef, useState } from 'react'
import axios from 'axios'
import { AnimatePresence, animate, motion } from 'framer-motion'
import {
  BrainCircuit,
  ClipboardPaste,
  Clock3,
  DatabaseZap,
  Link2,
  Mic,
  Send,
  ShieldCheck,
  Sparkles,
  Wand2,
} from 'lucide-react'

const API_URL = 'http://127.0.0.1:8000'

const HERO_LINES = [
  "Know What's True. Instantly.",
  'Signal over noise in seconds.',
  'Fact-checking that feels alive.',
]

const SUGGESTED_PROMPTS = [
  'India is the smallest country in the world',
  'Paris is the capital of France',
  'The moon emits its own light',
  'Vaccines cause autism',
]

const STREAM_STEPS = [
  { id: 'search', label: 'Searching sources...', emoji: '🔍' },
  { id: 'experts', label: 'Consulting experts...', emoji: '🧠' },
  { id: 'confidence', label: 'Calculating confidence...', emoji: '📊' },
]

function TypingHeadline({ lines }) {
  const [text, setText] = useState('')

  useEffect(() => {
    let timeoutId
    let lineIndex = 0
    let charIndex = 0
    let deleting = false

    const tick = () => {
      const currentLine = lines[lineIndex]

      if (!deleting) {
        charIndex += 1
        setText(currentLine.slice(0, charIndex))

        if (charIndex === currentLine.length) {
          deleting = true
          timeoutId = setTimeout(tick, 1300)
          return
        }
      } else {
        charIndex -= 1
        setText(currentLine.slice(0, charIndex))

        if (charIndex === 0) {
          deleting = false
          lineIndex = (lineIndex + 1) % lines.length
        }
      }

      timeoutId = setTimeout(tick, deleting ? 30 : 56)
    }

    tick()
    return () => clearTimeout(timeoutId)
  }, [lines])

  return (
    <h1 className="text-balance text-5xl font-black leading-[0.9] tracking-[-0.03em] text-[color:var(--text-main)] sm:text-6xl lg:text-7xl">
      {text}
      <span className="typing-caret">|</span>
    </h1>
  )
}

function App() {
  const [activeTab, setActiveTab] = useState('verify')
  const [claim, setClaim] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [history, setHistory] = useState([])
  const [savedClaims, setSavedClaims] = useState([])
  const [isVerifying, setIsVerifying] = useState(false)
  const [stageIndex, setStageIndex] = useState(-1)
  const [displayConfidence, setDisplayConfidence] = useState(0)
  const [visibleEvidence, setVisibleEvidence] = useState(0)
  const [visibleExperts, setVisibleExperts] = useState(0)
  const [showEli5, setShowEli5] = useState(false)
  const [isListening, setIsListening] = useState(false)
  const [speechSupported, setSpeechSupported] = useState(false)
  const [pulse, setPulse] = useState({ experts: 0, sources: 0, latency: 0, confidence: 0 })
  const recognitionRef = useRef(null)

  const navItems = [
    { id: 'verify', label: 'Verify' },
    { id: 'dashboard', label: 'Dashboard' },
    { id: 'history', label: 'History' },
    { id: 'saved', label: 'Saved' },
  ]

  const verdict = result?.verdict || 'INSUFFICIENT_EVIDENCE'
  const hasFallbackOnlyEvidence =
    !!result?.evidence?.length &&
    result.evidence.every((item) => item.source === 'Fallback' || item.source === 'Error')

  const verdictMeta = useMemo(() => {
    if (verdict === 'TRUE') {
      return { label: 'TRUE', tone: 'verdict-true' }
    }

    if (verdict === 'FALSE') {
      return { label: 'FALSE', tone: 'verdict-false' }
    }

    if (verdict === 'PARTIALLY_TRUE') {
      return { label: 'MISLEADING', tone: 'verdict-misleading' }
    }

    return { label: 'INSUFFICIENT EVIDENCE', tone: 'verdict-neutral' }
  }, [verdict])

  const expertRows = useMemo(() => {
    if (!result?.expert_weights) return []

    return Object.entries(result.expert_weights)
      .filter(([, weight]) => weight > 0)
      .sort((a, b) => b[1] - a[1])
      .map(([name, weight]) => ({
        name: name.replace(/_/g, ' '),
        value: Math.round(weight * 100),
      }))
  }, [result])

  const dashboardStats = useMemo(() => {
    const total = history.length
    const trueCount = history.filter((item) => item.verdict === 'TRUE').length
    const falseCount = history.filter((item) => item.verdict === 'FALSE').length
    const avgConfidence = total
      ? Math.round(history.reduce((sum, item) => sum + (item.confidence || 0), 0) / total)
      : 0
    const avgLatency = total
      ? Math.round(history.reduce((sum, item) => sum + (item.latencyMs || 0), 0) / total)
      : 0

    return { total, trueCount, falseCount, avgConfidence, avgLatency }
  }, [history])

  const eli5Explanation = useMemo(() => {
    if (!result) return ''

    const quickEvidence = (result.evidence || [])
      .slice(0, 2)
      .map((item) => item.title)
      .join('; ')

    return `Think of this like checking homework with multiple smart friends. WiseCheck looked at trusted sources, asked different expert agents, and compared their answers. Final call: ${verdictMeta.label}. Confidence: ${result.confidence}%. Key evidence: ${quickEvidence || 'Limited evidence found.'}`
  }, [result, verdictMeta])

  useEffect(() => {
    if (!result) {
      setDisplayConfidence(0)
      setVisibleEvidence(0)
      setVisibleExperts(0)
      return
    }

    const confidenceAnimation = animate(0, result.confidence || 0, {
      duration: 1.2,
      ease: 'easeOut',
      onUpdate: (value) => setDisplayConfidence(Math.round(value)),
    })

    const evidenceCap = Math.min((result.evidence || []).length, 5)
    const expertsCap = Math.min(expertRows.length, 6)

    let evidenceTimer = null
    let expertsTimer = null

    if (evidenceCap > 0) {
      evidenceTimer = setInterval(() => {
        setVisibleEvidence((current) => {
          if (current >= evidenceCap) {
            clearInterval(evidenceTimer)
            return current
          }
          return current + 1
        })
      }, 170)
    }

    if (expertsCap > 0) {
      expertsTimer = setInterval(() => {
        setVisibleExperts((current) => {
          if (current >= expertsCap) {
            clearInterval(expertsTimer)
            return current
          }
          return current + 1
        })
      }, 200)
    }

    return () => {
      confidenceAnimation.stop()
      if (evidenceTimer) clearInterval(evidenceTimer)
      if (expertsTimer) clearInterval(expertsTimer)
    }
  }, [result, expertRows])

  useEffect(() => {
    const SpeechRecognitionClass = window.SpeechRecognition || window.webkitSpeechRecognition

    if (!SpeechRecognitionClass) {
      setSpeechSupported(false)
      return undefined
    }

    setSpeechSupported(true)

    const recognition = new SpeechRecognitionClass()
    recognition.lang = 'en-US'
    recognition.continuous = false
    recognition.interimResults = true
    recognition.maxAlternatives = 1

    recognition.onstart = () => {
      setIsListening(true)
      setError('')
    }

    recognition.onresult = (event) => {
      const transcript = Array.from(event.results)
        .map((resultItem) => resultItem[0]?.transcript || '')
        .join(' ')
        .trim()

      if (transcript) {
        setClaim(transcript)
      }
    }

    recognition.onerror = (event) => {
      if (event.error === 'not-allowed') {
        setError('Microphone permission denied. Allow mic access and try again.')
      } else if (event.error === 'audio-capture') {
        setError('No microphone detected. Connect a mic and try again.')
      } else if (event.error === 'no-speech') {
        setError('No speech detected. Try speaking again.')
      } else {
        setError('Voice input failed. Please try again.')
      }
      setIsListening(false)
    }

    recognition.onend = () => {
      setIsListening(false)
    }

    recognitionRef.current = recognition

    return () => {
      try {
        recognition.stop()
      } catch {
        // no-op: recognition may already be stopped
      }
      recognitionRef.current = null
    }
  }, [])

  const runVerification = async (event) => {
    event.preventDefault()
    if (!claim.trim()) return

    setError('')
    setResult(null)
    setShowEli5(false)
    setIsVerifying(true)
    setStageIndex(0)
    setPulse({ experts: 1, sources: 3, latency: 0, confidence: 0 })

    let step = 0
    const startedAt = performance.now()

    const stageTimer = setInterval(() => {
      step = (step + 1) % STREAM_STEPS.length
      setStageIndex(step)
    }, 980)

    const pulseTimer = setInterval(() => {
      setPulse((current) => ({
        experts: Math.min(7, current.experts + (Math.random() > 0.55 ? 1 : 0)),
        sources: current.sources + (Math.random() > 0.2 ? 1 : 0),
        latency: current.latency + 56,
        confidence: Math.min(94, current.confidence + (Math.random() > 0.35 ? 3 : 1)),
      }))
    }, 220)

    try {
      const response = await axios.post(`${API_URL}/check`, { claim })
      const latencyMs = Math.max(1, Math.round(performance.now() - startedAt))
      const finalConfidence = Number(response.data?.confidence ?? 0)

      const payload = {
        ...response.data,
        confidence: finalConfidence,
        inputClaim: claim,
        interpretedClaim: response.data?.claim,
        createdAt: new Date().toISOString(),
        latencyMs,
      }

      setResult(payload)
      setHistory((prev) => [payload, ...prev].slice(0, 60))
      setPulse({
        experts: (response.data?.routed_experts || []).length || pulse.experts,
        sources: (response.data?.evidence || []).length || pulse.sources,
        latency: latencyMs,
        confidence: finalConfidence,
      })
      setStageIndex(STREAM_STEPS.length - 1)
    } catch (requestError) {
      setError(requestError.response?.data?.detail || 'Verification failed. Ensure backend is running at http://127.0.0.1:8000')
    } finally {
      clearInterval(stageTimer)
      clearInterval(pulseTimer)
      setIsVerifying(false)
    }
  }

  const saveCurrentClaim = () => {
    if (!result) return

    setSavedClaims((prev) => {
      if (prev.some((item) => item.claim === result.claim)) return prev
      return [{ ...result, savedAt: new Date().toISOString() }, ...prev]
    })
  }

  const handleVoiceInput = () => {
    if (!speechSupported) {
      setError('Voice input is not supported in this browser.')
      return
    }

    const recognition = recognitionRef.current
    if (!recognition) {
      setError('Voice engine failed to initialize. Refresh and try again.')
      return
    }

    if (isListening) {
      recognition.stop()
      return
    }

    setError('')
    try {
      recognition.start()
    } catch (startError) {
      if (startError?.name !== 'InvalidStateError') {
        setError('Could not start voice input. Please try again.')
      }
    }
  }

  const pasteFromClipboard = async () => {
    try {
      const text = await navigator.clipboard.readText()
      if (text) setClaim(text)
    } catch {
      setError('Clipboard access was blocked by the browser.')
    }
  }

  const urlMode = /^https?:\/\//i.test(claim.trim())

  const renderVerificationView = () => (
    <div className="space-y-6">
      <section className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <motion.div
          className="glass-panel p-6 md:p-8"
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
        >
          <p className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs uppercase tracking-[0.12em] text-[color:var(--accent)]">
            <Sparkles className="h-3.5 w-3.5" />
            AI Fact Verification Engine
          </p>
          <TypingHeadline lines={HERO_LINES} />
          <p className="mt-5 max-w-2xl text-sm text-[color:var(--text-secondary)] md:text-base">
            WiseCheck cross-checks claims with multi-source retrieval, expert routing, and confidence reasoning so users can act fast with trust.
          </p>
        </motion.div>

        <motion.aside
          className="glass-panel p-6"
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, delay: 0.08 }}
        >
          <p className="mb-4 flex items-center gap-2 text-xs uppercase tracking-[0.12em] text-[color:var(--accent)]">
            <ShieldCheck className="h-3.5 w-3.5" />
            System Pulse
          </p>
          <div className="grid grid-cols-2 gap-3">
            <div className="pulse-tile">
              <p>Experts Active</p>
              <strong>{pulse.experts}</strong>
            </div>
            <div className="pulse-tile">
              <p>Sources Analyzed</p>
              <strong>{pulse.sources}</strong>
            </div>
            <div className="pulse-tile">
              <p>Latency</p>
              <strong>{pulse.latency}ms</strong>
            </div>
            <div className="pulse-tile">
              <p>Confidence</p>
              <strong>{isVerifying ? `${pulse.confidence}%` : `${displayConfidence}%`}</strong>
            </div>
          </div>
        </motion.aside>
      </section>

      <motion.section
        className="glass-panel p-5 md:p-6"
        initial={{ opacity: 0, y: 22 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.55, delay: 0.12 }}
      >
        <form onSubmit={runVerification} className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-xl font-semibold text-[color:var(--text-main)]">AI Command Input</h2>
              <p className="text-sm text-[color:var(--text-secondary)]">Type a claim, paste a link, or ask anything...</p>
            </div>
            <div className="flex items-center gap-2">
              {urlMode && <span className="status-pill border-[color:var(--primary)]/40 bg-[color:var(--primary)]/15 text-[color:var(--accent)]">URL Mode</span>}
              <span className="status-pill">Live Feedback</span>
            </div>
          </div>

          <div className="command-shell">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <motion.button
                type="button"
                className={`icon-btn ${isListening ? 'icon-btn-live' : ''}`}
                whileHover={{ scale: 1.06 }}
                whileTap={{ scale: 0.94 }}
                onClick={handleVoiceInput}
                disabled={!speechSupported}
                title={speechSupported ? 'Use voice input' : 'Speech recognition is unavailable in this browser'}
              >
                <Mic className="h-4 w-4" />
                {isListening ? 'Listening...' : speechSupported ? 'Voice' : 'Voice Unavailable'}
              </motion.button>
              <motion.button type="button" className="icon-btn" whileHover={{ scale: 1.06 }} whileTap={{ scale: 0.94 }}>
                <Link2 className="h-4 w-4" />
                Verify URL
              </motion.button>
              <motion.button type="button" className="icon-btn" whileHover={{ scale: 1.06 }} whileTap={{ scale: 0.94 }} onClick={pasteFromClipboard}>
                <ClipboardPaste className="h-4 w-4" />
                Paste
              </motion.button>
              <motion.button type="button" className="icon-btn" whileHover={{ scale: 1.06 }} whileTap={{ scale: 0.94 }}>
                <Wand2 className="h-4 w-4" />
                Suggestions
              </motion.button>
            </div>

            <textarea
              value={claim}
              onChange={(event) => setClaim(event.target.value)}
              placeholder="Type a claim, paste a link, or ask anything..."
              rows={3}
              className="command-input"
              disabled={isVerifying}
            />

            <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap gap-2">
                {SUGGESTED_PROMPTS.map((prompt) => (
                  <motion.button
                    key={prompt}
                    type="button"
                    className="prompt-chip"
                    whileHover={{ y: -2 }}
                    whileTap={{ scale: 0.97 }}
                    onClick={() => setClaim(prompt)}
                  >
                    {prompt}
                  </motion.button>
                ))}
              </div>

              <motion.button
                type="submit"
                className="neon-btn"
                whileHover={{ scale: 1.03, boxShadow: '0 0 36px rgba(0,255,148,0.35)' }}
                whileTap={{ scale: 0.97 }}
                disabled={isVerifying || !claim.trim()}
              >
                <Send className="h-4 w-4" />
                {isVerifying ? 'Verifying...' : 'Verify Now'}
              </motion.button>
            </div>
          </div>
        </form>

        {error && (
          <motion.div
            className="mt-4 rounded-xl border border-red-400/30 bg-red-500/10 px-4 py-3 text-sm text-red-200"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
          >
            {error}
          </motion.div>
        )}
      </motion.section>

      <motion.section
        className="glass-panel p-5 md:p-6"
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.55, delay: 0.16 }}
      >
        <h3 className="mb-4 text-lg font-semibold text-[color:var(--text-main)]">Real-Time Verification</h3>
        <div className="grid gap-3 md:grid-cols-3">
          {STREAM_STEPS.map((step, index) => {
            const isActive = isVerifying && stageIndex === index
            const isDone = !isVerifying && result

            return (
              <motion.div
                key={step.id}
                className={`stream-step ${isActive ? 'stream-step-active' : ''} ${isDone ? 'stream-step-done' : ''}`}
                animate={isActive ? { scale: [1, 1.02, 1] } : { scale: 1 }}
                transition={{ duration: 1.1, repeat: isActive ? Infinity : 0 }}
              >
                <p className="text-xl">{step.emoji}</p>
                <p className="text-sm font-medium text-[color:var(--text-main)]">{step.label}</p>
              </motion.div>
            )
          })}
        </div>
      </motion.section>

      <AnimatePresence mode="wait">
        {isVerifying ? (
          <motion.section
            key="loading"
            className="grid gap-4 md:grid-cols-3"
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
          >
            <div className="skeleton-card" />
            <div className="skeleton-card" />
            <div className="skeleton-card" />
          </motion.section>
        ) : result ? (
          <motion.section
            key="result"
            className="space-y-5"
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
          >
            <div className="grid gap-5 lg:grid-cols-[0.95fr_1.05fr]">
              <article className="glass-panel p-6">
                <p className="text-xs uppercase tracking-[0.14em] text-[color:var(--accent)]">Verdict</p>
                <div className="mt-3 flex items-center gap-3">
                  <span className={`result-tag ${verdictMeta.tone}`}>{verdictMeta.label}</span>
                </div>
                <p className="mt-3 text-xs text-[color:var(--text-secondary)]">Checked claim: {result.inputClaim || result.claim}</p>
                {result.inputClaim && result.interpretedClaim && result.inputClaim !== result.interpretedClaim && (
                  <p className="mt-1 text-xs text-[color:var(--text-secondary)]">Interpreted as: {result.interpretedClaim}</p>
                )}
                <div className="mt-5">
                  <p className="text-sm text-[color:var(--text-secondary)]">Confidence Score</p>
                  <p className="text-5xl font-black leading-[0.9] text-[color:var(--text-main)]">{displayConfidence}%</p>
                </div>
                <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/10">
                  <motion.div
                    className="h-full rounded-full bg-gradient-to-r from-[color:var(--primary)] to-[color:var(--accent)]"
                    initial={{ width: 0 }}
                    animate={{ width: `${displayConfidence}%` }}
                    transition={{ duration: 0.9, ease: 'easeOut' }}
                  />
                </div>

                <div className="mt-5 flex flex-wrap gap-2">
                  <button type="button" className="icon-btn" onClick={saveCurrentClaim}>
                    Save Claim
                  </button>
                  <button type="button" className="icon-btn" onClick={() => setShowEli5((prev) => !prev)}>
                    Explain Like I'm 5
                  </button>
                </div>

                {hasFallbackOnlyEvidence && (
                  <div className="mt-4 rounded-xl border border-amber-300/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-100">
                    No reliable sources were retrieved for this wording. Try correcting typos or rephrasing for a stronger verdict.
                  </div>
                )}
              </article>

              <article className="glass-panel p-6">
                <h4 className="mb-4 text-lg font-semibold text-[color:var(--text-main)]">Expert Breakdown</h4>
                <div className="space-y-3">
                  {expertRows.slice(0, visibleExperts).map((item) => (
                    <motion.div
                      key={item.name}
                      initial={{ opacity: 0, x: -8 }}
                      animate={{ opacity: 1, x: 0 }}
                      className="rounded-xl border border-white/10 bg-white/5 p-3"
                    >
                      <div className="mb-2 flex items-center justify-between text-sm text-[color:var(--accent)]">
                        <span className="capitalize">{item.name}</span>
                        <span>{item.value}%</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-white/10">
                        <motion.div
                          className="h-full rounded-full bg-gradient-to-r from-[color:var(--primary)] to-[color:var(--accent)]"
                          initial={{ width: 0 }}
                          animate={{ width: `${item.value}%` }}
                          transition={{ duration: 0.6 }}
                        />
                      </div>
                    </motion.div>
                  ))}
                </div>
              </article>
            </div>

            <div className="grid gap-5 lg:grid-cols-[1.1fr_0.9fr]">
              <article className="glass-panel p-6">
                <h4 className="mb-4 text-lg font-semibold text-[color:var(--text-main)]">Evidence Sources</h4>
                <div className="space-y-3">
                  {(result.evidence || []).slice(0, visibleEvidence).map((item, index) => (
                    <motion.a
                      key={`${item.url}-${index}`}
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="source-card"
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                    >
                      <div className="mb-1 flex items-center justify-between gap-2">
                        <span className="text-xs uppercase tracking-[0.12em] text-[color:var(--accent)]">{item.source}</span>
                        <Link2 className="h-3.5 w-3.5 text-[color:var(--accent)]" />
                      </div>
                      <p className="text-sm font-semibold text-[color:var(--text-main)]">{item.title}</p>
                      <p className="mt-1 text-xs text-[color:var(--text-secondary)]">{item.snippet}</p>
                    </motion.a>
                  ))}
                </div>
              </article>

              <article className="glass-panel p-6">
                <h4 className="mb-4 text-lg font-semibold text-[color:var(--text-main)]">System Summary</h4>
                <div className="space-y-3 text-sm text-[color:var(--text-secondary)]">
                  <div className="summary-row">
                    <span className="inline-flex items-center gap-2"><BrainCircuit className="h-4 w-4" />Experts engaged</span>
                    <strong>{pulse.experts}</strong>
                  </div>
                  <div className="summary-row">
                    <span className="inline-flex items-center gap-2"><DatabaseZap className="h-4 w-4" />Sources analyzed</span>
                    <strong>{pulse.sources}</strong>
                  </div>
                  <div className="summary-row">
                    <span className="inline-flex items-center gap-2"><Clock3 className="h-4 w-4" />Latency</span>
                    <strong>{pulse.latency}ms</strong>
                  </div>
                </div>

                {result.debate && (
                  <div className="mt-5 space-y-2 rounded-xl border border-white/10 bg-white/5 p-3 text-sm text-[color:var(--accent)]">
                    <p className="font-semibold text-[color:var(--text-main)]">Debate Snapshot</p>
                    <p><strong>Pro:</strong> {result.debate.pro_expert} - {result.debate.pro_verdict}</p>
                    <p><strong>Con:</strong> {result.debate.con_expert} - {result.debate.con_verdict}</p>
                  </div>
                )}
              </article>
            </div>
          </motion.section>
        ) : (
          <motion.section
            key="empty"
            className="glass-panel p-6 text-sm text-[color:var(--text-secondary)]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            Run a verification to see live verdicts, confidence analytics, and source-backed explanations.
          </motion.section>
        )}
      </AnimatePresence>
    </div>
  )

  const renderDashboard = () => (
    <section className="space-y-5">
      <div className="glass-panel p-6">
        <h2 className="text-3xl font-black tracking-tight text-[color:var(--text-main)]">Performance Dashboard</h2>
        <p className="mt-2 text-sm text-[color:var(--text-secondary)]">Real-time quality and speed metrics across verification sessions.</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="glass-panel p-5">
          <p className="text-xs uppercase tracking-[0.12em] text-[color:var(--accent)]">Total Checks</p>
          <p className="mt-2 text-4xl font-black text-[color:var(--text-main)]">{dashboardStats.total}</p>
        </div>
        <div className="glass-panel p-5">
          <p className="text-xs uppercase tracking-[0.12em] text-[color:var(--accent)]">True</p>
          <p className="mt-2 text-4xl font-black text-[color:var(--true)]">{dashboardStats.trueCount}</p>
        </div>
        <div className="glass-panel p-5">
          <p className="text-xs uppercase tracking-[0.12em] text-[color:var(--accent)]">False</p>
          <p className="mt-2 text-4xl font-black text-[color:var(--false)]">{dashboardStats.falseCount}</p>
        </div>
        <div className="glass-panel p-5">
          <p className="text-xs uppercase tracking-[0.12em] text-[color:var(--accent)]">Avg Latency</p>
          <p className="mt-2 text-4xl font-black text-[color:var(--text-main)]">{dashboardStats.avgLatency}ms</p>
        </div>
      </div>
    </section>
  )

  const renderHistory = () => (
    <section className="space-y-4">
      <div className="glass-panel p-6">
        <h2 className="text-2xl font-bold text-[color:var(--text-main)]">Verification History</h2>
      </div>
      {history.length === 0 ? (
        <div className="glass-panel p-6 text-sm text-[color:var(--text-secondary)]">
          No history yet. Verify your first claim to build an audit trail.
        </div>
      ) : (
        history.map((item, index) => (
          <article key={`${item.claim}-${index}`} className="glass-panel p-5">
            <p className="text-sm font-semibold text-[color:var(--text-main)]">{item.claim}</p>
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-[color:var(--text-secondary)]">
              <span className={`result-tag ${item.verdict === 'TRUE' ? 'verdict-true' : item.verdict === 'FALSE' ? 'verdict-false' : 'verdict-misleading'}`}>
                {item.verdict}
              </span>
              <span>{item.confidence}% confidence</span>
              <span>{item.latencyMs}ms</span>
            </div>
          </article>
        ))
      )}
    </section>
  )

  const renderSaved = () => (
    <section className="space-y-4">
      <div className="glass-panel p-6">
        <h2 className="text-2xl font-bold text-[color:var(--text-main)]">Saved Claims</h2>
      </div>
      {savedClaims.length === 0 ? (
        <div className="glass-panel p-6 text-sm text-[color:var(--text-secondary)]">
          No saved claims yet. Save important verdicts from the verify tab.
        </div>
      ) : (
        savedClaims.map((item, index) => (
          <article key={`${item.claim}-${index}`} className="glass-panel p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-sm font-semibold text-[color:var(--text-main)]">{item.claim}</p>
                <p className="mt-1 text-xs text-[color:var(--text-secondary)]">Saved {new Date(item.savedAt).toLocaleString()}</p>
              </div>
              <button type="button" className="icon-btn" onClick={() => { setClaim(item.claim); setActiveTab('verify') }}>
                Re-verify
              </button>
            </div>
          </article>
        ))
      )}
    </section>
  )

  return (
    <div className="app-bg min-h-screen text-[color:var(--text-main)]">
      <div className="blob blob-a" />
      <div className="blob blob-b" />

      <header className="sticky top-0 z-30 border-b border-white/10 bg-[color:var(--bg-primary)]/85 backdrop-blur-xl">
        <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          <div>
            <p className="text-xl font-black tracking-tight sm:text-2xl">Wise<span className="text-[color:var(--primary)]">Check</span></p>
            <p className="text-xs text-[color:var(--text-secondary)]">AI-powered verification platform</p>
          </div>

          <nav className="flex flex-wrap gap-2">
            {navItems.map((item) => (
              <motion.button
                key={item.id}
                type="button"
                className={`icon-btn ${activeTab === item.id ? 'icon-btn-live' : ''}`}
                whileHover={{ y: -1 }}
                whileTap={{ scale: 0.96 }}
                onClick={() => setActiveTab(item.id)}
              >
                {item.label}
              </motion.button>
            ))}
            <a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer" className="icon-btn">
              API Docs
            </a>
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        {activeTab === 'verify' && renderVerificationView()}
        {activeTab === 'dashboard' && renderDashboard()}
        {activeTab === 'history' && renderHistory()}
        {activeTab === 'saved' && renderSaved()}
      </main>

      <AnimatePresence>
        {showEli5 && result && (
          <motion.div
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setShowEli5(false)}
          >
            <motion.div
              className="glass-panel w-full max-w-2xl p-6"
              initial={{ scale: 0.96, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.96, opacity: 0 }}
              onClick={(event) => event.stopPropagation()}
            >
              <div className="mb-3 flex items-center justify-between gap-3">
                <h3 className="text-xl font-bold text-[color:var(--text-main)]">Explain Like I'm 5</h3>
                <button type="button" className="icon-btn" onClick={() => setShowEli5(false)}>
                  Close
                </button>
              </div>
              <p className="text-sm leading-6 text-[color:var(--accent)]">{eli5Explanation}</p>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default App
