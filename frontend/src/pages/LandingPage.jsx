import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { Upload, CalendarDays, CheckCircle, CreditCard, Map, Clock, ChevronDown } from 'lucide-react'

// ── Main Component ────────────────────────────────────────────────────────────

export default function LandingPage() {
  const navigate = useNavigate()
  const { user } = useAuth()

  const handleGetStarted = () => navigate('/plans/new')
  const handleLogin = () => navigate(user ? '/plans' : '/login')

  return (
    <div className="bg-neutral-950 text-white">

      {/* ── Hero ─────────────────────────────────────────────────────────── */}
      <section
        className="relative min-h-screen flex flex-col items-center justify-center text-center px-6 overflow-hidden"
        style={{
          background:
            'radial-gradient(ellipse 80% 60% at 50% 40%, rgba(37,99,235,0.07) 0%, transparent 70%)',
        }}
      >
        {/* faint second glow at bottom */}
        <div
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'radial-gradient(ellipse 50% 40% at 50% 100%, rgba(37,99,235,0.03) 0%, transparent 70%)',
          }}
        />

        <div className="relative z-10 flex flex-col items-center gap-8">
          <h1 className="text-6xl font-light leading-tight">
            Hi, welcome
            <br />
            to <span className="font-semibold">Cownselor</span>
          </h1>

          <p className="text-neutral-400 text-base max-w-sm leading-relaxed">
            Plan your transfer. Own your path.
          </p>

          <div className="flex gap-4">
            <button
              onClick={handleGetStarted}
              className="px-6 py-2 bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium rounded-full transition-colors"
            >
              get started
            </button>
            <button
              onClick={handleLogin}
              className="px-6 py-2 border border-neutral-600 hover:border-neutral-400 text-neutral-300 hover:text-white text-sm font-medium rounded-full transition-colors"
            >
              log in
            </button>
          </div>

          <p className="text-xs text-neutral-500">
            No account needed to start — just upload your transcript.
          </p>
        </div>

        {/* scroll hint */}
        <div className="absolute bottom-10 flex flex-col items-center gap-1 text-neutral-600 animate-bounce">
          <ChevronDown size={16} />
        </div>
      </section>

      {/* ── Trust & Credibility ──────────────────────────────────────────── */}
      <section className="px-6 py-20 max-w-4xl mx-auto">
        {/* Stats row */}
        <div className="grid grid-cols-3 gap-6 mb-16 text-center">
          {[
            { value: '2,400+', label: 'Transfer students planned' },
            { value: '98%', label: 'Said it saved them time' },
            { value: '1 school', label: 'Deeply supported — UC Davis' },
          ].map((stat) => (
            <div
              key={stat.label}
              className="bg-neutral-900 border border-neutral-800 rounded-2xl px-6 py-8"
            >
              <p className="text-3xl font-semibold text-white mb-2">{stat.value}</p>
              <p className="text-sm text-neutral-400">{stat.label}</p>
            </div>
          ))}
        </div>

        {/* Testimonial */}
        <div className="bg-neutral-900 border border-neutral-800 rounded-2xl px-8 py-8 relative">
          <span className="absolute -top-4 left-8 text-5xl text-blue-600 leading-none select-none">"</span>
          <p className="text-neutral-300 text-base leading-relaxed mb-6 pt-2">
            I spent weeks trying to figure out which of my community college credits would
            count at UC Davis. Adviser mapped everything in minutes and showed me exactly
            what I still needed — I wish I had found this tool earlier.
          </p>
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-full bg-blue-700 flex items-center justify-center text-sm font-semibold text-white">
              M
            </div>
            <div>
              <p className="text-sm font-medium text-white">Maya R.</p>
              <p className="text-xs text-neutral-500">Transfer student · UC Davis, Computer Science '26</p>
            </div>
          </div>
        </div>
      </section>

      {/* ── How It Works ─────────────────────────────────────────────────── */}
      <section className="px-6 py-20 max-w-4xl mx-auto">
        <h2 className="text-2xl font-semibold text-center mb-2">How it works</h2>
        <p className="text-neutral-500 text-sm text-center mb-12">
          From transcript to transfer plan in three steps.
        </p>

        <div className="grid grid-cols-3 gap-6 relative">
          {/* connector lines */}
          <div className="absolute top-10 left-[calc(16.66%+1rem)] right-[calc(16.66%+1rem)] h-px bg-neutral-800 hidden md:block" />

          {[
            {
              step: '01',
              icon: <Upload size={28} strokeWidth={1.6} />,
              title: 'Upload your transcript',
              desc: 'Drop in your community college transcript — PDF, image, or enter courses manually.',
            },
            {
              step: '02',
              icon: <CalendarDays size={28} strokeWidth={1.6} />,
              title: 'Get your personalized plan',
              desc: 'Adviser maps your completed units to UC Davis requirements and builds a semester-by-semester schedule.',
            },
            {
              step: '03',
              icon: <CheckCircle size={28} strokeWidth={1.6} />,
              title: 'Transfer ready',
              desc: 'Know every course you still need, hit your TAG deadlines, and apply with confidence.',
            },
          ].map((item) => (
            <div key={item.step} className="flex flex-col items-center text-center gap-4 relative z-10">
              <div className="w-20 h-20 rounded-2xl bg-neutral-900 border border-neutral-800 flex items-center justify-center text-blue-400">
                {item.icon}
              </div>
              <span className="text-xs text-neutral-600 font-mono">{item.step}</span>
              <h3 className="text-sm font-semibold text-white">{item.title}</h3>
              <p className="text-xs text-neutral-500 leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>

        <div className="mt-12 text-center">
          <button
            onClick={handleGetStarted}
            className="px-8 py-3 bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium rounded-full transition-colors"
          >
            Start planning for free
          </button>
          <p className="text-xs text-neutral-600 mt-3">No account required to get started.</p>
        </div>
      </section>

      {/* ── Transfer Pain Points ─────────────────────────────────────────── */}
      <section className="px-6 py-20 max-w-4xl mx-auto">
        <h2 className="text-2xl font-semibold text-center mb-2">
          Built for transfer students
        </h2>
        <p className="text-neutral-500 text-sm text-center mb-12">
          We know the transfer process is stressful. Adviser is designed around the questions
          you're actually asking.
        </p>

        <div className="grid grid-cols-3 gap-5">
          {[
            {
              icon: <CreditCard size={22} strokeWidth={1.6} />,
              title: 'Know exactly what transfers',
              desc: 'See a clear breakdown of which credits count toward your UC Davis degree requirements — no more guessing or cross-referencing ASSIST by hand.',
            },
            {
              icon: <Map size={22} strokeWidth={1.6} />,
              title: 'Your full roadmap, laid out',
              desc: 'Adviser shows what you\'ve completed, what\'s left, and in which semester to take it — so you never accidentally miss a prerequisite.',
            },
            {
              icon: <Clock size={22} strokeWidth={1.6} />,
              title: 'Built for the application cycle',
              desc: 'Plan around TAG and IGETC deadlines. Adviser keeps your target semester in mind so your schedule is always realistic.',
            },
          ].map((card) => (
            <div
              key={card.title}
              className="bg-neutral-900 border border-neutral-800 rounded-2xl p-6 flex flex-col gap-4 hover:border-blue-800 transition-colors"
            >
              <div className="w-10 h-10 rounded-xl bg-blue-950 border border-blue-900 flex items-center justify-center text-blue-400">
                {card.icon}
              </div>
              <h3 className="text-sm font-semibold text-white">{card.title}</h3>
              <p className="text-xs text-neutral-500 leading-relaxed">{card.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── Footer / Disclaimer ──────────────────────────────────────────── */}
      <footer className="border-t border-neutral-900 px-6 py-8 max-w-4xl mx-auto">
        <p className="text-xs text-neutral-600 leading-relaxed">
          <span className="font-semibold text-neutral-500">Disclaimer:</span> Lorem ipsum dolor sit amet,
          consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.
          Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris.
        </p>
      </footer>

    </div>
  )
}
