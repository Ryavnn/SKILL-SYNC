const DONE_STATUSES = new Set(["approved", "released", "completed"])

export function projectContract(contracts, projectId) {
  return contracts
    .filter(contract => contract.projectId === projectId && !["rejected", "cancelled", "terminated"].includes(contract.status))
    .sort((a, b) => {
      const activeDifference = Number(b.status === "active") - Number(a.status === "active")
      return activeDifference || (Date.parse(b.created_at) || 0) - (Date.parse(a.created_at) || 0)
    })[0]
}

export function milestoneProgress(milestones = []) {
  const total = milestones.length
  const done = milestones.filter(milestone => DONE_STATUSES.has(milestone.status)).length
  const awaitingReview = milestones.filter(milestone => milestone.status === "submitted").length
  return { total, done, awaitingReview, percentage: total ? Math.round(done / total * 100) : 0 }
}
