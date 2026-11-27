export function escrowTotals(transactions, mode, now = new Date()) {
  let spent = 0, escrow = 0, releasedMonth = 0
  for (const transaction of transactions) {
    if (transaction.status !== 'completed' || (transaction.payment_mode || 'live') !== mode) continue
    const amount = Math.round(Number(transaction.amount) * 100)
    if (!Number.isFinite(amount)) continue
    if (transaction.type === 'deposit') escrow += amount
    if (transaction.type === 'refund') escrow -= amount
    if (transaction.type === 'release') {
      escrow -= amount
      spent += amount
      const date = new Date(transaction.created_at)
      if (date.getMonth() === now.getMonth() && date.getFullYear() === now.getFullYear()) releasedMonth += amount
    }
  }
  return { spent: spent / 100, escrow: escrow / 100, releasedMonth: releasedMonth / 100, mode }
}
