import { downloadCsv } from "./report"
import { useState, useEffect } from "react"
import { motion } from "framer-motion"
import { useNavigate } from "react-router-dom"
import { Briefcase, CheckCircle2, CircleDollarSign, Loader2 } from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "../../components/ui/card"
import { Button } from "../../components/ui/button"
import { Badge } from "../../components/ui/badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "../../components/ui/table"
import { freelancerApi, paymentApi } from "../../services/api"

export default function FreelancerDashboard() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [projects, setProjects] = useState([])
  const [earnings, setEarnings] = useState(null)
  const [error, setError] = useState("")

  useEffect(() => {
    Promise.all([
      freelancerApi.getProjects(),
      paymentApi.getEarnings()
    ]).then(([projectsRes, earningsRes]) => {
      setProjects(projectsRes.data || [])
      setEarnings(earningsRes.data || null)
    }).catch(err => setError(err.message || "Could not load dashboard data."))
      .finally(() => setLoading(false))
  }, [])

  const generateReport = () => downloadCsv("freelancer-report", [
    ["Generated at", new Date().toISOString()],
    ["Money mode", earnings?.payment_mode || "live"], ["Paper earnings (KSh)", earnings?.paper_earned ?? 0], ["Live earnings (KSh)", earnings?.live_earned ?? 0],
    [], ["Project", "Client", "Status", "Minimum budget (KSh)", "Maximum budget (KSh)"],
    ...projects.map(p => [p.title, p.clientName, p.status, p.budgetMin, p.budgetMax])
  ])

  const stats = [
    { label: "Active Projects", value: projects.filter(p => p.status === 'active' || p.status === 'in_progress').length.toString(), icon: Briefcase, color: "text-indigo-600", bg: "bg-indigo-50" },
    { label: "Completed Jobs", value: projects.filter(p => p.status === 'completed').length.toString(), icon: CheckCircle2, color: "text-blue-600", bg: "bg-blue-50" },
    { label: "Paper Earnings", value: `KSh ${Number(earnings?.paper_earned || 0).toLocaleString()}`, icon: CircleDollarSign, color: "text-orange-600", bg: "bg-orange-50" },
  ]

  return (
    <div className="space-y-8 animate-in">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight">Freelancer Dashboard</h1>
          <p className="text-[var(--muted-foreground)]">Overview of your assigned projects and earnings.</p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="outline" className="font-semibold" disabled={loading || Boolean(error)} onClick={generateReport}>{loading ? "Loading..." : "Generate Report"}</Button>

        </div>
      </div>

      {error && <p role="alert" className="text-red-600">{error}</p>}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {stats.map((stat, i) => (
          <motion.div
            key={stat.label}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.1 }}
          >
            <Card className="border-none shadow-sm card-shadow bg-[var(--card)]">
              <CardContent className="p-6">
                <div className="flex items-center justify-between mb-4">
                  <div className={`p-2 rounded-xl ${stat.bg} ${stat.color}`}>
                    <stat.icon className="w-6 h-6" />
                  </div>

                </div>
                <div>
                  <p className="text-sm font-medium text-[var(--muted-foreground)]">{stat.label}</p>
                  <h3 className="text-2xl font-black mt-1 tracking-tight">{stat.value}</h3>
                </div>
              </CardContent>
            </Card>
          </motion.div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-8">
        <Card className="border-none shadow-sm card-shadow bg-[var(--card)]">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-6">
            <div>
              <CardTitle className="text-xl font-bold">Recent Projects</CardTitle>
              <CardDescription>Management of your ongoing work streams.</CardDescription>
            </div>
            <Button variant="ghost" size="sm" className="text-[var(--primary)] font-bold" onClick={() => navigate("/freelancer/projects")}>View All</Button>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent px-6">
                  <TableHead className="pl-6">Project Name</TableHead>
                  <TableHead>Client</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right pr-6">Budget</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {!loading && !error && projects.length === 0 && <TableRow><TableCell colSpan={4} className="text-center py-8">No assigned projects yet.</TableCell></TableRow>}
                {projects.slice(0, 5).map((project) => (
                  <TableRow
                    key={project.id}
                    className="hover:bg-slate-50/50 cursor-pointer group"
                    onClick={() => navigate(`/freelancer/projects/${project.id}`)}
                  >
                    <TableCell className="pl-6 font-semibold group-hover:text-[var(--primary)] transition-colors">
                      {project.title}
                    </TableCell>
                    <TableCell className="text-[var(--muted-foreground)] font-medium">{project.clientName || 'N/A'}</TableCell>
                    <TableCell>
                      <Badge
                        variant={(project.status === "active" || project.status === "in_progress") ? "success" : "secondary"}
                        className="rounded-md px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider"
                      >
                        {project.status.replace('_', ' ')}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right pr-6 font-bold">KSh {project.budgetMax?.toLocaleString()}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>


      </div>
    </div>
  )
}
