import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { getPlans, deletePlan } from '../api/mockApi'
import AppShell from '../components/AppShell'
import { List, LayoutGrid, ClipboardList } from 'lucide-react'


// progress bar

const TOTAL_UNITS = 60

function ProgressBar({ unitsLeft }) {
  const completed = Math.max(0, TOTAL_UNITS - unitsLeft)
  const pct = Math.round((completed / TOTAL_UNITS) * 100)
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1.5 bg-neutral-800 rounded-full overflow-hidden">
        <div
          className="h-full bg-blue-500 rounded-full transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs text-neutral-500 whitespace-nowrap">{unitsLeft} left</span>
    </div>
  )
}

// card view

function PlanCard({ plan, onView, onDelete }) {
  const shortSchool = plan.school.replace('University of California,', 'UC')
  return (
    <div className="bg-neutral-900 border border-neutral-800 rounded-2xl p-5 flex flex-col gap-4 hover:border-neutral-700 transition-colors">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs text-neutral-500 mb-0.5 truncate">{shortSchool}</p>
          <p className="text-sm font-medium text-white truncate">{plan.major}</p>
        </div>
        <button
          onClick={() => onDelete(plan.id)}
          className="text-neutral-600 hover:text-red-400 transition-colors text-lg leading-none shrink-0 mt-0.5"
          aria-label="Delete plan"
        >
          &times;
        </button>
      </div>

      <ProgressBar unitsLeft={plan.unitsLeft} />

      <button
        onClick={() => onView(plan)}
        className="w-full py-2 border border-blue-500 text-blue-400 hover:bg-blue-600 hover:text-white text-xs font-medium rounded-full transition-colors"
      >
        View Plan
      </button>
    </div>
  )
}

// empty state

function EmptyState({ onCreate }) {
  return (
    <div className="flex flex-col items-center justify-center py-24 gap-5 text-center">
      <div className="w-20 h-20 rounded-2xl bg-neutral-900 border border-neutral-800 flex items-center justify-center text-neutral-600">
        <ClipboardList size={40} strokeWidth={1.2} />
      </div>
      <div className="flex flex-col gap-1.5">
        <p className="text-base font-semibold text-white">Your transfer plan starts here</p>
        <p className="text-sm text-neutral-500 max-w-xs leading-relaxed">
          Upload your transcript and Adviser will map your credits to your target school's requirements.
        </p>
      </div>
      <button
        onClick={onCreate}
        className="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium rounded-full transition-colors"
      >
        Create your first plan
      </button>
    </div>
  )
}

// main component

export default function PlansPage() {
  const [plans, setPlans] = useState([])
  const [loading, setLoading] = useState(true)
  const [view, setView] = useState('list') // 'list' | 'grid'
  const { user } = useAuth()
  const navigate = useNavigate()

  useEffect(() => {
    getPlans().then((data) => {
      setPlans(data)
      setLoading(false)
    })
  }, [])

  const handleView = (plan) => {
    if (plan.schedule) {
      navigate(`/plans/${plan.id}`)
    } else {
      navigate('/plans/new', { state: { existingPlanId: plan.id } })
    }
  }

  const handleDelete = async (planId) => {
    await deletePlan(planId)
    setPlans((prev) => prev.filter((p) => p.id !== planId))
  }

  const truncateSchool = (school) =>
    school.length > 26 ? school.slice(0, 24) + '…' : school

  return (
    <AppShell>
      <main className="flex-1 px-8 py-10 max-w-4xl mx-auto w-full">

        { /* page title row */}
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-semibold text-white tracking-wide uppercase">
            Your Plans
          </h2>
          <button
            onClick={() => navigate('/plans/new')}
            className="px-5 py-2 bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold rounded-full uppercase tracking-wider transition-colors"
          >
            Create a New Plan
          </button>
        </div>

        {/* view toggle */}
        {!loading && plans.length > 0 && (
          <div className="flex justify-end mb-4">
            <div className="flex bg-neutral-900 border border-neutral-800 rounded-lg p-0.5">
              <button
                onClick={() => setView('list')}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs transition-colors ${
                  view === 'list'
                    ? 'bg-neutral-700 text-white'
                    : 'text-neutral-500 hover:text-neutral-300'
                }`}
              >
                <List size={16} /> List
              </button>
              <button
                onClick={() => setView('grid')}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs transition-colors ${
                  view === 'grid'
                    ? 'bg-neutral-700 text-white'
                    : 'text-neutral-500 hover:text-neutral-300'
                }`}
              >
                <LayoutGrid size={16} /> Grid
              </button>
            </div>
          </div>
        )}

        {/* Content */}
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
          </div>

        ) : plans.length === 0 ? (
          <EmptyState onCreate={() => navigate('/plans/new')} />

        ) : view === 'grid' ? (
          <div className="grid grid-cols-3 gap-4">
            {plans.map((plan) => (
              <PlanCard
                key={plan.id}
                plan={plan}
                onView={handleView}
                onDelete={handleDelete}
              />
            ))}
          </div>

        ) : (
          <div className="flex flex-col gap-0 border border-neutral-800 rounded-xl overflow-hidden">
            {/* table header */}
            <div className="grid grid-cols-4 px-5 py-3 bg-neutral-900 border-b border-neutral-800">
              <span className="text-xs text-neutral-500 uppercase tracking-wider">School</span>
              <span className="text-xs text-neutral-500 uppercase tracking-wider">Major</span>
              <span className="text-xs text-neutral-500 uppercase tracking-wider col-span-1">Progress</span>
              <span className="text-xs text-neutral-500 uppercase tracking-wider text-right">Action</span>
            </div>

            {plans.map((plan, idx) => (
              <div
                key={plan.id}
                className={`grid grid-cols-4 items-center px-5 py-4 ${
                  idx !== plans.length - 1 ? 'border-b border-neutral-800' : ''
                } hover:bg-neutral-900 transition-colors`}
              >
                <span className="text-sm text-neutral-300">{truncateSchool(plan.school)}</span>
                <span className="text-sm text-neutral-300">{plan.major}</span>
                <div className="pr-6">
                  <ProgressBar unitsLeft={plan.unitsLeft} />
                </div>
                <div className="flex items-center justify-end gap-2">
                  <button
                    onClick={() => handleView(plan)}
                    className="px-4 py-1.5 border border-blue-500 text-blue-400 hover:bg-blue-600 hover:text-white text-xs font-medium rounded-full transition-colors"
                  >
                    view
                  </button>
                  <button
                    onClick={() => handleDelete(plan.id)}
                    className="px-3 py-1.5 border border-neutral-700 text-neutral-500 hover:border-red-600 hover:text-red-400 text-xs font-medium rounded-full transition-colors"
                  >
                    &times;
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
    </AppShell>
  )
}
