import { useState, useEffect, useRef } from 'react'
import { getSchools, getMajors } from '../../api/mockApi'

export default function StepSchoolMajor({ planData, setPlanData, onNext, onBack }) {
  const [schools, setSchools] = useState([])
  const [majors, setMajors] = useState([])
  const [schoolInput, setSchoolInput] = useState(planData.school)
  const [majorInput, setMajorInput] = useState('')
  const [showSchoolSuggestions, setShowSchoolSuggestions] = useState(false)
  const [showMajorSuggestions, setShowMajorSuggestions] = useState(false)
  const schoolRef = useRef(null)
  const majorRef = useRef(null)

  useEffect(() => {
    getSchools().then(setSchools)
    getMajors().then(setMajors)
  }, [])

  // Close dropdowns on outside click
  useEffect(() => {
    const handler = (e) => {
      if (schoolRef.current && !schoolRef.current.contains(e.target)) {
        setShowSchoolSuggestions(false)
      }
      if (majorRef.current && !majorRef.current.contains(e.target)) {
        setShowMajorSuggestions(false)
      }
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const filteredSchools = schools.filter((s) =>
    s.toLowerCase().includes(schoolInput.toLowerCase())
  )

  const filteredMajors = majors.filter(
    (m) =>
      m.toLowerCase().includes(majorInput.toLowerCase()) &&
      !planData.majors.includes(m)
  )

  const handleAddMajor = () => {
    const match = majors.find(
      (m) => m.toLowerCase() === majorInput.toLowerCase()
    )
    const value = match || majorInput.trim()
    if (value && !planData.majors.includes(value)) {
      setPlanData((prev) => ({ ...prev, majors: [...prev.majors, value] }))
      setMajorInput('')
    }
  }

  const handleRemoveMajor = (major) => {
    setPlanData((prev) => ({
      ...prev,
      majors: prev.majors.filter((m) => m !== major),
    }))
  }

  const canProceed = planData.school && planData.majors.length > 0

  return (
    <div className="w-full max-w-md bg-neutral-900 rounded-2xl p-8 border border-neutral-800">
      <h2 className="text-sm font-semibold text-neutral-400 uppercase tracking-widest mb-6 text-center">
        Create a New Plan
      </h2>

      {/* school */}
      <div className="mb-5" ref={schoolRef}>
        <label className="block text-xs text-neutral-400 uppercase tracking-wider mb-1">
          What's your target school?
        </label>
        <div className="relative">
          <input
            type="text"
            value={schoolInput}
            onChange={(e) => {
              setSchoolInput(e.target.value)
              setPlanData((prev) => ({ ...prev, school: e.target.value }))
              setShowSchoolSuggestions(true)
            }}
            onFocus={() => setShowSchoolSuggestions(true)}
            placeholder="University of California, Davis"
            className="w-full bg-neutral-800 border border-neutral-700 rounded-lg px-4 py-2.5 text-sm text-white placeholder-neutral-500 focus:outline-none focus:border-blue-500 transition-colors"
          />
          {showSchoolSuggestions && filteredSchools.length > 0 && (
            <ul className="absolute z-10 mt-1 w-full bg-neutral-800 border border-neutral-700 rounded-lg overflow-hidden shadow-lg">
              {filteredSchools.map((s) => (
                <li
                  key={s}
                  onMouseDown={() => {
                    setSchoolInput(s)
                    setPlanData((prev) => ({ ...prev, school: s }))
                    setShowSchoolSuggestions(false)
                  }}
                  className="px-4 py-2.5 text-sm text-neutral-300 hover:bg-neutral-700 cursor-pointer"
                >
                  {s}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* major */}
      <div className="mb-5" ref={majorRef}>
        <label className="block text-xs text-neutral-400 uppercase tracking-wider mb-1">
          What's your target major?
        </label>
        <div className="relative flex gap-2">
          <div className="relative flex-1">
            <input
              type="text"
              value={majorInput}
              onChange={(e) => {
                setMajorInput(e.target.value)
                setShowMajorSuggestions(true)
              }}
              onFocus={() => setShowMajorSuggestions(true)}
              placeholder="Computer Science"
              className="w-full bg-neutral-800 border border-neutral-700 rounded-lg px-4 py-2.5 text-sm text-white placeholder-neutral-500 focus:outline-none focus:border-blue-500 transition-colors"
            />
            {showMajorSuggestions && filteredMajors.length > 0 && (
              <ul className="absolute z-10 mt-1 w-full bg-neutral-800 border border-neutral-700 rounded-lg overflow-hidden shadow-lg">
                {filteredMajors.slice(0, 5).map((m) => (
                  <li
                    key={m}
                    onMouseDown={() => {
                      setMajorInput(m)
                      setShowMajorSuggestions(false)
                    }}
                    className="px-4 py-2.5 text-sm text-neutral-300 hover:bg-neutral-700 cursor-pointer"
                  >
                    {m}
                  </li>
                ))}
              </ul>
            )}
          </div>
          <button
            type="button"
            onClick={handleAddMajor}
            disabled={!majorInput.trim()}
            className="px-4 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-white text-xs font-semibold rounded-lg transition-colors whitespace-nowrap"
          >
            Add Major
          </button>
        </div>

        {/* selected majors */}
        {planData.majors.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-2">
            {planData.majors.map((m) => (
              <span
                key={m}
                className="flex items-center gap-1.5 bg-blue-900/40 border border-blue-700 text-blue-300 text-xs px-3 py-1 rounded-full"
              >
                {m}
                <button
                  onClick={() => handleRemoveMajor(m)}
                  className="text-blue-400 hover:text-white leading-none"
                >
                  &times;
                </button>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* units per semester */}
      <div className="mb-8">
        <label className="block text-xs text-neutral-400 uppercase tracking-wider mb-1">
          Units per semester?
        </label>
        <input
          type="number"
          min={1}
          max={25}
          value={planData.unitsPerSemester}
          onChange={(e) =>
            setPlanData((prev) => ({
              ...prev,
              unitsPerSemester: Number(e.target.value),
            }))
          }
          className="w-28 bg-neutral-800 border border-neutral-700 rounded-lg px-4 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors"
        />
      </div>

      <div className="flex justify-between">
        <button
          onClick={onBack}
          className="text-sm text-neutral-500 hover:text-neutral-300 transition-colors"
        >
          ← Back
        </button>
        <button
          onClick={onNext}
          disabled={!canProceed}
          className="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-white text-sm font-semibold rounded-full transition-colors"
        >
          Proceed
        </button>
      </div>
    </div>
  )
}
