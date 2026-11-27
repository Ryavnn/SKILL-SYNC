import Wordmark from "../Wordmark"
import { Link } from "react-router-dom"
export default function Footer() {
  return <footer className="bg-[var(--background)] border-t border-[var(--border)] py-12"><div className="container mx-auto px-4 space-y-6">
    <Wordmark className="inline-block" />
    <p className="text-sm text-[var(--muted-foreground)]">An IT freelance marketplace with project matching and verified expert networks.</p>
    <nav aria-label="Footer" className="flex flex-wrap gap-6 text-sm font-semibold"><Link to="/marketplace">Find Talent</Link><Link to="/register">Join SkillSync</Link><Link to="/login">Sign In</Link></nav>
    <p className="text-sm text-[var(--muted-foreground)]">&copy; {new Date().getFullYear()} SkillSync. All rights reserved.</p>
  </div></footer>
}
