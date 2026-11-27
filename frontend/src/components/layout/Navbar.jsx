import Wordmark from "../Wordmark"
import * as Dialog from "@radix-ui/react-dialog"
import { Link, NavLink } from "react-router-dom"
import { ArrowRight, Menu } from "lucide-react"
import { Button } from "../ui/button"

export default function Navbar() {
  return (
    <header className="fixed top-0 left-0 right-0 h-16 border-b border-transparent bg-[var(--background)]/60 backdrop-blur-lg z-50 transition-all duration-300">
      <div className="container h-full flex items-center justify-between">
        <Wordmark />

        <nav className="hidden md:flex items-center gap-1">
          <NavLink to="/" className={({ isActive }) => `px-4 py-2 text-sm font-medium transition-colors ${isActive ? "text-[var(--primary)]" : "text-[var(--muted-foreground)] hover:text-[var(--foreground)]"}`}>
            Solutions
          </NavLink>
          <NavLink to="/marketplace" className="px-4 py-2 text-sm font-medium text-[var(--muted-foreground)] hover:text-[var(--foreground)] transition-colors">
            Freelancers
          </NavLink>
        </nav>

        <div className="flex items-center gap-3">
          <Link to="/login" className="hidden sm:block">
            <Button variant="ghost" size="sm" className="font-semibold">Sign In</Button>
          </Link>
          <Link to="/register">
            <Button size="sm" className="font-bold bg-[var(--foreground)] text-[var(--background)] hover:bg-[var(--foreground)]/90 px-3 sm:px-6 group rounded-full">
              Get Started
              <ArrowRight className="w-4 h-4 ml-1 group-hover:translate-x-1 transition-transform" />
            </Button>
          </Link>
          <Dialog.Root>
            <Dialog.Trigger asChild><Button variant="ghost" size="icon" className="md:hidden" aria-label="Open navigation"><Menu className="w-5 h-5" /></Button></Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="fixed inset-0 z-[70] bg-black/50" />
              <Dialog.Content className="fixed inset-y-0 right-0 z-[71] w-72 max-w-[85vw] bg-[var(--card)] p-6">
                <Dialog.Title className="font-bold">Navigation</Dialog.Title>
                <Dialog.Description className="sr-only">Explore SkillSync or sign in.</Dialog.Description>
                <nav className="mt-6 flex flex-col gap-4">
                  {[["Solutions", "/"], ["Freelancers", "/marketplace"], ["Sign In", "/login"], ["Get Started", "/register"]].map(([label, to]) => (
                    <Dialog.Close asChild key={to}><Link className="text-sm font-semibold" to={to}>{label}</Link></Dialog.Close>
                  ))}
                </nav>
                <Dialog.Close asChild><Button variant="outline" className="mt-6">Close</Button></Dialog.Close>
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
        </div>
      </div>
    </header>
  )
}
