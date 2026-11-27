from app import db
from models.contract import EscrowTransaction, Milestone
from repositories.contract_repository import ContractRepository
from services.contract_validation_service import ContractValidationService
from decimal import Decimal
from sqlalchemy.exc import SQLAlchemyError


class EscrowService:
    """Simulated escrow payment system for holding and releasing funds."""

    def __init__(self):
        self.repo = ContractRepository()
        self.validator = ContractValidationService()

    def funding_state(self, contract):
        from flask import current_app
        txns = self.repo.get_escrow_transactions(contract.id)
        deposits = [t for t in txns if t.status == 'completed' and t.type == 'deposit']
        modes = {t.is_demo for t in deposits}
        mode = ('mixed' if len(modes) > 1 else ('paper' if True in modes else 'live')) if deposits else current_app.config.get('ESCROW_MODE', 'live')
        funded = sum((t.amount for t in deposits), Decimal('0'))
        balances = {True: Decimal('0'), False: Decimal('0')}
        for t in txns:
            if t.status == 'completed':
                balances[t.is_demo] += t.amount if t.type == 'deposit' else -t.amount
        return {'payment_mode': mode, 'total_funded': str(funded), 'target_amount': str(contract.total_amount),
                'funding_required': str(max(Decimal('0'), contract.total_amount - funded)),
                'balance': str(sum(balances.values())), 'paper_balance': str(balances[True]), 'live_balance': str(balances[False])}

    def fund_escrow(self, contract_id, user_id):
        return {'error': 'Use the STK demonstration funding flow to fund this project', 'status': 400}

    def fund_escrow_after_payment(self, payment_id, contract_id, commit=True):
        from models.contract import Contract
        from models.payment import Payment
        contract = Contract.query.filter_by(id=contract_id).with_for_update().populate_existing().first()
        payment = Payment.query.filter_by(id=payment_id).with_for_update().first()
        if not contract or not payment or payment.contract_id != contract.id:
            return {'error': 'Contract or payment not found', 'status': 404}
        if payment.escrow_transaction_id:
            return {'data': self.funding_state(contract), 'status': 200}
        if contract.status != 'active':
            return {'error': 'Contract must be active to fund', 'status': 400}
        state = self.funding_state(contract)
        required = Decimal(state['funding_required'])
        mode = 'paper' if payment.is_demo else 'live'
        if Decimal(state['total_funded']) > 0 and state['payment_mode'] != mode:
            return {'error': 'Cannot mix paper and live money in the same project', 'status': 409}
        if required <= 0 or payment.amount != required:
            return {'error': 'Project funding target changed; no additional credit was made', 'status': 409}
        txn = EscrowTransaction(contract_id=contract.id, amount=required, type='deposit', status='completed', is_demo=payment.is_demo)
        db.session.add(txn)
        db.session.flush()
        payment.escrow_transaction_id = txn.id
        for milestone in contract.milestones:
            if milestone.status == 'pending':
                milestone.status = 'funded'
        if commit:
            db.session.commit()
        return {'data': {**self.funding_state(contract), 'transaction_id': str(txn.id)}, 'status': 200}

    def release_payment(self, milestone_id, contract_id, commit=True):
        return self._disburse(milestone_id, contract_id, 'release', commit=commit)

    def refund_payment(self, milestone_id, contract_id, amount=None):
        return self._disburse(milestone_id, contract_id, 'refund', amount=amount)

    def _disburse(self, milestone_id, contract_id, kind, amount=None, commit=True):
        from models.contract import Contract
        contract = Contract.query.filter_by(id=contract_id).with_for_update().populate_existing().first()
        milestone = Milestone.query.filter_by(id=milestone_id, contract_id=contract_id).with_for_update().first()
        if not contract or not milestone:
            return {'error': 'Milestone not found on this contract', 'status': 404}
        state = self.funding_state(contract)
        if state['payment_mode'] == 'mixed':
            return {'error': 'Mixed legacy funds need reconciliation before release', 'status': 409}
        already = sum((t.amount for t in self.repo.get_escrow_transactions(contract.id) if t.milestone_id == milestone.id and t.type in ('release', 'refund') and t.status == 'completed'), Decimal('0'))
        value = Decimal(str(amount)) if amount is not None else milestone.amount
        if not value.is_finite() or value <= 0 or already + value > milestone.amount:
            return {'error': 'Milestone funds have already been disbursed or amount is invalid', 'status': 409}
        if kind == 'release' and milestone.status != 'approved':
            return {'error': 'Milestone must be approved before releasing payment', 'status': 400}
        balance = Decimal(state['paper_balance'] if state['payment_mode'] == 'paper' else state['live_balance'])
        if value > balance:
            return {'error': 'Insufficient project escrow balance', 'status': 400}
        txn = EscrowTransaction(contract_id=contract.id, milestone_id=milestone.id, amount=value, type=kind, status='completed', is_demo=state['payment_mode'] == 'paper')
        db.session.add(txn)
        if kind == 'release':
            milestone.status = 'released'
        db.session.flush()
        if commit:
            db.session.commit()
        return {'data': {'milestone_id': str(milestone.id), 'transaction_id': str(txn.id), 'amount_released' if kind == 'release' else 'amount_refunded': str(value), 'payment_mode': state['payment_mode']}, 'status': 200}

    def get_escrow_summary(self, contract_id, user_id):
        """Get escrow balance and transaction history for a contract."""
        contract = self.repo.get_contract_by_id(contract_id)
        if not contract:
            return {"error": "Contract not found", "status": 404}

        participant_error = self.validator.validate_contract_participant(contract, user_id)
        if participant_error:
            return participant_error

        # The project balance can be shared with its assignee, but the client's
        # deposit/refund ledger is private. Administrators retain review access.
        from models.user import User
        user = User.query.get(user_id)
        if str(contract.client_id) != str(user_id) and user.role != 'admin':
            transactions = EscrowTransaction.query.filter_by(
                contract_id=contract.id, type='release'
            ).order_by(EscrowTransaction.created_at.desc()).all()
        else:
            transactions = self.repo.get_escrow_transactions(contract_id)

        return {
            "data": {
                "contract_id": str(contract_id),
                **self.funding_state(contract),
                "transactions": [{"id": str(t.id), "amount": str(t.amount), "type": t.type, "status": t.status, "is_demo": t.is_demo, "payment_mode": "paper" if t.is_demo else "live", "created_at": t.created_at.isoformat()} for t in transactions]
            },
            "status": 200
        }
