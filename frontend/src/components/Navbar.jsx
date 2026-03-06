import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { logout } from '../api/mockApi'

export default function Navbar({ title }) {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    signOut()
    navigate('/')
  }

  if (!user) return null

  return (
    <header className="flex items-center justify-between px-8 py-4 border-b border-neutral-800">
      {title ? (
        <span className="text-sm text-neutral-400 tracking-wide uppercase">
          {title}
        </span>
      ) : (
        <div />
      )}
      <div className="flex items-center gap-6">
        <span className="text-sm text-neutral-300">
          Hi,{' '}
          <span className="text-white font-medium">{user.name}</span>
        </span>
        <button
          onClick={handleLogout}
          className="text-xs uppercase tracking-widest text-neutral-400 hover:text-white transition-colors"
        >
          Log Out
        </button>
      </div>
    </header>
  )
}
