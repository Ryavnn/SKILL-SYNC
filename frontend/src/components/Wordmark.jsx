import { Link } from "react-router-dom"
import { cn } from "../utils/cn"

export default function Wordmark({ className }) {
  return <Link to="/" aria-label="SKILLSYNC home" className={cn("shrink-0 font-extrabold text-base sm:text-xl tracking-tight text-[var(--foreground)]", className)}>SKILLSYNC</Link>
}
