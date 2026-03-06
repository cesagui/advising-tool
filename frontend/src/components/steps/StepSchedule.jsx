import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { generateSchedule, saveSchedule, createPlan } from '../../api/mockApi'
import CourseCard from '../CourseCard'

export default function StepSchedule({ planData, transcript, schedule, setSchedule, onBack }) {
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const { user } = useAuth()
  const navigate = useNavigate()

  useEffect(() => {
    if (!schedule) {
      setLoading(true)
      generateSchedule('plan-temp', transcript)
        .then((result) => {
          setSchedule(result.schedule)
        })
        .finally(() => setLoading(false))
    }
  }, [])

  const handleSave = async () => {
    if (!user) {
      navigate('/login')
      return
    }
    setSaving(true)
    try {
      const newPlan = await createPlan({
        school: planData.school,
        major: planData.majors[0] || '',
        unitsPerSemester: planData.unitsPerSemester,
      })
      await saveSchedule(newPlan.id, schedule)
      setSaved(true)
      setTimeout(() => navigate('/plans'), 1200)
    } finally {
      setSaving(false)
    }
  }

  const totalUnits = schedule
    ? schedule.semesters.flatMap((s) => s.courses).reduce((sum, c) => sum + c.units, 0)
    : 0

  return (
    <div className="w-full max-w-lg bg-neutral-900 rounded-2xl border border-neutral-800 overflow-hidden max-h-[90vh] flex flex-col">
      {/* header */}
      <div className="px-8 pt-8 pb-4 border-b border-neutral-800">
        <h2 className="text-sm font-semibold text-white text-center mb-1">
          Here's your personalized schedule
        </h2>
        {schedule && (
          <p className="text-xs text-neutral-400 text-center uppercase tracking-wider">
            {schedule.major} at {schedule.school}
          </p>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-8 py-6">
        {loading ? (
          <div className="flex flex-col items-center justify-center py-16 gap-3">
            <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
            <p className="text-sm text-neutral-400">Generating your schedule…</p>
          </div>
        ) : schedule ? (
          <div className="flex flex-col gap-6">
            {schedule.semesters.map((sem) => {
              const semUnits = sem.courses.reduce((s, c) => s + c.units, 0)
              return (
                <div key={sem.name}>
                  <div className="flex items-center justify-between mb-2">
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
        ) : (
          <p className="text-sm text-neutral-500 text-center py-8">
            No schedule could be generated.
          </p>
        )}
      </div>

      {/* footer */}
      {schedule && (
        <div className="px-8 py-5 border-t border-neutral-800 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button
              onClick={onBack}
              className="text-sm text-neutral-500 hover:text-neutral-300 transition-colors"
            >
              ← Back
            </button>
            <span className="text-xs text-neutral-500">{totalUnits} total units</span>
          </div>
          {saved ? (
            <span className="text-sm text-green-400 font-medium">Saved! Redirecting…</span>
          ) : (
            <button
              onClick={handleSave}
              disabled={saving}
              className="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-sm font-semibold rounded-full transition-colors"
            >
              {saving ? 'Saving…' : user ? 'Save' : 'Log in to Save'}
            </button>
          )}
        </div>
      )}
    </div>
  )
}
