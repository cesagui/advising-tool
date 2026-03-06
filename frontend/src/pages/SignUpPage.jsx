import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { signup, loginWithGoogle } from '../api/mockApi'
import GoogleButton from '../components/GoogleButton'

function PasswordStrength({ password }) {
  if (!password) return null

  let strength = 0
  if (password.length >= 8) strength++
  if (/[A-Z]/.test(password)) strength++
  if (/[0-9]/.test(password)) strength++
  if (/[^A-Za-z0-9]/.test(password)) strength++

  const labels = ['Weak', 'Fair', 'Good', 'Strong']
  const colors = ['bg-red-500', 'bg-orange-400', 'bg-yellow-400', 'bg-green-500']
  const textColors = ['text-red-400', 'text-orange-400', 'text-yellow-400', 'text-green-400']

  return (
    <div className="mt-2">
      <div className="flex gap-1 mb-1">
        {[0, 1, 2, 3].map((i) => (
          <div
            key={i}
            className={`h-1 flex-1 rounded-full transition-colors ${
              i < strength ? colors[strength - 1] : 'bg-neutral-700'
            }`}
          />
        ))}
      </div>
      <p className={`text-xs ${textColors[strength - 1] ?? 'text-neutral-600'}`}>
        {strength > 0 ? labels[strength - 1] : 'Too short'}
      </p>
    </div>
  )
}

export default function SignUpPage() {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState({})
  const [loading, setLoading] = useState(false)
  const [googleLoading, setGoogleLoading] = useState(false)
  const { signIn } = useAuth()
  const navigate = useNavigate()

  const validate = () => {
    const e = {}
    if (!name.trim()) e.name = 'Name is required.'
    if (!email.trim()) e.email = 'Email is required.'
    if (password.length < 8) e.password = 'Password must be at least 8 characters.'
    if (password !== confirm) e.confirm = 'Passwords do not match.'
    return e
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    const e2 = validate()
    if (Object.keys(e2).length > 0) { setErrors(e2); return }
    setErrors({})
    setLoading(true)
    try {
      const { user } = await signup({ name, email, password })
      signIn(user)
      navigate('/plans')
    } catch (err) {
      setErrors({ form: err.message })
    } finally {
      setLoading(false)
    }
  }

  const handleGoogle = async () => {
    setErrors({})
    setGoogleLoading(true)
    try {
      const { user } = await loginWithGoogle()
      signIn(user)
      navigate('/plans')
    } catch (err) {
      setErrors({ form: err.message })
    } finally {
      setGoogleLoading(false)
    }
  }

  const field = (label, input, error, hint) => (
    <div>
      <label className="block text-xs text-neutral-400 mb-1 uppercase tracking-wider">
        {label}
      </label>
      {input}
      {hint}
      {error && <p className="text-xs text-red-400 mt-1">{error}</p>}
    </div>
  )

  return (
    <div className="min-h-screen bg-neutral-950 flex items-center justify-center py-12">
      <div className="w-full max-w-sm bg-neutral-900 rounded-2xl p-8 border border-neutral-800">
        <h2 className="text-xl font-semibold text-white mb-1 text-center">
          Create your account
        </h2>
        <p className="text-xs text-neutral-500 text-center mb-6">
          Start planning your transfer to UC Davis.
        </p>

        {/* google oauth */}
        <GoogleButton onClick={handleGoogle} loading={googleLoading} />

        {/* divider */}
        <div className="flex items-center gap-3 my-5">
          <div className="flex-1 h-px bg-neutral-800" />
          <span className="text-xs text-neutral-600">or</span>
          <div className="flex-1 h-px bg-neutral-800" />
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          {field(
            'full name',
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Jane Smith"
              className="w-full bg-neutral-800 border border-neutral-700 rounded-lg px-4 py-2.5 text-sm text-white placeholder-neutral-500 focus:outline-none focus:border-blue-500 transition-colors"
            />,
            errors.name
          )}

          {field(
            'email',
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="w-full bg-neutral-800 border border-neutral-700 rounded-lg px-4 py-2.5 text-sm text-white placeholder-neutral-500 focus:outline-none focus:border-blue-500 transition-colors"
            />,
            errors.email
          )}

          {field(
            'password',
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Min. 8 characters"
              className="w-full bg-neutral-800 border border-neutral-700 rounded-lg px-4 py-2.5 text-sm text-white placeholder-neutral-500 focus:outline-none focus:border-blue-500 transition-colors"
            />,
            errors.password,
            <PasswordStrength password={password} />
          )}

          {field(
            'confirm password',
            <input
              type="password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              placeholder="••••••••"
              className="w-full bg-neutral-800 border border-neutral-700 rounded-lg px-4 py-2.5 text-sm text-white placeholder-neutral-500 focus:outline-none focus:border-blue-500 transition-colors"
            />,
            errors.confirm
          )}

          {errors.form && (
            <p className="text-xs text-red-400 text-center">{errors.form}</p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-medium py-2.5 rounded-lg text-sm transition-colors mt-1"
          >
            {loading ? 'Creating account…' : 'Create Account'}
          </button>
        </form>

        {/* log-in link */}
        <p className="mt-5 text-center text-xs text-neutral-500">
          Already have an account?{' '}
          <Link
            to="/login"
            className="text-blue-400 hover:text-blue-300 transition-colors"
          >
            Log in
          </Link>
        </p>
      </div>
    </div>
  )
}
