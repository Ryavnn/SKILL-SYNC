from app import db
from models.contract import Contract, Dispute, Milestone
from models.user import User
from repositories.contract_repository import ContractRepository
from services.contract_validation_service import ContractValidationService
from services.notification_trigger import trigger_dispute_created, trigger_dispute_resolved
from datetime import datetime
from decimal import Decimal
from sqlalchemy.exc import SQLAlchemyError


class DisputeService:
    """Business logic for dispute creation and resolution on milestones."""

    def __init__(self):
        self.repo = ContractRepository()
        self.validator = ContractValidationService()

    def create_dispute(self, milestone_id, raised_by_id, reason, description=None):
        """Raise a dispute on a submitted milestone. Freezes milestone transactions."""
        milestone = self.repo.get_milestone_by_id(milestone_id)
        if not milestone:
            return {"error": "Milestone not found", "status": 404}

        contract = self.repo.get_contract_by_id(milestone.contract_id)
        if not contract:
            return {"error": "Associated contract not found", "status": 404}

        # Must be a participant (client or freelancer)
        participant_error = self.validator.validate_contract_participant(contract, raised_by_id)
        if participant_error:
            return participant_error

        # Validate dispute creation
        creation_error = self.validator.validate_dispute_creation(milestone)
        if creation_error:
            return creation_error

        try:
            dispute = Dispute(
                milestone_id=milestone_id,
                raised_by=raised_by_id,
                reason=reason,
                description=description,
                status='open'
            )
            db.session.add(dispute)

            # Freeze the milestone
            milestone.status = 'disputed'

            db.session.commit()

            trigger_dispute_created(dispute, contract)

            return {"data": dispute, "status": 201}
        except SQLAlchemyError as e:
            db.session.rollback()
            return {"error": str(e), "status": 500}

    def resolve_dispute(self, dispute_id, admin_id, resolution_type):
        """
        Admin resolves a dispute.
        - refund: return funds to client
        - release: pay freelancer
        - split: partial split (50/50 for simplicity)
        """
        dispute = self.repo.get_dispute_by_id(dispute_id)
        if not dispute:
            return {"error": "Dispute not found", "status": 404}

        # Must be admin
        admin = User.query.get(admin_id)
        if not admin or admin.role != 'admin':
            return {"error": "Only an admin can resolve disputes", "status": 403}

        # Serialize resolutions on the project balance and reload stale dispute state.
        milestone = self.repo.get_milestone_by_id(dispute.milestone_id)
        Contract.query.filter_by(id=milestone.contract_id).with_for_update().populate_existing().first()
        db.session.refresh(dispute)
        db.session.refresh(milestone)
        # Validate transition
        transition_error = self.validator.validate_dispute_transition(dispute, 'resolved')
        if transition_error:
            return transition_error

        milestone = self.repo.get_milestone_by_id(dispute.milestone_id)
        contract = self.repo.get_contract_by_id(milestone.contract_id)

        try:
            # Import escrow service for payment operations
            from services.escrow_service import EscrowService
            escrow = EscrowService()

            if resolution_type not in ('refund', 'release', 'split'):
                return {'error': 'Invalid resolution type', 'status': 400}
            if resolution_type == 'refund':
                result = escrow._disburse(milestone.id, contract.id, 'refund', commit=False)
                if 'error' not in result: milestone.status = 'refunded'
            elif resolution_type == 'release':
                milestone.status = 'approved'
                result = escrow.release_payment(milestone.id, contract.id, commit=False)
            else:
                refund_amount = (milestone.amount / Decimal('2')).quantize(Decimal('0.01'))
                result = escrow._disburse(milestone.id, contract.id, 'refund', amount=refund_amount, commit=False)
                if 'error' not in result:
                    milestone.status = 'approved'
                    result = escrow._disburse(milestone.id, contract.id, 'release', amount=milestone.amount - refund_amount, commit=False)
            if 'error' in result:
                db.session.rollback()
                return result

            # Resolve the dispute
            dispute.status = 'resolved'
            dispute.resolution_type = resolution_type
            dispute.resolved_at = datetime.utcnow()

            db.session.commit()

            trigger_dispute_resolved(dispute, contract)

            return {"data": dispute, "status": 200}
        except SQLAlchemyError as e:
            db.session.rollback()
            return {"error": str(e), "status": 500}

    def get_dispute(self, dispute_id, user_id):
        """Get dispute details."""
        dispute = self.repo.get_dispute_by_id(dispute_id)
        if not dispute:
            return {"error": "Dispute not found", "status": 404}

        milestone = self.repo.get_milestone_by_id(dispute.milestone_id)
        contract = self.repo.get_contract_by_id(milestone.contract_id)

        # Must be participant or admin
        participant_error = self.validator.validate_contract_participant(contract, user_id)
        if participant_error:
            return participant_error

        return {"data": dispute, "status": 200}
