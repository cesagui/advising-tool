import { useState, useEffect, useRef } from 'react'
import { searchCourses } from '../../api/mockApi'
import CourseCard from '../CourseCard'
import { List } from 'lucide-react'

const SEMESTER_PRESETS = [
  'FALL 2023', 'WINTER 2024', 'SPRING 2024', 'SUMMER 2024',
  'FALL 2024', 'WINTER 2025', 'SPRING 2025', 'SUMMER 2025',
  'FALL 2025', 'WINTER 2026', 'SPRING 2026',
]

export default function StepTranscript({ transcript, setTranscript, onNext, onBack }) {
  const [activeSemester, setActiveSemester] = useState(
    transcript?.semesters?.[0]?.name || null
  )
  const [addingSemester, setAddingSemester] = useState(false)
  const [newSemesterName, setNewSemesterName] = useState('')
  const [semesterError, setSemesterError] = useState('')
  const [query, setQuery] = useState('')
  const [suggestions, setSuggestions] = useState([])
  const semesterInputRef = useRef(null)
  const searchRef = useRef(null)

  useEffect(() => {
    if (!transcript) setTranscript({ semesters: [] })
  }, [])

  // focus semester input when it opens
  useEffect(() => {
    if (addingSemester) semesterInputRef.current?.focus()
  }, [addingSemester])

  // course search
  useEffect(() => {
    const t = setTimeout(async () => {
      if (query.trim().length >= 2) {
        setSuggestions(await searchCourses(query))
      } else {
        setSuggestions([])
      }
    }, 200)
    return () => clearTimeout(t)
  }, [query])

  // close suggestions on outside click
  useEffect(() => {
    const handler = (e) => {
      if (searchRef.current && !searchRef.current.contains(e.target))
        setSuggestions([])
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const semesters = transcript?.semesters || []
  const activeSem = semesters.find((s) => s.name === activeSemester)
  const totalUnits = semesters.flatMap((s) => s.courses).reduce((sum, c) => sum + c.units, 0)
  const activeSemUnits = activeSem?.courses.reduce((sum, c) => sum + c.units, 0) ?? 0

  // semester actions

  const commitSemester = () => {
    const name = newSemesterName.trim().toUpperCase()
    if (!name) { setSemesterError('Enter a semester name.'); return }
    if (semesters.some((s) => s.name === name)) { setSemesterError('Already added.'); return }
    setTranscript((prev) => ({
      ...prev,
      semesters: [...prev.semesters, { name, courses: [] }],
    }))
    setActiveSemester(name)
    setNewSemesterName('')
    setSemesterError('')
    setAddingSemester(false)
  }

  const cancelSemester = () => {
    setNewSemesterName('')
    setSemesterError('')
    setAddingSemester(false)
  }

  const deleteSemester = (name) => {
    setTranscript((prev) => ({
      ...prev,
      semesters: prev.semesters.filter((s) => s.name !== name),
    }))
    if (activeSemester === name) {
      const remaining = semesters.filter((s) => s.name !== name)
      setActiveSemester(remaining[0]?.name ?? null)
    }
  }

  // course actions

  const addCourse = (course) => {
    if (!activeSemester) return
    setTranscript((prev) => ({
      ...prev,
      semesters: prev.semesters.map((s) =>
        s.name === activeSemester
          ? {
              ...s,
              courses: s.courses.some((c) => c.code === course.code)
                ? s.courses
                : [...s.courses, course],
            }
          : s
      ),
    }))
    setQuery('')
    setSuggestions([])
  }

  const removeCourse = (semName, course) => {
    setTranscript((prev) => ({
      ...prev,
      semesters: prev.semesters.map((s) =>
        s.name === semName
          ? { ...s, courses: s.courses.filter((c) => c.code !== course.code) }
          : s
      ),
    }))
  }

  const canProceed = semesters.some((s) => s.courses.length > 0)

  // preset suggestions for preset input

  const presetMatches = newSemesterName.trim()
    ? SEMESTER_PRESETS.filter(
        (p) =>
          p.includes(newSemesterName.toUpperCase()) &&
          !semesters.some((s) => s.name === p)
      ).slice(0, 4)
    : []

  return (
    <div className="w-full max-w-2xl bg-neutral-900 rounded-2xl border border-neutral-800 flex flex-col overflow-hidden"
      style={{ maxHeight: '88vh' }}>

      {/* header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-neutral-800 shrink-0">
        <h2 className="text-sm font-semibold text-neutral-400 uppercase tracking-widest">
          Your Transcript
        </h2>
        <span className="text-xs text-neutral-500">{totalUnits} total units</span>
      </div>

      {/* two-panel body */}
      <div className="flex flex-1 overflow-hidden">

        {/* left-sem list */}
        <div className="w-48 shrink-0 border-r border-neutral-800 flex flex-col">
          <div className="px-4 py-2.5 border-b border-neutral-800">
            <span className="text-xs text-neutral-500 uppercase tracking-wider font-medium">
              Semesters
            </span>
          </div>

          {/* sem items */}
          <div className="flex-1 overflow-y-auto">
            {semesters.length === 0 && (
              <p className="px-4 py-4 text-xs text-neutral-600 leading-relaxed">
                Add your first semester to get started.
              </p>
            )}
            {semesters.map((sem) => (
              <div
                key={sem.name}
                onClick={() => setActiveSemester(sem.name)}
                className={`group relative flex flex-col px-4 py-3 cursor-pointer transition-colors border-l-2 ${
                  activeSemester === sem.name
                    ? 'bg-blue-600/10 border-blue-500'
                    : 'border-transparent hover:bg-neutral-800'
                }`}
              >
                <span className={`text-xs font-semibold truncate ${
                  activeSemester === sem.name ? 'text-blue-300' : 'text-neutral-300'
                }`}>
                  {sem.name}
                </span>
                <span className="text-xs text-neutral-600 mt-0.5">
                  {sem.courses.length} course{sem.courses.length !== 1 ? 's' : ''}
                  {' · '}{sem.courses.reduce((s, c) => s + c.units, 0)} units
                </span>
                {/* del semester */}
                <button
                  onClick={(e) => { e.stopPropagation(); deleteSemester(sem.name) }}
                  className="absolute right-2 top-1/2 -translate-y-1/2 opacity-0 group-hover:opacity-100 text-neutral-600 hover:text-red-400 transition-all text-base leading-none p-1"
                  aria-label="Delete semester"
                >
                  &times;
                </button>
              </div>
            ))}
          </div>

          {/* add semester area */}
          <div className="border-t border-neutral-800 p-3 shrink-0">
            {addingSemester ? (
              <div className="flex flex-col gap-1.5">
                <div className="relative">
                  <input
                    ref={semesterInputRef}
                    type="text"
                    value={newSemesterName}
                    onChange={(e) => { setNewSemesterName(e.target.value); setSemesterError('') }}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') commitSemester()
                      if (e.key === 'Escape') cancelSemester()
                    }}
                    placeholder="e.g. FALL 2025"
                    className="w-full bg-neutral-800 border border-neutral-700 rounded-lg px-3 py-2 text-xs text-white placeholder-neutral-600 focus:outline-none focus:border-blue-500 transition-colors"
                  />
                  {/* Preset dropdown */}
                  {presetMatches.length > 0 && (
                    <ul className="absolute bottom-full mb-1 w-full bg-neutral-800 border border-neutral-700 rounded-lg overflow-hidden shadow-lg z-10">
                      {presetMatches.map((p) => (
                        <li
                          key={p}
                          onMouseDown={() => { setNewSemesterName(p); setSemesterError('') }}
                          className="px-3 py-2 text-xs text-neutral-300 hover:bg-neutral-700 cursor-pointer"
                        >
                          {p}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                {semesterError && (
                  <p className="text-xs text-red-400">{semesterError}</p>
                )}
                <div className="flex gap-1.5">
                  <button
                    onMouseDown={commitSemester}
                    className="flex-1 py-1.5 bg-blue-600 hover:bg-blue-500 text-white text-xs rounded-lg transition-colors"
                  >
                    Add
                  </button>
                  <button
                    onMouseDown={cancelSemester}
                    className="flex-1 py-1.5 bg-neutral-800 hover:bg-neutral-700 text-neutral-400 text-xs rounded-lg transition-colors"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <button
                onClick={() => setAddingSemester(true)}
                className="w-full flex items-center justify-center gap-1.5 py-2 border border-dashed border-neutral-700 hover:border-neutral-500 text-neutral-500 hover:text-neutral-300 text-xs rounded-lg transition-colors"
              >
                <span className="text-base leading-none">+</span> Add Semester
              </button>
            )}
          </div>
        </div>

        {/* right — course panel */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {!activeSemester ? (
            // empty state
            <div className="flex-1 flex flex-col items-center justify-center gap-3 text-center px-8">
              <div className="w-10 h-10 rounded-xl bg-neutral-800 border border-neutral-700 flex items-center justify-center text-neutral-600">
                <List size={18} strokeWidth={1.8} />
              </div>
              <p className="text-sm text-neutral-400 font-medium">No semester selected</p>
              <p className="text-xs text-neutral-600">
                {semesters.length === 0
                  ? 'Add a semester on the left to get started.'
                  : 'Select a semester on the left to add courses.'}
              </p>
            </div>
          ) : (
            <>
              {/* active semester header */}
              <div className="flex items-center justify-between px-5 py-3 border-b border-neutral-800 shrink-0">
                <span className="text-sm font-semibold text-white">{activeSemester}</span>
                <span className="text-xs text-neutral-500">{activeSemUnits} units</span>
              </div>

              {/* course list */}
              <div className="flex-1 overflow-y-auto p-4">
                {activeSem?.courses.length === 0 ? (
                  <div className="flex flex-col items-center justify-center h-full gap-2 text-center py-8">
                    <p className="text-sm text-neutral-500">No courses yet</p>
                    <p className="text-xs text-neutral-600">
                      Search for a course below to add it to {activeSemester}.
                    </p>
                  </div>
                ) : (
                  <div className="flex flex-col gap-1.5">
                    {activeSem.courses.map((course) => (
                      <CourseCard
                        key={course.code}
                        course={course}
                        onRemove={() => removeCourse(activeSemester, course)}
                      />
                    ))}
                  </div>
                )}
              </div>

              {/* course search */}
              <div className="border-t border-neutral-800 p-4 shrink-0" ref={searchRef}>
                <label className="block text-xs text-neutral-500 uppercase tracking-wider mb-2">
                  Add a course to {activeSemester}
                </label>
                <div className="relative">
                  <input
                    type="text"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search by name or code — e.g. ECS 150, machine learning"
                    className="w-full bg-neutral-800 border border-neutral-700 rounded-lg px-4 py-2.5 text-sm text-white placeholder-neutral-500 focus:outline-none focus:border-blue-500 transition-colors"
                  />
                  {suggestions.length > 0 && (
                    <ul className="absolute bottom-full mb-1 w-full bg-neutral-800 border border-neutral-700 rounded-lg overflow-hidden shadow-lg z-10">
                      {suggestions.map((course) => (
                        <li
                          key={course.code}
                          onMouseDown={() => addCourse(course)}
                          className="flex items-center justify-between px-4 py-2.5 hover:bg-neutral-700 cursor-pointer"
                        >
                          <span className="text-sm text-neutral-300">{course.name}</span>
                          <div className="flex items-center gap-3 shrink-0 ml-3">
                            <span className="text-xs text-neutral-500">{course.code}</span>
                            <span className="text-xs text-neutral-600">{course.units} units</span>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between px-6 py-4 border-t border-neutral-800 shrink-0">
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
