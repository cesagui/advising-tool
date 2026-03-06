import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { getPlan } from '../api/mockApi'
import AppShell from '../components/AppShell'
import CourseCard from '../components/CourseCard'

export default function SchedulePage() {
  const { id } = useParams()
  const [plan, setPlan] = useState(null)
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()

  useEffect(() => {
    getPlan(id)
      .then(setPlan)
      .catch(() => navigate('/plans'))
      .finally(() => setLoading(false))
  }, [id])

  const schedule = plan?.schedule
  const totalUnits = schedule
    ? schedule.semesters.flatMap((s) => s.courses).reduce((sum, c) => sum + c.units, 0)
    : 0

  const navTitle = schedule ? `${schedule.major} at ${schedule.school}` : undefined

  return (
    <AppShell title={navTitle}>
      <main className="flex-1 px-8 py-10 max-w-2xl mx-auto w-full">
        <div className="flex items-center gap-4 mb-8">
          <button
            onClick={() => navigate('/plans')}
            className="text-sm text-neutral-500 hover:text-neutral-300 transition-colors"
          >
            ← Plans
          </button>
          <h2 className="text-lg font-semibold text-white">Your Personalized Schedule</h2>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-20">
            <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
          </div>
        ) : !schedule ? (
          <div className="text-center py-20">
            <p className="text-neutral-400 mb-4">This plan has no schedule yet.</p>
            <button
              onClick={() => navigate('/plans/new')}
              className="px-5 py-2 bg-blue-600 hover:bg-blue-500 text-white text-sm rounded-full transition-colors"
            >
              Create Schedule
            </button>
          </div>
        ) : (
          <>
            <div className="flex flex-col gap-8 mb-8">
              {schedule.semesters.map((sem) => {
                const semUnits = sem.courses.reduce((s, c) => s + c.units, 0)
                return (
                  <div key={sem.name}>
                    <div className="flex items-center justify-between mb-3">
                      <span className="text-xs font-semibold text-neutral-400 uppercase tracking-wider">
                        {sem.name}
                      </span>
                      <span className="text-xs text-neutral-500">{semUnits} units</span>
                    </div>
                    <div className="flex flex-col gap-1.5">
                      {sem.courses.map((course) => (
                        <CourseCard key={course.code} course={course} />
                      ))}
                    </div>
                  </div>
                )
              })}
            </div>

            <div className="flex items-center justify-between pt-4 border-t border-neutral-800">
              <span className="text-sm text-neutral-400">
                {totalUnits} total units planned
              </span>
              <button
                onClick={() => navigate('/plans')}
                className="px-5 py-2 bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium rounded-full transition-colors"
              >
                Back to Plans
              </button>
            </div>
          </>
        )}
      </main>
    </AppShell>
  )
}
