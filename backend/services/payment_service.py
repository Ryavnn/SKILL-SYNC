"""
Payment Service — Orchestrates payment operations for SkillSync.

Responsibilities:
  - Payment history retrieval for a user (all escrow transactions across their contracts)
  - Escrow funding (delegates to EscrowService)
  - Escrow summary for a specific contract
  - Earnings calculation for freelancers
"""

from app import db
from models.contract import Contract, EscrowTransaction, Milestone
from repositories.contract_repository import ContractRepository
from services.escrow_service import EscrowService
from sqlalchemy import and_, or_
from decimal import Decimal


class PaymentService:
    """High-level payment operations, built on top of EscrowService."""

    def __init__(self):
        self.repo = ContractRepository()
        self.escrow = EscrowService()

    # ------------------------------------------------------------------
    # Payment History
    # ------------------------------------------------------------------

    def get_payment_history(self, user_id):
        """
        Clients see their funding ledger; freelancers see only their payouts.
        """
        contracts = Contract.query.filter(
            or_(
                Contract.client_id == user_id,
                Contract.freelancer_id == user_id
            )
        ).all()

        if not contracts:
            return {"data": [], "status": 200}

        contract_ids = [c.id for c in contracts]

        transactions = EscrowTransaction.query.join(
            Contract, EscrowTransaction.contract_id == Contract.id
        ).filter(
            EscrowTransaction.contract_id.in_(contract_ids),
            or_(
                Contract.client_id == user_id,
                and_(Contract.freelancer_id == user_id, EscrowTransaction.type == 'release')
            )
        ).order_by(EscrowTransaction.created_at.desc()).all()

        result = []
        for txn in transactions:
            contract = next((c for c in contracts if c.id == txn.contract_id), None)
            result.append({
                "id":             str(txn.id),
                "is_demo": txn.is_demo,
                "payment_mode": "paper" if txn.is_demo else "live",
                "contract_id":    str(txn.contract_id),
                "milestone_id":   str(txn.milestone_id) if txn.milestone_id else None,
                "amount":         str(txn.amount),
                "type":           txn.type,
                "status":         txn.status,
                "created_at":     txn.created_at.isoformat() if txn.created_at else None,
                "project_title":  contract.project.title if contract and contract.project else None,
                "freelancer_name": contract.freelancer.name if contract and hasattr(contract, 'freelancer') and contract.freelancer else "Unknown",
                "client_name":     contract.client.name if contract and hasattr(contract, 'client') and contract.client else "Unknown",
            })

        return {"data": result, "status": 200}

    # ------------------------------------------------------------------
    # Escrow Operations (delegates)
    # ------------------------------------------------------------------

    def fund_escrow(self, contract_id, user_id):
        """Client deposits funds for pending milestones."""
        return self.escrow.fund_escrow(contract_id, user_id)

    def get_escrow_summary(self, contract_id, user_id):
        """Get escrow balance and transaction breakdown for a contract."""
        return self.escrow.get_escrow_summary(contract_id, user_id)

    # ------------------------------------------------------------------
    # Freelancer Earnings
    # ------------------------------------------------------------------

    def get_freelancer_earnings(self, user_id):
        from flask import current_app
        contracts = Contract.query.filter_by(freelancer_id=user_id).all()
        totals = {'paper_earned': Decimal('0'), 'live_earned': Decimal('0'), 'paper_pending': Decimal('0'), 'live_pending': Decimal('0')}
        contract_data = []
        modes = set()
        for contract in contracts:
            state = self.escrow.funding_state(contract)
            for mode in ('paper', 'live'):
                totals[mode + '_pending'] += max(Decimal('0'), Decimal(state[mode + '_balance']))
            transactions = self.repo.get_escrow_transactions(contract.id)
            released = [t for t in transactions if t.type == 'release' and t.status == 'completed']
            for t in transactions:
                if t.status == 'completed': modes.add('paper' if t.is_demo else 'live')
            for t in released:
                totals[('paper' if t.is_demo else 'live') + '_earned'] += t.amount
            contract_data.append({'contract_id': str(contract.id), 'project_title': contract.project.title if contract.project else None, 'status': contract.status, 'earned': str(sum((t.amount for t in released), Decimal('0'))), 'payment_mode': state['payment_mode']})
        mode = next(iter(modes)) if len(modes) == 1 else ('mixed' if modes else current_app.config.get('ESCROW_MODE', 'live'))
        return {'data': {**{key: str(value) for key, value in totals.items()}, 'total_earned': str(totals['paper_earned'] + totals['live_earned']), 'pending': str(totals['paper_pending'] + totals['live_pending']), 'payment_mode': mode, 'contracts': contract_data}, 'status': 200}
