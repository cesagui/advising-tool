import Navbar from './Navbar'

export default function AppShell({ title, children }) {
  return (
    <div className="min-h-screen bg-neutral-950 flex flex-col">
      <Navbar title={title} />
      {children}
    </div>
  )
}
