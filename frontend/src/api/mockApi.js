/**
 * Mock API layer — simulates async HTTP endpoints.
 * Replace these functions with real fetch/axios calls when connecting to a backend.
 */

import {
  MOCK_USER,
  MOCK_SCHOOLS,
  MOCK_MAJORS,
  MOCK_COURSES,
  MOCK_TRANSCRIPT,
  MOCK_SCHEDULE,
  MOCK_PLANS,
} from './mockData'

const delay = (ms = 400) => new Promise((res) => setTimeout(res, ms))

let plansStore = [...MOCK_PLANS]
let usersStore = [{ ...MOCK_USER }]

// ─── Auth ────────────────────────────────────────────────────────────────────

/**
 * POST /api/auth/login
 * Body: { email, password }
 * Returns: { user }
 */
export async function login({ email, password }) {
  await delay()
  const found = usersStore.find(
    (u) => u.email === email && u.password === password
  )
  if (found) {
    const { password: _pw, ...user } = found
    return { success: true, user }
  }
  throw new Error('Invalid email or password.')
}

/**
 * POST /api/auth/signup
 * Body: { name, email, password }
 * Returns: { user }
 */
export async function signup({ name, email, password }) {
  await delay()
  if (usersStore.find((u) => u.email === email)) {
    throw new Error('An account with this email already exists.')
  }
  const newUser = { id: `user-${Date.now()}`, name, email, password }
  usersStore.push(newUser)
  const { password: _pw, ...user } = newUser
  return { success: true, user }
}

/**
 * POST /api/auth/google
 * Simulates Google OAuth — in production redirect to Google consent screen.
 * Returns: { user }
 */
export async function loginWithGoogle() {
  await delay(700)
  const googleUser = { id: 'google-1', name: 'Google User', email: 'google@example.com' }
  if (!usersStore.find((u) => u.email === googleUser.email)) {
    usersStore.push({ ...googleUser, password: '' })
  }
  return { success: true, user: googleUser }
}

/**
 * POST /api/auth/logout
 * Returns: { success }
 */
export async function logout() {
  await delay(200)
  return { success: true }
}

// ─── Reference Data ──────────────────────────────────────────────────────────

/**
 * GET /api/schools
 * Returns: string[]
 */
export async function getSchools() {
  await delay(200)
  return MOCK_SCHOOLS
}

/**
 * GET /api/majors
 * Returns: string[]
 */
export async function getMajors() {
  await delay(200)
  return MOCK_MAJORS
}

/**
 * GET /api/courses/search?q=<query>
 * Returns: Course[]
 */
export async function searchCourses(query) {
  await delay(200)
  if (!query || query.trim() === '') return []
  const q = query.toLowerCase()
  return MOCK_COURSES.filter(
    (c) =>
      c.name.toLowerCase().includes(q) ||
      c.code.toLowerCase().includes(q)
  ).slice(0, 6)
}

// ─── Plans ───────────────────────────────────────────────────────────────────

/**
 * GET /api/plans
 * Returns: Plan[]
 */
export async function getPlans() {
  await delay()
  return [...plansStore]
}

/**
 * GET /api/plans/:id
 * Returns: Plan
 */
export async function getPlan(id) {
  await delay()
  const plan = plansStore.find((p) => p.id === id)
  if (!plan) throw new Error('Plan not found.')
  return { ...plan }
}

/**
 * POST /api/plans
 * Body: { school, major, unitsPerSemester }
 * Returns: Plan (newly created, without schedule yet)
 */
export async function createPlan({ school, major, unitsPerSemester }) {
  await delay()
  const newPlan = {
    id: `plan-${Date.now()}`,
    school,
    major,
    unitsPerSemester,
    unitsLeft: 0,
    schedule: null,
  }
  plansStore.push(newPlan)
  return { ...newPlan }
}

/**
 * DELETE /api/plans/:id
 * Returns: { success }
 */
export async function deletePlan(id) {
  await delay()
  plansStore = plansStore.filter((p) => p.id !== id)
  return { success: true }
}

// ─── Transcript ──────────────────────────────────────────────────────────────

/**
 * POST /api/plans/:id/transcript/upload
 * Body: FormData with file
 * Returns: { transcript }
 * In production this would parse the uploaded PDF/image via OCR.
 */
export async function uploadTranscript(_planId, _file) {
  await delay(1200)
  return { transcript: MOCK_TRANSCRIPT }
}

/**
 * GET /api/plans/:id/transcript
 * Returns: { transcript }
 */
export async function getTranscript(_planId) {
  await delay()
  return { transcript: MOCK_TRANSCRIPT }
}

// ─── Schedule ────────────────────────────────────────────────────────────────

/**
 * POST /api/plans/:id/schedule/generate
 * Body: { transcript }
 * Returns: { schedule }
 * In production this triggers the recommendation engine.
 */
export async function generateSchedule(_planId, _transcript) {
  await delay(1000)
  return { schedule: MOCK_SCHEDULE }
}

/**
 * POST /api/plans/:id/schedule/save
 * Body: { schedule }
 * Returns: { plan }
 */
export async function saveSchedule(planId, schedule) {
  await delay()
  plansStore = plansStore.map((p) =>
    p.id === planId
      ? {
          ...p,
          schedule,
          unitsLeft: schedule.semesters
            .flatMap((s) => s.courses)
            .reduce((sum, c) => sum + c.units, 0),
        }
      : p
  )
  return { plan: plansStore.find((p) => p.id === planId) }
}
