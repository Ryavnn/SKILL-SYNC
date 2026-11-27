export function submissionBlockReason(milestone, contract, userId) {
  if (!contract || contract.status !== 'active') return 'The contract must be active before submitting work.'
  if (!userId || contract.freelancerId !== userId) return 'Only the assigned freelancer can submit work.'
  if (milestone.status === 'pending') return 'Waiting for the client to fund project escrow.'
  if (milestone.status === 'submitted') return 'Awaiting client review.'
  if (milestone.status !== 'funded') return 'This milestone is not available for submission.'
  const previous = contract.milestones?.find(item => Number(item.order) === Number(milestone.order) - 1)
  if (previous && !['approved', 'released'].includes(previous.status)) return 'Waiting for the previous milestone to be approved.'
  return null
}
